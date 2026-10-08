"""Bola de neve: página com funil de venda detectado entra no acompanhamento (§8.2, item 6).

Quando a página de venda de um criativo tem checkout, plataforma de infoproduto ou de loja, a
página anunciante que está em `tracking = 'none'` passa a `auto` e ganha coleta completa diária.

Teto (`auto_pages_limit`, padrão 150): com o teto cheio, sai do acompanhamento a página `auto`
de menor `priority` que **não** tenha criativo ativo qualificado
([[criativos-campeoes-e-modelagem]] §7). Se ninguém puder sair, a página nova não é promovida.
Páginas `watch` (concorrentes) nunca são tocadas.
"""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.jobs.scheduler import get_setting
from adspy.models import Creative, LandingPage, Page

log = logging.getLogger(__name__)

DEFAULT_INTERVAL_H = 24


def auto_pages_limit(session: Session) -> int:
    """Teto de páginas automáticas: configuração `auto_pages_limit`, senão o valor do .env."""
    valor = get_setting(session, "auto_pages_limit", settings.auto_pages_limit)
    try:
        return max(0, int(valor))
    except (TypeError, ValueError):
        return settings.auto_pages_limit


def default_interval_h(session: Session) -> int:
    valor = get_setting(session, "collect_default_interval_h", DEFAULT_INTERVAL_H)
    try:
        return max(1, int(valor))
    except (TypeError, ValueError):
        return DEFAULT_INTERVAL_H


def _has_funnel(landing: LandingPage) -> bool:
    return bool(landing.checkout or landing.info_platform or landing.store_platform)


def _evict_candidate(session: Session) -> Page | None:
    """Página `auto` de menor `priority` e sem criativo ativo qualificado (None se não houver)."""
    protegido = exists().where(
        Creative.page_id == Page.id, Creative.is_active.is_(True), Creative.qualified.is_(True)
    )
    return session.execute(
        select(Page)
        .where(Page.tracking == "auto", ~protegido)
        .order_by(Page.priority.asc(), Page.id.asc())
        .limit(1)
    ).scalar_one_or_none()


def maybe_promote_page(
    session: Session, page: Page, landing: LandingPage, now: datetime, limit: int
) -> bool:
    """Promove `page` para `auto` se a landing tem funil e a página está em `none`.

    Devolve True se promoveu. Com o teto cheio, tira do acompanhamento a pior página `auto`
    que possa sair; sem candidata, não promove e registra no log.
    """
    if page.tracking != "none" or not _has_funnel(landing):
        return False

    ativas = session.scalar(
        select(func.count()).select_from(Page).where(Page.tracking == "auto")
    ) or 0
    if ativas >= limit:
        sai = _evict_candidate(session)
        if sai is None:
            log.info(
                "Bola de neve: teto de %s páginas automáticas cheio e nenhuma pode sair; "
                "página '%s' não foi promovida",
                limit, page.name,
            )
            return False
        sai.tracking = "none"
        sai.next_collect_at = None
        sai.updated_at = now
        log.info(
            "Bola de neve: página '%s' saiu do acompanhamento (menor nota, sem criativo ativo "
            "qualificado) para dar lugar a '%s'",
            sai.name, page.name,
        )

    page.tracking = "auto"
    page.collect_interval_h = default_interval_h(session)
    page.next_collect_at = now
    page.updated_at = now
    session.flush()
    log.info("Bola de neve: página '%s' promovida para acompanhamento automático", page.name)
    return True
