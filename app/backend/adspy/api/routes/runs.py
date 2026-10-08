"""Execuções de coleta (`GET /runs`)."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.db import get_db
from adspy.jobs.scheduler import (
    get_daily_budget,
    get_market_weights,
    market_budgets,
    market_usage_today,
    utcnow,
)
from adspy.markets import GROUP_LABELS, GROUPS, MARKETS, group_of
from adspy.models import CollectRun, Keyword, Page
from adspy.schemas.runs import MarketUsage, MarketUsageList, RunList, RunOut

router = APIRouter(tags=["coleta"])


STALE_DAYS = 7


@router.get("/runs/markets", response_model=MarketUsageList)
def market_usage(db: Session = Depends(get_db)):
    """Anúncios lidos hoje por grupo de mercado, contra a fatia do orçamento de cada um."""
    agora = utcnow()
    pesos = get_market_weights(db)
    limites = market_budgets(db)
    usados = market_usage_today(db, agora)
    ligadas = dict.fromkeys(GROUPS, 0)
    for pais, n in db.execute(
        select(Keyword.country, func.count()).where(Keyword.active.is_(True)).group_by(
            Keyword.country
        )
    ):
        ligadas[group_of(pais)] += int(n)
    semana = dict.fromkeys(GROUPS, 0)
    for pais, lidos in db.execute(
        select(CollectRun.country, func.coalesce(func.sum(CollectRun.ads_seen), 0))
        .where(
            CollectRun.keyword_id.is_not(None),
            CollectRun.started_at >= agora - timedelta(days=STALE_DAYS),
        )
        .group_by(CollectRun.country)
    ):
        semana[group_of(pais)] += int(lidos)
    return MarketUsageList(
        daily_budget=get_daily_budget(db),
        items=[
            MarketUsage(
                group=g,
                label=GROUP_LABELS[g],
                countries=[m.code for m in MARKETS if m.group == g],
                weight=pesos[g],
                budget=limites[g],
                used=usados[g],
                active_keywords=ligadas[g],
                ads_7d=semana[g],
                stale=ligadas[g] > 0 and semana[g] == 0,
            )
            for g in GROUPS
        ],
    )


@router.get("/runs", response_model=RunList)
def list_runs(
    kind: str | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=100),
    db: Session = Depends(get_db),
):
    conds = []
    if kind:
        conds.append(CollectRun.kind == kind)
    if status:
        conds.append(CollectRun.status == status)
    total = db.execute(select(func.count(CollectRun.id)).where(*conds)).scalar_one()
    rows = db.execute(
        select(CollectRun, Keyword.term, Page.name)
        .outerjoin(Keyword, Keyword.id == CollectRun.keyword_id)
        .outerjoin(Page, Page.id == CollectRun.page_id)
        .where(*conds)
        .order_by(CollectRun.started_at.desc(), CollectRun.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    items = [
        RunOut(
            id=r.id,
            kind=r.kind,
            keyword_id=r.keyword_id,
            keyword_term=termo,
            page_id=r.page_id,
            page_name=nome_pagina,
            country=r.country,
            started_at=r.started_at,
            finished_at=r.finished_at,
            status=r.status,
            complete=r.complete,
            ads_seen=r.ads_seen,
            ads_new=r.ads_new,
            ads_qualified=r.ads_qualified,
            error=r.error,
        )
        for r, termo, nome_pagina in rows
    ]
    return RunList(items=items, total=total, page=page, page_size=page_size)
