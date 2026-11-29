"""IA sobre oportunidades: veredito, resumo executivo e tradução/adaptação (plano v4 T2).

- `POST /products/{id}/ai/{task}` (`opportunity_verdict` | `executive_summary`, aceita `-`) e
  `POST /creatives/{id}/ai/translate-adapt`: corpo opcional `{force?}`. Com resultado guardado
  para os dados de agora devolve `{status: "pronto"}` sem enfileirar; senão enfileira
  (`na_fila` ou `ja_na_fila`). IA desligada ou teto atingido: 409 com `ai_error`. Criativo
  marcado "não modelar" (plano v5): 409 com `blocked: "do_not_model"` e `reasons`, sem chamar a IA.
- `GET /ai/results?subject_type=&subject_id=&task=`: o resultado mais recente de cada tarefa
  (`current` diz se ainda vale para os dados de agora) e os pedidos em andamento ou que falharam.
  Criativo "não modelar" (plano v5): `blocked` preenchido e a tradução guardada volta com
  `hidden: true` e `output: null`.
- `GET /ai/providers`: fornecedores e roteamento, sem nenhuma informação de chave.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.api.routes._ai_http import BLOCKING_ERRORS, AiHTTPException, ai_http_error
from adspy.api.routes._shared import MANUAL_PRIORITY
from adspy.db import get_db
from adspy.jobs import queue
from adspy.modeling import llm, vision
from adspy.modeling import opportunity_ai as oai
from adspy.modeling.compliance import block_info, blocked_message
from adspy.models import AiResult, Creative, Job, Product
from adspy.schemas.ai import (
    AiJobOut,
    AiProviderInfo,
    AiProvidersOut,
    AiResultOut,
    AiResultsOut,
    AiRunIn,
    AiRunOut,
)
from adspy.schemas.settings import AiTaskOut

router = APIRouter(tags=["ia"])

UNKNOWN_TASK = "Tarefa de IA desconhecida."
PRODUCT_NOT_FOUND = "Produto não encontrado."
CREATIVE_NOT_FOUND = "Criativo não encontrado."
SUBJECT_TYPES = tuple(oai.SUBJECT_TASKS)


def _run(
    db: Session, subject_type: str, subject_id: int, task: str, force: bool
) -> AiRunOut:
    if not force:
        pronto = oai.cached_result(db, subject_type, subject_id, task)
        if pronto is not None:
            return AiRunOut(status="pronto", result_id=pronto.id)
    try:
        llm.check_available(db, task=task)
    except BLOCKING_ERRORS as exc:
        raise ai_http_error(exc) from exc
    chave = oai.dedupe_key(subject_type, subject_id, task)
    payload = {"subject_type": subject_type, "subject_id": subject_id, "task": task}
    if force:
        payload["force"] = True
    job = queue.enqueue(
        db, oai.QUEUE_AI, oai.AI_TASK_KIND, payload, dedupe_key=chave,
        priority=MANUAL_PRIORITY, max_attempts=oai.AI_TASK_MAX_ATTEMPTS,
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


@router.post("/products/{product_id}/ai/{task}", response_model=AiRunOut)
def run_product_ai(
    product_id: int, task: str, body: AiRunIn | None = None, db: Session = Depends(get_db)
):
    tarefa = oai.normalize_task(task)
    if tarefa not in oai.PRODUCT_TASKS:
        raise HTTPException(status_code=404, detail=UNKNOWN_TASK)
    if db.get(Product, product_id) is None:
        raise HTTPException(status_code=404, detail=PRODUCT_NOT_FOUND)
    return _run(db, "product", product_id, tarefa, bool(body and body.force))


@router.post("/creatives/{creative_id}/ai/translate-adapt", response_model=AiRunOut)
def run_translate_adapt(
    creative_id: int, body: AiRunIn | None = None, db: Session = Depends(get_db)
):
    if db.get(Creative, creative_id) is None:
        raise HTTPException(status_code=404, detail=CREATIVE_NOT_FOUND)
    bloqueio = block_info(db, creative_id)
    if bloqueio is not None:  # "não modelar": nem o resultado guardado volta
        raise AiHTTPException(409, blocked_message(bloqueio["reasons"]), bloqueio)
    return _run(db, "creative", creative_id, oai.TASK_TRANSLATE, bool(body and body.force))


@router.post("/creatives/{creative_id}/ai/vision", response_model=AiRunOut)
def run_vision(creative_id: int, body: AiRunIn | None = None, db: Session = Depends(get_db)):
    """A IA descreve o que aparece nos quadros do storyboard (plano v6 E2). Uma chamada paga."""
    if db.get(Creative, creative_id) is None:
        raise HTTPException(status_code=404, detail=CREATIVE_NOT_FOUND)
    if not vision.has_frames(db, creative_id):
        raise HTTPException(status_code=409, detail=vision.NO_FRAMES_MESSAGE)
    return _run(db, "creative", creative_id, oai.TASK_VISION, bool(body and body.force))


def _job_message(last_error: str | None) -> str | None:
    """Só a primeira linha da falha, sem o nome da exceção nem o traceback, e sem chave."""
    if not last_error:
        return None
    linha = last_error.strip().splitlines()[0]
    nome, sep, resto = linha.partition(": ")
    if sep and nome.isidentifier():
        linha = resto
    return llm.redact(linha)


@router.get("/ai/results", response_model=AiResultsOut)
def list_ai_results(
    subject_type: str = Query(...),
    subject_id: int = Query(...),
    task: str | None = None,
    db: Session = Depends(get_db),
):
    if subject_type not in SUBJECT_TYPES:
        raise HTTPException(status_code=422, detail="subject_type deve ser product ou creative.")
    tarefas = oai.SUBJECT_TASKS[subject_type]
    if task:
        tarefa = oai.normalize_task(task)
        if tarefa not in tarefas:
            raise HTTPException(status_code=404, detail=UNKNOWN_TASK)
        tarefas = (tarefa,)
    modelo = Product if subject_type == "product" else Creative
    if db.get(modelo, subject_id) is None:
        nao_achou = PRODUCT_NOT_FOUND if subject_type == "product" else CREATIVE_NOT_FOUND
        raise HTTPException(status_code=404, detail=nao_achou)

    bloqueio = block_info(db, subject_id) if subject_type == "creative" else None
    if bloqueio is not None:
        bloqueio = {"detail": blocked_message(bloqueio["reasons"]), **bloqueio}

    itens: list[AiResultOut] = []
    ultimos: dict[str, AiResult] = {}
    for tarefa in tarefas:
        linha = db.scalar(
            select(AiResult)
            .where(
                AiResult.subject_type == subject_type,
                AiResult.subject_id == subject_id,
                AiResult.task == tarefa,
            )
            .order_by(AiResult.created_at.desc(), AiResult.id.desc())
            .limit(1)
        )
        if linha is None:
            continue
        ultimos[tarefa] = linha
        hash_atual = oai.input_hash(tarefa, oai.build_input(db, subject_type, subject_id, tarefa))
        # "não modelar": a tradução guardada não volta (nem como cópia do texto do concorrente)
        escondido = bloqueio is not None and tarefa == oai.TASK_TRANSLATE
        itens.append(
            AiResultOut(
                id=linha.id,
                subject_type=linha.subject_type,
                subject_id=linha.subject_id,
                task=linha.task,
                task_label=llm.TASKS.get(linha.task, linha.task),
                prompt_version=linha.prompt_version,
                provider=linha.provider,
                model=linha.model,
                status=linha.status,
                output=None if escondido else linha.output,
                error=llm.redact(linha.error) if linha.error else None,
                cost_usd=float(linha.cost_usd or 0),
                created_at=linha.created_at,
                current=linha.input_hash == hash_atual,
                hidden=escondido,
            )
        )

    trabalhos: list[AiJobOut] = []
    for tarefa in tarefas:
        job = db.scalar(
            select(Job)
            .where(
                Job.kind == oai.AI_TASK_KIND,
                Job.dedupe_key == oai.dedupe_key(subject_type, subject_id, tarefa),
            )
            .order_by(Job.id.desc())
            .limit(1)
        )
        if job is None or job.status not in ("pending", "running", "failed"):
            continue
        resultado = ultimos.get(tarefa)
        if job.status == "failed" and resultado is not None and resultado.status == "ok" and (
            resultado.created_at > job.created_at
        ):
            continue  # a falha é antiga: já houve resultado bom depois
        trabalhos.append(
            AiJobOut(
                id=job.id,
                task=tarefa,
                status=job.status,
                attempts=job.attempts,
                max_attempts=job.max_attempts,
                last_error=_job_message(job.last_error) if job.status == "failed" else None,
                created_at=job.created_at,
            )
        )

    llm.refresh_db_key(db)
    return AiResultsOut(
        subject_type=subject_type,
        subject_id=subject_id,
        enabled=llm.is_enabled(),
        items=itens,
        jobs=trabalhos,
        blocked=bloqueio,
    )


@router.get("/ai/providers", response_model=AiProvidersOut)
def list_ai_providers(db: Session = Depends(get_db)):
    llm.refresh_db_key(db)
    ativo = llm.active_provider()
    itens = [
        AiProviderInfo(
            id=pid,
            label=spec.label,
            description=spec.description,
            capabilities=list(spec.capabilities),
            models=llm.available_models(pid),
            model=llm.model_name(provider=pid),
            free_model=spec.free_model,
            needs_key=spec.needs_key,
            local=spec.local,
            paid=spec.paid,
            configured=llm.has_credentials(pid),
            active=pid == ativo,
        )
        for pid, spec in llm.PROVIDERS.items()
    ]
    rotas = llm.routing()
    tarefas = [
        AiTaskOut(id=t, label=rotulo, route=rotas[t], provider=llm.route_for(t))
        for t, rotulo in llm.TASKS.items()
    ]
    return AiProvidersOut(active=ativo, enabled=llm.is_enabled(), items=itens, tasks=tarefas)
