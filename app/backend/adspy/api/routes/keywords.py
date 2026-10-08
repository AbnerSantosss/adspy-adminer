"""Palavras-chave: cadastro e disparo manual de coleta."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from adspy.db import get_db
from adspy.jobs.queue import enqueue
from adspy.models import Job, Keyword
from adspy.schemas.keywords import (
    JobQueued,
    KeywordCreate,
    KeywordList,
    KeywordOut,
    KeywordPatch,
)

router = APIRouter(tags=["palavras-chave"])

# Idioma padrão quando o cadastro não informa (só os países que o projeto usa).
IDIOMA_POR_PAIS = {
    "BR": "pt", "PT": "pt", "AO": "pt", "MZ": "pt",
    "MX": "es", "ES": "es", "AR": "es", "CO": "es", "CL": "es", "PE": "es",
}
MANUAL_RUN_PRIORITY = 10
MSG_DUPLICADA = "Essa palavra-chave já está cadastrada para esse país."
MSG_NAO_ACHADA = "Palavra-chave não encontrada."


def _out(k: Keyword) -> KeywordOut:
    rendimento = k.ads_qualified_total / k.ads_seen_total if k.ads_seen_total else None
    return KeywordOut(
        id=k.id,
        term=k.term,
        country=k.country,
        language=k.language,
        niche=k.niche,
        active=k.active,
        interval_h=k.interval_h,
        max_ads=k.max_ads,
        last_run_at=k.last_run_at,
        next_run_at=k.next_run_at,
        ads_seen_total=k.ads_seen_total,
        ads_qualified_total=k.ads_qualified_total,
        yield_rate=rendimento,
    )


def _get(db: Session, keyword_id: int) -> Keyword:
    k = db.get(Keyword, keyword_id)
    if k is None:
        raise HTTPException(status_code=404, detail=MSG_NAO_ACHADA)
    return k


def _duplicate_exists(db: Session, term: str, country: str, ignore_id: int | None = None) -> bool:
    stmt = select(Keyword.id).where(
        func.lower(Keyword.term) == term.lower(), Keyword.country == country
    )
    if ignore_id is not None:
        stmt = stmt.where(Keyword.id != ignore_id)
    return db.execute(stmt.limit(1)).first() is not None


@router.get("/keywords", response_model=KeywordList)
def list_keywords(db: Session = Depends(get_db)):
    rows = db.execute(
        select(Keyword).order_by(Keyword.active.desc(), Keyword.country, Keyword.term)
    ).scalars()
    items = [_out(k) for k in rows]
    return KeywordList(items=items, total=len(items))


@router.post("/keywords", response_model=KeywordOut, status_code=201)
def create_keyword(body: KeywordCreate, db: Session = Depends(get_db)):
    if _duplicate_exists(db, body.term, body.country):
        raise HTTPException(status_code=409, detail=MSG_DUPLICADA)
    k = Keyword(
        term=body.term,
        country=body.country,
        language=body.language or IDIOMA_POR_PAIS.get(body.country, "en"),
        niche=body.niche,
        active=body.active,
        interval_h=body.interval_h,
        max_ads=body.max_ads,
        next_run_at=func.now() if body.active else None,
    )
    db.add(k)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=MSG_DUPLICADA) from None
    db.refresh(k)
    return _out(k)


@router.patch("/keywords/{keyword_id}", response_model=KeywordOut)
def patch_keyword(keyword_id: int, body: KeywordPatch, db: Session = Depends(get_db)):
    k = _get(db, keyword_id)
    campos = body.model_dump(exclude_unset=True)
    for obrigatorio in ("term", "country", "language", "interval_h", "max_ads", "active"):
        if obrigatorio in campos and campos[obrigatorio] is None:
            raise HTTPException(status_code=422, detail=f"O campo {obrigatorio} não pode ser nulo.")
    novo_termo = campos.get("term", k.term)
    novo_pais = campos.get("country", k.country)
    if (novo_termo, novo_pais) != (k.term, k.country) and _duplicate_exists(
        db, novo_termo, novo_pais, ignore_id=k.id
    ):
        raise HTTPException(status_code=409, detail=MSG_DUPLICADA)
    for campo, valor in campos.items():
        setattr(k, campo, valor)
    # reativada sem data de próxima coleta: entra na fila do agendador agora
    if campos.get("active") and k.next_run_at is None:
        k.next_run_at = func.now()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=MSG_DUPLICADA) from None
    db.refresh(k)
    return _out(k)


@router.delete("/keywords/{keyword_id}", status_code=204)
def delete_keyword(keyword_id: int, db: Session = Depends(get_db)):
    k = _get(db, keyword_id)
    db.delete(k)
    db.commit()
    return Response(status_code=204)


@router.post("/keywords/{keyword_id}/run", response_model=JobQueued)
def run_keyword(keyword_id: int, db: Session = Depends(get_db)):
    _get(db, keyword_id)
    dedupe = f"collect_keyword:{keyword_id}"
    job = enqueue(
        db,
        "collect",
        "collect_keyword",
        {"keyword_id": keyword_id, "manual": True},
        dedupe_key=dedupe,
        priority=MANUAL_RUN_PRIORITY,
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
