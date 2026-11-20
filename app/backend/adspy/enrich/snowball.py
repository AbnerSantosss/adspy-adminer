"""Bola de neve: página com funil de venda detectado entra no acompanhamento (§8.2, item 6).

Quando a página de venda de um criativo tem checkout, plataforma de infoproduto ou de loja, a
página anunciante que está em `tracking = 'none'` passa a `auto` e ganha coleta completa diária.

Teto (`auto_pages_limit`, padrão 150): com o teto cheio, sai do acompanhamento a página `auto`
de menor `priority` que **não** tenha criativo ativo qualificado
([[criativos-campeoes-e-modelagem]] §7). Se ninguém puder sair, a página nova não é promovida.
Páginas `watch` (concorrentes) nunca são tocadas.

Nichos sensíveis (plano v5, [[plano-v5-nichos-sensiveis]] §8): página em `none` com
`sens_ads >= promote_min_sensitive_ads` passa a `auto` com `sens_promoted_at`, intervalo
`page_interval_h` e teto próprio (`max_auto_pages`), separado do teto acima. Com o teto cheio,
sai a página sensível de menor `sens_ads` se a nova tiver mais. Essas páginas são coletadas pela
fatia sensível do agendador e não contam no teto das páginas de funil.
"""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.jobs.scheduler import get_sensitive_config, get_setting, sensitive_int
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
    """Página `auto` de menor `priority` e sem criativo ativo qualificado (None se não houver).

    Só as do funil: as da bola de neve sensível (`sens_promoted_at`) têm teto próprio.
    """
    protegido = exists().where(
        Creative.page_id == Page.id, Creative.is_active.is_(True), Creative.qualified.is_(True)
    )
    return session.execute(
        select(Page)
        .where(Page.tracking == "auto", Page.sens_promoted_at.is_(None), ~protegido)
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
        select(func.count())
        .select_from(Page)
        .where(Page.tracking == "auto", Page.sens_promoted_at.is_(None))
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


def promote_sensitive_pages(session: Session, page_ids: list[int], now: datetime) -> int:
    """Bola de neve dos nichos sensíveis (plano v5): promove as páginas com anúncios sensíveis.

    Chamada pela classificação depois de cada lote, com as páginas que tiveram `sens_ads`
    atualizado. Só mexe em página `none` (as `auto` do funil e as `watch` já são coletadas).
    Devolve quantas foram promovidas. Não faz commit.
    """
    if not page_ids:
        return 0
    cfg = get_sensitive_config(session)
    if not cfg["enabled"]:
        return 0
    minimo = sensitive_int(cfg, "promote_min_sensitive_ads", 1)
    teto = sensitive_int(cfg, "max_auto_pages", 0)
    intervalo = sensitive_int(cfg, "page_interval_h", 1)
    if teto <= 0:
        return 0
    candidatas = session.execute(
        select(Page)
        .where(
            Page.id.in_(sorted(set(page_ids))),
            Page.tracking == "none",
            Page.sens_ads >= minimo,
        )
        .order_by(Page.sens_ads.desc(), Page.id)
    ).scalars().all()
    if not candidatas:
        return 0
    sensivel = (Page.tracking == "auto", Page.sens_promoted_at.is_not(None))
    ocupadas = session.scalar(select(func.count()).select_from(Page).where(*sensivel)) or 0
    n = 0
    for page in candidatas:
        if ocupadas >= teto:
            sai = session.execute(
                select(Page)
                .where(*sensivel, Page.id != page.id)
                .order_by(Page.sens_ads.asc(), Page.sens_promoted_at.asc(), Page.id.asc())
                .limit(1)
            ).scalar_one_or_none()
            if sai is None or (sai.sens_ads or 0) >= (page.sens_ads or 0):
                log.info(
                    "Bola de neve sensível: teto de %s páginas cheio; '%s' (%s anúncios "
                    "sensíveis) não foi promovida",
                    teto, page.name, page.sens_ads,
                )
                break  # as próximas têm ainda menos anúncios sensíveis
            sai.tracking = "none"
            sai.next_collect_at = None
            sai.sens_promoted_at = None
            sai.updated_at = now
            ocupadas -= 1
            log.info(
                "Bola de neve sensível: página '%s' (%s anúncios sensíveis) saiu para dar lugar "
                "a '%s' (%s)",
                sai.name, sai.sens_ads, page.name, page.sens_ads,
            )
        page.tracking = "auto"
        page.collect_interval_h = intervalo
        page.next_collect_at = now
        page.sens_promoted_at = now
        page.updated_at = now
        ocupadas += 1
        n += 1
        session.flush()
        log.info(
            "Bola de neve sensível: página '%s' (%s anúncios sensíveis) promovida",
            page.name, page.sens_ads,
        )
    return n
