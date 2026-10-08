"""Esteira de testes: quadro com 6 etapas, cartões ordenáveis (`/api/pipeline`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.api.routes._shared import media_url
from adspy.api.routes.products import _band
from adspy.db import get_db
from adspy.models import Creative, MediaAsset, PipelineCard, Product
from adspy.schemas.pipeline import (
    PRIORITIES,
    STAGE_KEYS,
    STAGES,
    PipelineBoard,
    PipelineCardOut,
    PipelineCreate,
    PipelineCreative,
    PipelinePatch,
    PipelineProduct,
    PipelineStage,
)

router = APIRouter(tags=["esteira"])

MSG_NAO_ACHADO = "Cartão não encontrado."
MSG_SEM_ID = "Informe product_id ou creative_id."
MSG_JA_NA_ESTEIRA = "Já está na esteira."
MSG_PRODUTO = "Produto não encontrado."
MSG_CRIATIVO = "Criativo não encontrado."
MSG_ETAPA = "Etapa inválida. Use: " + ", ".join(STAGE_KEYS) + "."
MSG_PRIORIDADE = "Prioridade inválida. Use: " + ", ".join(PRIORITIES) + "."


def _check_stage(stage: str) -> str:
    if stage not in STAGE_KEYS:
        raise HTTPException(status_code=422, detail=MSG_ETAPA)
    return stage


def _check_priority(priority: str) -> str:
    if priority not in PRIORITIES:
        raise HTTPException(status_code=422, detail=MSG_PRIORIDADE)
    return priority


def _clean_notes(notes: str | None) -> str | None:
    return (notes or "").strip() or None


def _outs(db: Session, cards: list[PipelineCard]) -> list[PipelineCardOut]:
    """Monta os cartões com produto e criativo, em poucas consultas."""
    produtos = {
        p.id: p
        for p in db.execute(
            select(Product).where(
                Product.id.in_({c.product_id for c in cards if c.product_id is not None})
            )
        ).scalars()
    }
    criativos = {
        row[0].id: row
        for row in db.execute(
            select(Creative, MediaAsset.path)
            .outerjoin(
                MediaAsset,
                (MediaAsset.creative_id == Creative.id)
                & (MediaAsset.kind == "thumb")
                & (MediaAsset.position == 0)
                & (MediaAsset.status == "ok")
                & MediaAsset.path.is_not(None),
            )
            .where(
                Creative.id.in_({c.creative_id for c in cards if c.creative_id is not None})
            )
        ).all()
    }
    saida = []
    for c in cards:
        p = produtos.get(c.product_id)
        cr = criativos.get(c.creative_id)
        saida.append(
            PipelineCardOut(
                id=c.id,
                stage=c.stage,
                position=c.position,
                priority=c.priority,
                notes=c.notes,
                created_at=c.created_at,
                updated_at=c.updated_at,
                product=(
                    PipelineProduct(
                        id=p.id,
                        name=p.title or p.domain,
                        image_url=media_url(p.image_path),
                        temperature=float(p.temperature),
                        band=_band(p),
                    )
                    if p is not None
                    else None
                ),
                creative=(
                    PipelineCreative(
                        id=cr[0].id,
                        title=cr[0].title,
                        thumb_url=media_url(cr[1]),
                        badge=cr[0].badge,
                        score=float(cr[0].score),
                    )
                    if cr is not None
                    else None
                ),
            )
        )
    return saida


def _get(db: Session, card_id: int) -> PipelineCard:
    card = db.get(PipelineCard, card_id)
    if card is None:
        raise HTTPException(status_code=404, detail=MSG_NAO_ACHADO)
    return card


def _siblings(db: Session, stage: str, *, skip: int | None = None) -> list[PipelineCard]:
    q = select(PipelineCard).where(PipelineCard.stage == stage)
    if skip is not None:
        q = q.where(PipelineCard.id != skip)
    return list(db.execute(q.order_by(PipelineCard.position, PipelineCard.id)).scalars())


def _densify(cards: list[PipelineCard]) -> None:
    for i, c in enumerate(cards):
        if c.position != i:
            c.position = i


@router.get("/pipeline", response_model=PipelineBoard)
def get_board(db: Session = Depends(get_db)):
    todos = list(
        db.execute(
            select(PipelineCard).order_by(PipelineCard.position, PipelineCard.id)
        ).scalars()
    )
    outs = {o.id: o for o in _outs(db, todos)}
    por_etapa: dict[str, list[PipelineCardOut]] = {k: [] for k in STAGE_KEYS}
    for c in todos:
        if c.stage in por_etapa:
            por_etapa[c.stage].append(outs[c.id])
    return PipelineBoard(
        stages=[
            PipelineStage(
                key=k, label=rotulo, count=len(por_etapa[k]), cards=por_etapa[k]
            )
            for k, rotulo in STAGES
        ]
    )


@router.get("/pipeline/summary")
def get_summary(db: Session = Depends(get_db)) -> dict[str, int]:
    contagens = dict(
        db.execute(select(PipelineCard.stage, func.count()).group_by(PipelineCard.stage)).all()
    )
    return {k: int(contagens.get(k, 0)) for k in STAGE_KEYS}


@router.post("/pipeline", response_model=PipelineCardOut, status_code=201)
def create_card(body: PipelineCreate, db: Session = Depends(get_db)):
    if body.product_id is None and body.creative_id is None:
        raise HTTPException(status_code=422, detail=MSG_SEM_ID)
    stage = _check_stage(body.stage)
    priority = _check_priority(body.priority)

    product_id = body.product_id
    if product_id is not None and db.get(Product, product_id) is None:
        raise HTTPException(status_code=404, detail=MSG_PRODUTO)
    if body.creative_id is not None:
        criativo = db.get(Creative, body.creative_id)
        if criativo is None:
            raise HTTPException(status_code=404, detail=MSG_CRIATIVO)
        if product_id is None:
            product_id = criativo.product_id

    if product_id is not None:
        ja = select(PipelineCard.id).where(PipelineCard.product_id == product_id)
    else:
        ja = select(PipelineCard.id).where(
            PipelineCard.creative_id == body.creative_id, PipelineCard.product_id.is_(None)
        )
    if db.execute(ja.limit(1)).first() is not None:
        raise HTTPException(status_code=409, detail=MSG_JA_NA_ESTEIRA)

    fim = db.execute(
        select(func.count()).select_from(PipelineCard).where(PipelineCard.stage == stage)
    ).scalar_one()
    card = PipelineCard(
        product_id=product_id,
        creative_id=body.creative_id,
        stage=stage,
        position=int(fim),
        priority=priority,
        notes=_clean_notes(body.notes),
    )
    db.add(card)
    db.flush()
    _densify(_siblings(db, stage))  # corrige buracos antigos; o novo cartão fica por último
    db.commit()
    db.refresh(card)
    return _outs(db, [card])[0]


@router.patch("/pipeline/{card_id}", response_model=PipelineCardOut)
def patch_card(card_id: int, body: PipelinePatch, db: Session = Depends(get_db)):
    card = _get(db, card_id)
    campos = body.model_dump(exclude_unset=True)
    if "stage" in campos:
        if campos["stage"] is None:
            raise HTTPException(status_code=422, detail=MSG_ETAPA)
        _check_stage(campos["stage"])
    if "priority" in campos:
        if campos["priority"] is None:
            raise HTTPException(status_code=422, detail=MSG_PRIORIDADE)
        _check_priority(campos["priority"])

    if "priority" in campos:
        card.priority = campos["priority"]
    if "notes" in campos:
        card.notes = _clean_notes(campos["notes"])

    mover = campos.get("stage") is not None or campos.get("position") is not None
    if mover:
        etapa_antiga = card.stage
        destino = campos.get("stage") or etapa_antiga
        irmaos = _siblings(db, destino, skip=card.id)
        pos = campos.get("position")
        pos = len(irmaos) if pos is None else max(0, min(int(pos), len(irmaos)))
        irmaos.insert(pos, card)
        card.stage = destino
        _densify(irmaos)
        if destino != etapa_antiga:
            _densify(_siblings(db, etapa_antiga, skip=card.id))
    card.updated_at = func.now()
    db.commit()
    db.refresh(card)
    return _outs(db, [card])[0]


@router.delete("/pipeline/{card_id}", status_code=204)
def delete_card(card_id: int, db: Session = Depends(get_db)):
    card = _get(db, card_id)
    etapa = card.stage
    db.delete(card)
    db.flush()
    _densify(_siblings(db, etapa))
    db.commit()
    return Response(status_code=204)
