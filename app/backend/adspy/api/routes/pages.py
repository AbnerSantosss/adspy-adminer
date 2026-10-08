"""Páginas anunciantes: listagem, detalhe, ajuste de acompanhamento e coleta manual."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.db import get_db
from adspy.jobs.queue import enqueue
from adspy.models import CollectRun, Creative, Job, Page, PageDailyStat
from adspy.schemas.keywords import JobQueued
from adspy.schemas.pages import (
    PageDaily,
    PageDetail,
    PageList,
    PageOut,
    PagePatch,
    PageRun,
)

router = APIRouter(tags=["páginas"])

MANUAL_COLLECT_PRIORITY = 10
MSG_NAO_ACHADA = "Página não encontrada."
TRACKING_VALIDOS = ("none", "watch", "auto")
DAILY_DAYS = 90
RUNS_LIMIT = 10


def _counts_subquery():
    """Contadores de criativos por página (ativos, total, qualificados)."""
    return (
        select(
            Creative.page_id.label("page_id"),
            func.count().filter(Creative.is_active.is_(True)).label("active"),
            func.count().label("total"),
            func.count().filter(Creative.qualified.is_(True)).label("qualified"),
        )
        .group_by(Creative.page_id)
        .subquery()
    )


def _out(p: Page, ativos: int, total: int, qualificados: int) -> dict:
    return {
        "id": p.id,
        "page_id": p.page_id,
        "name": p.name,
        "profile_uri": p.profile_uri,
        "like_count": p.like_count,
        "categories": p.categories,
        "home_country": p.home_country,
        "tracking": p.tracking,
        "competitor_id": p.competitor_id,
        "collect_interval_h": p.collect_interval_h,
        "next_collect_at": p.next_collect_at,
        "last_complete_collect_at": p.last_complete_collect_at,
        "priority": p.priority,
        "first_seen_at": p.first_seen_at,
        "active_creatives": int(ativos or 0),
        "total_creatives": int(total or 0),
        "qualified_creatives": int(qualificados or 0),
    }


def _get_page(db: Session, page_pk: int) -> Page:
    p = db.get(Page, page_pk)
    if p is None:
        raise HTTPException(status_code=404, detail=MSG_NAO_ACHADA)
    return p


def _detail(db: Session, p: Page) -> PageDetail:
    ativos, total, qualificados = db.execute(
        select(
            func.count().filter(Creative.is_active.is_(True)),
            func.count(),
            func.count().filter(Creative.qualified.is_(True)),
        ).where(Creative.page_id == p.id)
    ).one()
    daily = db.execute(
        select(PageDailyStat)
        .where(PageDailyStat.page_id == p.id)
        .order_by(PageDailyStat.day.desc())
        .limit(DAILY_DAYS)
    ).scalars().all()
    runs = db.execute(
        select(CollectRun)
        .where(CollectRun.page_id == p.id)
        .order_by(CollectRun.started_at.desc(), CollectRun.id.desc())
        .limit(RUNS_LIMIT)
    ).scalars().all()
    return PageDetail(
        **_out(p, ativos, total, qualificados),
        daily=[
            PageDaily(
                day=d.day,
                active_creatives=d.active_creatives,
                active_ads=d.active_ads,
                new_creatives=d.new_creatives,
                paused_creatives=d.paused_creatives,
            )
            for d in reversed(daily)  # do mais antigo para o mais novo
        ],
        runs=[
            PageRun(
                id=r.id,
                started_at=r.started_at,
                finished_at=r.finished_at,
                status=r.status,
                complete=r.complete,
                ads_seen=r.ads_seen,
                ads_new=r.ads_new,
                ads_qualified=r.ads_qualified,
                error=r.error,
            )
            for r in runs
        ],
    )


@router.get("/pages", response_model=PageList)
def list_pages(
    tracking: str | None = None,
    q: str | None = None,
    competitor_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=200),
    db: Session = Depends(get_db),
):
    if tracking is not None and tracking not in TRACKING_VALIDOS:
        raise HTTPException(
            status_code=422, detail="Acompanhamento inválido: use none, watch ou auto."
        )
    conds = []
    if tracking:
        conds.append(Page.tracking == tracking)
    if competitor_id is not None:
        conds.append(Page.competitor_id == competitor_id)
    termo = " ".join(q.split()) if q else ""
    if termo:
        padrao = "%" + termo.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        conds.append(Page.name.ilike(padrao, escape="\\") | Page.page_id.ilike(padrao, escape="\\"))

    total = db.execute(select(func.count(Page.id)).where(*conds)).scalar_one()
    cont = _counts_subquery()
    ativos = func.coalesce(cont.c.active, 0)
    rows = db.execute(
        select(Page, ativos, func.coalesce(cont.c.total, 0), func.coalesce(cont.c.qualified, 0))
        .outerjoin(cont, cont.c.page_id == Page.id)
        .where(*conds)
        .order_by(ativos.desc(), Page.priority.desc(), Page.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    items = [PageOut(**_out(p, a, t, ql)) for p, a, t, ql in rows]
    return PageList(items=items, total=total, page=page, page_size=page_size)


@router.get("/pages/{page_pk}", response_model=PageDetail)
def get_page(page_pk: int, db: Session = Depends(get_db)):
    return _detail(db, _get_page(db, page_pk))


@router.patch("/pages/{page_pk}", response_model=PageDetail)
def patch_page(page_pk: int, body: PagePatch, db: Session = Depends(get_db)):
    p = _get_page(db, page_pk)
    campos = body.model_dump(exclude_unset=True)
    for obrigatorio in ("tracking", "collect_interval_h", "priority"):
        if obrigatorio in campos and campos[obrigatorio] is None:
            raise HTTPException(status_code=422, detail=f"O campo {obrigatorio} não pode ser nulo.")
    for campo, valor in campos.items():
        setattr(p, campo, valor)
    # passou a ser acompanhada e ainda não tem data de coleta: entra na fila do agendador agora
    if p.tracking in ("watch", "auto") and p.next_collect_at is None:
        p.next_collect_at = func.now()
    p.updated_at = func.now()
    db.commit()
    db.refresh(p)
    return _detail(db, p)


@router.post("/pages/{page_pk}/collect", response_model=JobQueued)
def collect_page_now(page_pk: int, db: Session = Depends(get_db)):
    _get_page(db, page_pk)
    dedupe = f"collect_page:{page_pk}"
    job = enqueue(
        db,
        "collect",
        "collect_page",
        {"page_id": page_pk, "manual": True},
        dedupe_key=dedupe,
        priority=MANUAL_COLLECT_PRIORITY,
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

