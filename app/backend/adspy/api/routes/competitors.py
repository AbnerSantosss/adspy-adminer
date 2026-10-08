"""Concorrentes: cadastro, páginas ligadas, diff do período e série diária."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.competitors.diff import competitor_diff
from adspy.competitors.service import (
    MSG_ENTRADA_INVALIDA,
    attach_page,
    detach_page,
    parse_page_input,
)
from adspy.db import get_db
from adspy.jobs.scheduler import local_day, utcnow
from adspy.models import Competitor, Creative, Page, PageDailyStat
from adspy.schemas.competitors import (
    CompetitorCreate,
    CompetitorDiff,
    CompetitorList,
    CompetitorOut,
    CompetitorPageIn,
    CompetitorPageOut,
    CompetitorPatch,
    CompetitorStats,
    StatPoint,
)

router = APIRouter(tags=["concorrentes"])

MSG_NAO_ACHADO = "Concorrente não encontrado."
MSG_PAGINA_NAO_LIGADA = "Essa página não está ligada a esse concorrente."
MSG_NOME_VAZIO = "O nome do concorrente não pode ficar vazio."


def _get(db: Session, competitor_id: int) -> Competitor:
    c = db.get(Competitor, competitor_id)
    if c is None:
        raise HTTPException(status_code=404, detail=MSG_NAO_ACHADO)
    return c


def _clean_name(name: str) -> str:
    limpo = " ".join(name.split())
    if not limpo:
        raise HTTPException(status_code=422, detail=MSG_NOME_VAZIO)
    return limpo


def _active_by_page(db: Session, page_ids: list[int]) -> dict[int, int]:
    if not page_ids:
        return {}
    rows = db.execute(
        select(Creative.page_id, func.count())
        .where(Creative.page_id.in_(page_ids), Creative.is_active.is_(True))
        .group_by(Creative.page_id)
    ).all()
    return {pid: int(n) for pid, n in rows}


def _page_out(p: Page, ativos: dict[int, int]) -> CompetitorPageOut:
    return CompetitorPageOut(
        id=p.id,
        page_id=p.page_id,
        name=p.name,
        tracking=p.tracking,
        active_creatives=ativos.get(p.id, 0),
        last_complete_collect_at=p.last_complete_collect_at,
    )


def _outs(db: Session, competitors: list[Competitor]) -> list[CompetitorOut]:
    """Monta os concorrentes com páginas e contadores, em poucas consultas."""
    if not competitors:
        return []
    ids = [c.id for c in competitors]
    paginas = (
        db.execute(
            select(Page).where(Page.competitor_id.in_(ids)).order_by(Page.name, Page.id)
        )
        .scalars()
        .all()
    )
    page_ids = [p.id for p in paginas]
    ativos = _active_by_page(db, page_ids)

    agora = utcnow()
    desde_dia = local_day(agora) - timedelta(days=7)
    novos: dict[int, int] = {}
    pausados: dict[int, int] = {}
    if page_ids:
        novos = {
            pid: int(n)
            for pid, n in db.execute(
                select(Creative.page_id, func.count())
                .where(
                    Creative.page_id.in_(page_ids),
                    Creative.first_seen_at >= agora - timedelta(days=7),
                )
                .group_by(Creative.page_id)
            ).all()
        }
        pausados = {
            pid: int(n)
            for pid, n in db.execute(
                select(Creative.page_id, func.count())
                .where(
                    Creative.page_id.in_(page_ids),
                    Creative.is_active.is_(False),
                    Creative.inactive_since >= desde_dia,
                )
                .group_by(Creative.page_id)
            ).all()
        }

    saida = []
    for c in competitors:
        minhas = [p for p in paginas if p.competitor_id == c.id]
        saida.append(
            CompetitorOut(
                id=c.id,
                name=c.name,
                notes=c.notes,
                created_at=c.created_at,
                pages=[_page_out(p, ativos) for p in minhas],
                active_creatives=sum(ativos.get(p.id, 0) for p in minhas),
                new_7d=sum(novos.get(p.id, 0) for p in minhas),
                paused_7d=sum(pausados.get(p.id, 0) for p in minhas),
            )
        )
    return saida


@router.get("/competitors", response_model=CompetitorList)
def list_competitors(db: Session = Depends(get_db)):
    rows = db.execute(select(Competitor).order_by(Competitor.name, Competitor.id)).scalars().all()
    items = _outs(db, list(rows))
    return CompetitorList(items=items, total=len(items))


@router.post("/competitors", response_model=CompetitorOut, status_code=201)
def create_competitor(body: CompetitorCreate, db: Session = Depends(get_db)):
    c = Competitor(name=_clean_name(body.name), notes=(body.notes or "").strip() or None)
    db.add(c)
    db.commit()
    db.refresh(c)
    return _outs(db, [c])[0]


@router.patch("/competitors/{competitor_id}", response_model=CompetitorOut)
def patch_competitor(competitor_id: int, body: CompetitorPatch, db: Session = Depends(get_db)):
    c = _get(db, competitor_id)
    campos = body.model_dump(exclude_unset=True)
    if "name" in campos:
        if campos["name"] is None:
            raise HTTPException(status_code=422, detail=MSG_NOME_VAZIO)
        c.name = _clean_name(campos["name"])
    if "notes" in campos:
        c.notes = (campos["notes"] or "").strip() or None
    db.commit()
    db.refresh(c)
    return _outs(db, [c])[0]


@router.delete("/competitors/{competitor_id}", status_code=204)
def delete_competitor(competitor_id: int, db: Session = Depends(get_db)):
    c = _get(db, competitor_id)
    for p in db.execute(select(Page).where(Page.competitor_id == c.id)).scalars():
        detach_page(p)
    db.flush()
    db.delete(c)
    db.commit()
    return Response(status_code=204)


@router.post(
    "/competitors/{competitor_id}/pages", response_model=CompetitorPageOut, status_code=201
)
def add_page(competitor_id: int, body: CompetitorPageIn, db: Session = Depends(get_db)):
    c = _get(db, competitor_id)
    page_id = parse_page_input(body.text)
    if page_id is None:
        raise HTTPException(status_code=422, detail=MSG_ENTRADA_INVALIDA)
    page = attach_page(db, c, page_id)
    db.commit()
    return _page_out(page, _active_by_page(db, [page.id]))


@router.delete("/competitors/{competitor_id}/pages/{page_ref}", status_code=204)
def remove_page(competitor_id: int, page_ref: str, db: Session = Depends(get_db)):
    """`page_ref`: id interno da página (o `id` da lista) ou o número da Meta (`page_id`)."""
    _get(db, competitor_id)
    page = None
    if page_ref.isdigit() and int(page_ref) < 2**62:
        page = db.get(Page, int(page_ref))
        if page is not None and page.competitor_id != competitor_id:
            page = None
    if page is None:
        page = db.execute(
            select(Page).where(Page.page_id == page_ref, Page.competitor_id == competitor_id)
        ).scalar_one_or_none()
    if page is None:
        raise HTTPException(status_code=404, detail=MSG_PAGINA_NAO_LIGADA)
    detach_page(page)
    db.commit()
    return Response(status_code=204)


@router.get("/competitors/{competitor_id}/diff", response_model=CompetitorDiff)
def get_diff(
    competitor_id: int,
    days: int = Query(7, description="período em dias: 1 ou 7"),
    db: Session = Depends(get_db),
):
    _get(db, competitor_id)
    if days not in (1, 7):
        raise HTTPException(status_code=422, detail="O período (days) deve ser 1 ou 7 dias.")
    return CompetitorDiff(**competitor_diff(db, competitor_id, days, utcnow()))


@router.get("/competitors/{competitor_id}/stats", response_model=CompetitorStats)
def get_stats(
    competitor_id: int,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    _get(db, competitor_id)
    desde = local_day(utcnow()) - timedelta(days=days - 1)
    rows = db.execute(
        select(
            PageDailyStat.day,
            func.sum(PageDailyStat.active_creatives),
            func.sum(PageDailyStat.active_ads),
            func.sum(PageDailyStat.new_creatives),
            func.sum(PageDailyStat.paused_creatives),
        )
        .join(Page, Page.id == PageDailyStat.page_id)
        .where(Page.competitor_id == competitor_id, PageDailyStat.day >= desde)
        .group_by(PageDailyStat.day)
        .order_by(PageDailyStat.day)
    ).all()
    return CompetitorStats(
        series=[
            StatPoint(
                day=d, active_creatives=int(a), active_ads=int(b),
                new_creatives=int(n), paused_creatives=int(p),
            )
            for d, a, b, n, p in rows
        ]
    )
