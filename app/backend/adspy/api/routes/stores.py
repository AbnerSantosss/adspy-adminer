"""Lojas vencedoras (`GET /stores`): ranking das páginas anunciantes (plano v3, D-06).

Cada linha é uma página que anuncia, com o site para onde ela mais manda tráfego. Os números vêm
dos criativos qualificados e ativos; o crescimento vem de `page_daily_stats` e fica vazio quando
ainda não há foto de 7 dias atrás.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from adspy.api.routes._shared import country_condition, like_escape, market_codes, today
from adspy.competitors.service import attach_page
from adspy.db import get_db
from adspy.ingest.destination import host_of, registrable_domain
from adspy.models import Competitor, Creative, LandingPage, Page, PageDailyStat
from adspy.schemas.stores import StoreFollowOut, StoreList, StoreOut

router = APIRouter(tags=["lojas"])

SORTS = ("active_creatives", "active_ads", "champions", "growth", "likes")
GROWTH_DAYS = 7
GROWTH_TOLERANCE = 2


def _top_domains(db: Session, page_ids: list[int]) -> dict[int, dict]:
    """Site principal de cada página: o domínio com mais criativos ativos, e o funil dele."""
    if not page_ids:
        return {}
    rows = db.execute(
        select(
            Creative.page_id,
            Creative.link_url,
            LandingPage.domain,
            LandingPage.store_platform,
            LandingPage.checkout,
            LandingPage.info_platform,
        )
        .outerjoin(LandingPage, LandingPage.id == Creative.landing_page_id)
        .where(
            Creative.page_id.in_(page_ids),
            Creative.qualified.is_(True),
            Creative.is_active.is_(True),
        )
    ).all()
    contagem: dict[int, dict[str, int]] = {}
    funil: dict[tuple[int, str], dict] = {}
    for pid, link, dominio, loja, checkout, info in rows:
        d = dominio or registrable_domain(host_of(link))
        if not d:
            continue
        contagem.setdefault(pid, {})
        contagem[pid][d] = contagem[pid].get(d, 0) + 1
        atual = funil.setdefault((pid, d), {})
        for chave, valor in (
            ("store_platform", loja), ("checkout", checkout), ("info_platform", info)
        ):
            if valor and not atual.get(chave):
                atual[chave] = valor
    saida: dict[int, dict] = {}
    for pid, dominios in contagem.items():
        principal = min(dominios, key=lambda d: (-dominios[d], d))
        saida[pid] = {
            "domain": principal, "domains_count": len(dominios), **funil.get((pid, principal), {})
        }
    return saida


def _growth(db: Session, page_ids: list[int], hoje) -> dict[int, int]:
    """Anúncios ativos de ~7 dias atrás por página (foto mais próxima de hoje-7)."""
    if not page_ids:
        return {}
    alvo = hoje - timedelta(days=GROWTH_DAYS)
    rows = db.execute(
        select(PageDailyStat.page_id, PageDailyStat.day, PageDailyStat.active_ads).where(
            PageDailyStat.page_id.in_(page_ids),
            PageDailyStat.day >= alvo - timedelta(days=GROWTH_TOLERANCE),
            PageDailyStat.day <= alvo + timedelta(days=GROWTH_TOLERANCE),
        )
    ).all()
    melhor: dict[int, tuple[int, int]] = {}
    for pid, dia, ads in rows:
        dist = abs((dia - alvo).days)
        if pid not in melhor or dist < melhor[pid][0]:
            melhor[pid] = (dist, ads)
    return {pid: ads for pid, (_d, ads) in melhor.items()}


@router.get("/stores", response_model=StoreList)
def list_stores(
    q: str | None = None,
    country: list[str] | None = Query(None),
    page_category: list[str] | None = Query(None),
    min_active_creatives: int = Query(1, ge=1),
    sort: Literal["active_creatives", "active_ads", "champions", "growth", "likes"] = (
        "active_creatives"
    ),
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=100),
    db: Session = Depends(get_db),
):
    hoje = today()
    conds = [Creative.qualified.is_(True), Creative.is_active.is_(True)]
    paises = market_codes(country)
    if paises:
        conds.append(country_condition(Creative.countries, paises))
    categorias = [c.strip() for c in page_category or [] if c and c.strip()]
    if categorias:
        conds.append(Page.categories.overlap(categorias))
    if q and q.strip():
        for termo in q.split():
            padrao = f"%{like_escape(termo)}%"
            conds.append(
                Page.name.ilike(padrao, escape="\\") | Creative.link_url.ilike(padrao, escape="\\")
            )

    criativos = func.count(Creative.id)
    anuncios = func.coalesce(func.sum(Creative.active_ads), 0)
    campeoes = func.coalesce(
        func.sum(case((Creative.badge == "campeao", 1), else_=0)), 0
    )
    base = (
        select(
            Page.id.label("pid"),
            criativos.label("active_creatives"),
            anuncios.label("active_ads"),
            campeoes.label("champions"),
            func.max(Creative.score).label("best_score"),
            func.min(Creative.start_date).label("oldest_start"),
        )
        .join(Page, Page.id == Creative.page_id)
        .where(*conds)
        .group_by(Page.id)
        .having(criativos >= min_active_creatives)
        .subquery()
    )
    total = db.execute(select(func.count()).select_from(base)).scalar_one()

    match sort:
        case "active_ads":
            ordem = (base.c.active_ads.desc(), base.c.active_creatives.desc(), base.c.pid)
        case "champions":
            ordem = (base.c.champions.desc(), base.c.active_creatives.desc(), base.c.pid)
        case "likes":
            ordem = (
                Page.like_count.desc().nulls_last(),
                base.c.active_creatives.desc(),
                base.c.pid,
            )
        case _:  # active_creatives e growth (o crescimento é ordenado depois, em memória)
            ordem = (base.c.active_creatives.desc(), base.c.active_ads.desc(), base.c.pid)

    consulta = (
        select(base, Page, Competitor.name)
        .join(Page, Page.id == base.c.pid)
        .outerjoin(Competitor, Competitor.id == Page.competitor_id)
        .order_by(*ordem)
    )
    if sort == "growth":
        # crescimento depende da foto de 7 dias atrás: calcula para todas e ordena aqui
        linhas = db.execute(consulta).all()
        antes = _growth(db, [r.pid for r in linhas], hoje)
        linhas.sort(
            key=lambda r: (
                r.pid not in antes,  # sem dado vai para o fim
                -(r.active_ads - antes.get(r.pid, 0)),
                -r.active_creatives,
                r.pid,
            )
        )
        linhas = linhas[(page - 1) * page_size : page * page_size]
    else:
        linhas = db.execute(consulta.limit(page_size).offset((page - 1) * page_size)).all()
        antes = _growth(db, [r.pid for r in linhas], hoje)

    ids = [r.pid for r in linhas]
    dominios = _top_domains(db, ids)
    paises_por_pagina: dict[int, set[str]] = {}
    if ids:
        for pid, lista in db.execute(
            select(Creative.page_id, Creative.countries).where(
                Creative.page_id.in_(ids),
                Creative.qualified.is_(True),
                Creative.is_active.is_(True),
            )
        ):
            paises_por_pagina.setdefault(pid, set()).update(lista or [])

    items = []
    for r in linhas:
        pagina: Page = r.Page
        d = dominios.get(r.pid, {})
        items.append(
            StoreOut(
                id=pagina.id,
                page_id=pagina.page_id,
                name=pagina.name,
                profile_uri=pagina.profile_uri,
                like_count=pagina.like_count,
                categories=list(pagina.categories or []),
                home_country=pagina.home_country,
                tracking=pagina.tracking,
                competitor_id=pagina.competitor_id,
                competitor_name=r.name,
                domain=d.get("domain"),
                domains_count=d.get("domains_count", 0),
                store_platform=d.get("store_platform"),
                checkout=d.get("checkout"),
                info_platform=d.get("info_platform"),
                active_creatives=int(r.active_creatives),
                active_ads=int(r.active_ads),
                champions=int(r.champions),
                best_score=float(r.best_score) if r.best_score is not None else None,
                oldest_start=r.oldest_start,
                countries=sorted(paises_por_pagina.get(r.pid, set())),
                growth_7d_delta=(
                    int(r.active_ads) - antes[r.pid] if r.pid in antes else None
                ),
            )
        )
    return StoreList(items=items, total=total, page=page, page_size=page_size)


@router.post("/stores/{page_ref}/follow", response_model=StoreFollowOut)
def follow_store(page_ref: int, db: Session = Depends(get_db)):
    """Passa a acompanhar a página como concorrente, com um clique.

    Cria um concorrente com o nome da página (ou reaproveita o que ela já tem) e pede uma coleta.
    """
    pagina = db.get(Page, page_ref)
    if pagina is None:
        raise HTTPException(status_code=404, detail="Página não encontrada.")
    if pagina.competitor_id is not None:
        atual = db.get(Competitor, pagina.competitor_id)
        return StoreFollowOut(
            competitor_id=pagina.competitor_id,
            competitor_name=atual.name if atual else pagina.name,
            created=False,
        )
    concorrente = Competitor(name=" ".join(pagina.name.split())[:200] or pagina.page_id)
    db.add(concorrente)
    db.flush()
    attach_page(db, concorrente, pagina.page_id)
    db.commit()
    return StoreFollowOut(
        competitor_id=concorrente.id, competitor_name=concorrente.name, created=True
    )
