"""Peças comuns às rotas de criativos e produtos (o prefixo `_` tira este módulo da descoberta)."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.jobs.queue import enqueue
from adspy.markets import GLOBAL, normalize_country
from adspy.models import Job, LandingPage
from adspy.schemas.creatives import Funnel, LandingInfo
from adspy.schemas.keywords import JobQueued

MANUAL_PRIORITY = 10


def today() -> date:
    """Data de hoje no fuso do app (TZ do .env)."""
    try:
        return datetime.now(ZoneInfo(settings.tz)).date()
    except Exception:  # fuso inválido ou sem tzdata: usa a data do relógio local
        return date.today()


def flatten(values: list[str] | None) -> list[str]:
    """Aceita `a=1&a=2` e `a=1,2`."""
    saida: list[str] = []
    for v in values or []:
        saida.extend(p.strip() for p in v.split(",") if p.strip())
    return saida


def like_escape(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def market_codes(values: list[str] | None) -> list[str]:
    """Países pedidos no filtro, normalizados (UK vira GB). `ALL` e vazio = sem filtro."""
    codigos = [normalize_country(p) for p in flatten(values)]
    return list(dict.fromkeys(c for c in codigos if c and c != "ALL"))


def country_condition(column, paises: list[str]):
    """Filtro de mercado sobre uma coluna `text[]`.

    O marcador `GLOBAL` (criativo de página coletada em todos os países, sem país conhecido)
    aparece em qualquer mercado escolhido.
    """
    return column.overlap(list(dict.fromkeys([*paises, GLOBAL])))


def media_url(path: str | None) -> str | None:
    """URL pública de um arquivo de `MEDIA_DIR` (caminho relativo), ou None."""
    return f"/media/{path}" if path else None


def funnel_of(landing: LandingPage | None) -> Funnel | None:
    if landing is None:
        return None
    return Funnel(
        checkout=landing.checkout,
        info_platform=landing.info_platform,
        store_platform=landing.store_platform,
        vsl_player=landing.vsl_player,
        cloaker_suspect=landing.cloaker_suspect,
    )


def landing_info(landing: LandingPage | None) -> LandingInfo | None:
    if landing is None:
        return None
    return LandingInfo(
        id=landing.id,
        first_url=landing.first_url,
        final_url=landing.final_url,
        domain=landing.domain,
        title=landing.title,
        price=float(landing.price) if landing.price is not None else None,
        currency=landing.currency,
        checkout=landing.checkout,
        info_platform=landing.info_platform,
        store_platform=landing.store_platform,
        vsl_player=landing.vsl_player,
        pixels=dict(landing.pixels or {}),
        text_excerpt=landing.text_excerpt,
        screenshot_url=media_url(landing.screenshot_path),
        cloaker_suspect=landing.cloaker_suspect,
        status=landing.status,
        http_status=landing.http_status,
        last_checked_at=landing.last_checked_at,
        last_error=landing.last_error,
        price_note=landing.price_note,
    )


def enqueue_manual(
    db: Session,
    queue: str,
    kind: str,
    payload: dict,
    dedupe_key: str,
    priority: int = MANUAL_PRIORITY,
) -> JobQueued:
    """Enfileira uma tarefa pedida pelo usuário. Se já há igual na fila, devolve a existente."""
    job = enqueue(db, queue, kind, payload, dedupe_key=dedupe_key, priority=priority)
    if job is not None:
        db.commit()
        return JobQueued(queued=True, job_id=job.id)
    db.rollback()
    existente = db.execute(
        select(Job.id)
        .where(Job.dedupe_key == dedupe_key, Job.status.in_(("pending", "running")))
        .order_by(Job.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    return JobQueued(queued=False, job_id=existente)
