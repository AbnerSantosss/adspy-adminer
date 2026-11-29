"""Meus produtos, roteiro modelado, roteiro em conformidade e ficha em .md do criativo.

Criativo marcado "não modelar" (plano v5): `POST /creatives/{id}/brief` devolve 409 com
`blocked: "do_not_model"` e `reasons`, sem chamar a IA. O caminho dele é o roteiro em
conformidade (`POST/GET /creatives/{id}/compliant-script`, tarefa `compliant_script` de
`ai_results`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.api.routes._ai_http import BLOCKING_ERRORS, AiHTTPException, ai_http_error
from adspy.api.routes._shared import MANUAL_PRIORITY
from adspy.api.routes.ai import _job_message
from adspy.db import get_db
from adspy.jobs import queue
from adspy.modeling import llm
from adspy.modeling import sensitive_ai as sai
from adspy.modeling.brief import MODE_AI, MODE_RECORD, product_hash
from adspy.modeling.brief_tasks import BRIEF_KIND, BRIEF_MAX_ATTEMPTS, BRIEF_PRIORITY, BRIEF_QUEUE
from adspy.modeling.compliance import block_info, blocked_message
from adspy.modeling.export_md import export_creative
from adspy.models import AiResult, Creative, CreativeAnalysis, Job, ModelingBrief, MyProduct
from adspy.schemas.ai import AiJobOut, AiResultOut, AiResultsOut, AiRunIn, AiRunOut
from adspy.schemas.keywords import JobQueued
from adspy.schemas.modeling import (
    PRODUCT_FIELDS,
    BriefList,
    BriefOut,
    BriefRequest,
    ExportOut,
    MyProductIn,
    MyProductList,
    MyProductOut,
    MyProductPatch,
)

router = APIRouter(tags=["modelagem"])

PRODUCT_NOT_FOUND = "Produto não encontrado."
CREATIVE_NOT_FOUND = "Criativo não encontrado."
NO_ANATOMY = "Analise o criativo antes de modelar."


# ------------------------------------------------------------------ meus produtos


def _product_out(row: MyProduct) -> MyProductOut:
    data = row.data or {}
    return MyProductOut(id=row.id, name=row.name, **{k: data.get(k) for k in PRODUCT_FIELDS})


def _product_data(body: MyProductIn | MyProductPatch) -> dict:
    return {k: getattr(body, k) for k in PRODUCT_FIELDS if getattr(body, k) is not None}


@router.get("/my-products", response_model=MyProductList)
def list_my_products(db: Session = Depends(get_db)):
    rows = db.execute(select(MyProduct).order_by(MyProduct.id)).scalars().all()
    return MyProductList(items=[_product_out(r) for r in rows], total=len(rows))


@router.post("/my-products", response_model=MyProductOut, status_code=201)
def create_my_product(body: MyProductIn, db: Session = Depends(get_db)):
    row = MyProduct(name=body.name, data=_product_data(body))
    db.add(row)
    db.commit()
    return _product_out(row)


@router.patch("/my-products/{product_id}", response_model=MyProductOut)
def patch_my_product(product_id: int, body: MyProductPatch, db: Session = Depends(get_db)):
    row = db.get(MyProduct, product_id)
    if row is None:
        raise HTTPException(status_code=404, detail=PRODUCT_NOT_FOUND)
    campos = body.model_dump(exclude_unset=True)
    if "name" in campos:
        nome = (campos.pop("name") or "").strip()
        if not nome:
            raise HTTPException(status_code=422, detail="O nome não pode ficar vazio.")
        row.name = nome
    data = dict(row.data or {})
    for chave, valor in campos.items():
        if valor is None:
            data.pop(chave, None)
        else:
            data[chave] = valor
    row.data = data
    db.commit()
    return _product_out(row)


@router.delete("/my-products/{product_id}", status_code=204)
def delete_my_product(product_id: int, db: Session = Depends(get_db)):
    row = db.get(MyProduct, product_id)
    if row is None:
        raise HTTPException(status_code=404, detail=PRODUCT_NOT_FOUND)
    db.delete(row)
    db.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ roteiro modelado


def _queue_brief(
    db: Session, creative_id: int, produto: dict, mode: str = MODE_RECORD
) -> JobQueued:
    # o mesmo produto pode ter os dois roteiros na fila: um para gravar e um para gerar com IA
    dedupe = f"brief:{creative_id}:{product_hash(produto)}"
    if mode == MODE_AI:
        dedupe += ":ia"
    job = queue.enqueue(
        db,
        BRIEF_QUEUE,
        BRIEF_KIND,
        {"creative_id": creative_id, "my_product": produto, "mode": mode},
        dedupe_key=dedupe,
        priority=BRIEF_PRIORITY,
        max_attempts=BRIEF_MAX_ATTEMPTS,
    )
    if job is not None:
        db.commit()
        return JobQueued(queued=True, job_id=job.id)
    db.rollback()
    existente = db.execute(
        select(Job.id)
        .where(Job.dedupe_key == dedupe, Job.status.in_(("pending", "running")))
        .order_by(Job.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    return JobQueued(queued=False, job_id=existente)


@router.post("/creatives/{creative_id}/brief", response_model=JobQueued)
def create_brief(creative_id: int, body: BriefRequest, db: Session = Depends(get_db)):
    """Enfileira o roteiro modelado. Corpo: `{my_product_id}` ou `{my_product, save?}`.

    `mode`: `gravar` (padrão, cenas para gravar) ou `ia` (kit de vídeo com IA, só prompts)."""
    if body.my_product_id is None and body.my_product is None:
        raise HTTPException(status_code=422, detail="Informe my_product_id ou my_product.")
    if db.get(Creative, creative_id) is None:
        raise HTTPException(status_code=404, detail=CREATIVE_NOT_FOUND)
    bloqueio = block_info(db, creative_id)
    if bloqueio is not None:  # "não modelar": só o roteiro em conformidade
        raise AiHTTPException(409, blocked_message(bloqueio["reasons"]), bloqueio)
    try:
        llm.check_available(db)
    except BLOCKING_ERRORS as exc:
        raise ai_http_error(exc) from exc
    analysis = db.get(CreativeAnalysis, creative_id)
    if analysis is None or not analysis.anatomy:
        raise HTTPException(status_code=409, detail=NO_ANATOMY)

    if body.my_product_id is not None:
        row = db.get(MyProduct, body.my_product_id)
        if row is None:
            raise HTTPException(status_code=404, detail=PRODUCT_NOT_FOUND)
        produto = {"name": row.name, **(row.data or {})}
    else:
        produto = body.my_product.model_dump()
        if body.save:
            db.add(MyProduct(name=body.my_product.name, data=_product_data(body.my_product)))
            db.flush()
    return _queue_brief(db, creative_id, produto, body.mode)


@router.get("/creatives/{creative_id}/briefs", response_model=BriefList)
def list_briefs(creative_id: int, db: Session = Depends(get_db)):
    if db.get(Creative, creative_id) is None:
        raise HTTPException(status_code=404, detail=CREATIVE_NOT_FOUND)
    rows = db.execute(
        select(ModelingBrief)
        .where(ModelingBrief.creative_id == creative_id)
        .order_by(ModelingBrief.created_at.desc(), ModelingBrief.id.desc())
    ).scalars().all()
    total = db.execute(
        select(func.count(ModelingBrief.id)).where(ModelingBrief.creative_id == creative_id)
    ).scalar_one()
    return BriefList(
        items=[
            BriefOut(
                id=r.id,
                creative_id=r.creative_id,
                my_product=dict(r.my_product or {}),
                mode=r.mode,
                output_md=r.output_md,
                model=r.model,
                cost_usd=float(r.cost_usd),
                created_at=r.created_at,
            )
            for r in rows
        ],
        total=total,
    )


# ------------------------------------------------------------------ roteiro em conformidade


@router.post("/creatives/{creative_id}/compliant-script", response_model=AiRunOut)
def run_compliant_script(
    creative_id: int, body: AiRunIn | None = None, db: Session = Depends(get_db)
):
    """Enfileira o roteiro novo em conformidade (vale também para criativo "não modelar").

    Com roteiro guardado para os dados de agora devolve `pronto` sem enfileirar (`force` refaz e
    paga de novo). IA desligada ou teto atingido: 409 com `ai_error`.
    """
    if db.get(Creative, creative_id) is None:
        raise HTTPException(status_code=404, detail=CREATIVE_NOT_FOUND)
    force = bool(body and body.force)
    if not force:
        pronto = sai.cached_script(db, creative_id)
        if pronto is not None:
            return AiRunOut(status="pronto", result_id=pronto.id)
    try:
        llm.check_available(db, task=sai.TASK_SCRIPT)
    except BLOCKING_ERRORS as exc:
        raise ai_http_error(exc) from exc
    chave = sai.script_dedupe_key(creative_id)
    payload: dict = {"creative_id": creative_id}
    if force:
        payload["force"] = True
    job = queue.enqueue(
        db, sai.QUEUE_AI, sai.SCRIPT_KIND, payload, dedupe_key=chave,
        priority=MANUAL_PRIORITY, max_attempts=sai.MAX_ATTEMPTS,
    )
    if job is not None:
        db.commit()
        return AiRunOut(job_id=job.id, status="na_fila")
    db.rollback()
    existente = db.execute(
        select(Job.id)
        .where(Job.dedupe_key == chave, Job.status.in_(("pending", "running")))
        .order_by(Job.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    return AiRunOut(job_id=existente, status="ja_na_fila")


@router.get("/creatives/{creative_id}/compliant-script", response_model=AiResultsOut)
def get_compliant_script(creative_id: int, db: Session = Depends(get_db)):
    """O roteiro mais recente (`current`: ainda vale para os dados de agora) e o pedido em
    andamento ou que falhou. A saída traz os campos do roteiro mais `alertas` e `conforme`."""
    if db.get(Creative, creative_id) is None:
        raise HTTPException(status_code=404, detail=CREATIVE_NOT_FOUND)
    linha = db.scalar(
        select(AiResult)
        .where(
            AiResult.subject_type == sai.SUBJECT,
            AiResult.subject_id == creative_id,
            AiResult.task == sai.TASK_SCRIPT,
        )
        .order_by(AiResult.created_at.desc(), AiResult.id.desc())
        .limit(1)
    )
    itens: list[AiResultOut] = []
    if linha is not None:
        itens.append(
            AiResultOut(
                id=linha.id,
                subject_type=linha.subject_type,
                subject_id=linha.subject_id,
                task=linha.task,
                task_label=sai.TASK_LABELS[sai.TASK_SCRIPT],
                prompt_version=linha.prompt_version,
                provider=linha.provider,
                model=linha.model,
                status=linha.status,
                output=linha.output,
                error=llm.redact(linha.error) if linha.error else None,
                cost_usd=float(linha.cost_usd or 0),
                created_at=linha.created_at,
                current=linha.input_hash == sai.script_hash(db, creative_id),
            )
        )
    trabalhos: list[AiJobOut] = []
    job = db.scalar(
        select(Job)
        .where(Job.kind == sai.SCRIPT_KIND, Job.dedupe_key == sai.script_dedupe_key(creative_id))
        .order_by(Job.id.desc())
        .limit(1)
    )
    falha_antiga = (
        job is not None and job.status == "failed" and linha is not None
        and linha.status == "ok" and linha.created_at > job.created_at
    )
    if job is not None and job.status in ("pending", "running", "failed") and not falha_antiga:
        trabalhos.append(
            AiJobOut(
                id=job.id,
                task=sai.TASK_SCRIPT,
                status=job.status,
                attempts=job.attempts,
                max_attempts=job.max_attempts,
                last_error=_job_message(job.last_error) if job.status == "failed" else None,
                created_at=job.created_at,
            )
        )
    llm.refresh_db_key(db)
    return AiResultsOut(
        subject_type=sai.SUBJECT,
        subject_id=creative_id,
        enabled=llm.is_enabled(),
        items=itens,
        jobs=trabalhos,
    )


# ------------------------------------------------------------------ ficha em .md


@router.post("/creatives/{creative_id}/export", response_model=ExportOut)
def export_creative_md(creative_id: int, db: Session = Depends(get_db)):
    """Gera a ficha `.md` do criativo (síncrono) e copia a mídia para a pasta de exportação."""
    try:
        result = export_creative(db, creative_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=CREATIVE_NOT_FOUND) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=500, detail=f"Não foi possível gravar a ficha: {exc.strerror or exc}."
        ) from exc
    return ExportOut(path=str(result.path), files=len(result.files_copied))
