"""Meus produtos, roteiro modelado e ficha em .md do criativo."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.api.routes._ai_http import BLOCKING_ERRORS, ai_http_error
from adspy.db import get_db
from adspy.jobs import queue
from adspy.modeling import llm
from adspy.modeling.brief import product_hash
from adspy.modeling.brief_tasks import BRIEF_KIND, BRIEF_MAX_ATTEMPTS, BRIEF_PRIORITY, BRIEF_QUEUE
from adspy.modeling.export_md import export_creative
from adspy.models import Creative, CreativeAnalysis, Job, ModelingBrief, MyProduct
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


def _queue_brief(db: Session, creative_id: int, produto: dict) -> JobQueued:
    dedupe = f"brief:{creative_id}:{product_hash(produto)}"
    job = queue.enqueue(
        db,
        BRIEF_QUEUE,
        BRIEF_KIND,
        {"creative_id": creative_id, "my_product": produto},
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
    """Enfileira o roteiro modelado. Corpo: `{my_product_id}` ou `{my_product, save?}`."""
    if body.my_product_id is None and body.my_product is None:
        raise HTTPException(status_code=422, detail="Informe my_product_id ou my_product.")
    if db.get(Creative, creative_id) is None:
        raise HTTPException(status_code=404, detail=CREATIVE_NOT_FOUND)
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
    return _queue_brief(db, creative_id, produto)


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
                output_md=r.output_md,
                model=r.model,
                cost_usd=float(r.cost_usd),
                created_at=r.created_at,
            )
            for r in rows
        ],
        total=total,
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
