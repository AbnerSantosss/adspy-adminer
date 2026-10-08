"""Comparação de períodos de um concorrente: criativos novos, pausados e escalados.

Janela de `days` dias (1 ou 7), contada para trás a partir de `now`:
- novos: `first_seen_at >= now - days`;
- pausados: `inactive_since >= hoje - days` (e o criativo continua inativo);
- escalados: `active_ads` subiu entre o snapshot de `hoje - days` (ou o mais antigo dentro da
  janela) e o último snapshot.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.jobs.scheduler import local_day, utcnow
from adspy.models import Creative, CreativeSnapshot, Page
from adspy.schemas.competitors import ScaledCard
from adspy.schemas.creatives import CreativeCard

LIMITE_POR_LISTA = 200


def _cards(session: Session, where: list, order: list, hoje: date) -> list[CreativeCard]:
    # import tardio: o pacote `routes` descobre todas as rotas (inclusive a de concorrentes,
    # que importa este módulo), então importar no topo criaria um ciclo
    from adspy.api.routes.creatives import _card, _card_select

    stmt = _card_select().where(*where).order_by(*order, Creative.id).limit(LIMITE_POR_LISTA)
    return [_card(row, hoje) for row in session.execute(stmt).all()]


def _scaled_ids(session: Session, page_ids: list[int], since: date) -> dict[int, tuple[int, int]]:
    """creative_id -> (de, para) para os criativos cujo `active_ads` subiu na janela."""
    rows = session.execute(
        select(CreativeSnapshot.creative_id, CreativeSnapshot.day, CreativeSnapshot.active_ads)
        .join(Creative, Creative.id == CreativeSnapshot.creative_id)
        .where(Creative.page_id.in_(page_ids), CreativeSnapshot.day >= since)
        .order_by(CreativeSnapshot.creative_id, CreativeSnapshot.day)
    ).all()
    por_criativo: dict[int, list[int]] = {}
    for cid, _dia, ads in rows:
        por_criativo.setdefault(cid, []).append(ads)
    saida: dict[int, tuple[int, int]] = {}
    for cid, serie in por_criativo.items():
        # a série já começa no snapshot de `since` quando ele existe, senão no mais antigo da janela
        de, para = serie[0], serie[-1]
        if len(serie) >= 2 and para > de:
            saida[cid] = (de, para)
    return saida


def competitor_diff(
    session: Session, competitor_id: int, days: int = 7, now: datetime | None = None
) -> dict:
    """`{days, since, new, paused, scaled}` com os criativos das páginas do concorrente."""
    agora = now or utcnow()
    hoje = local_day(agora)
    since = hoje - timedelta(days=days)
    page_ids = list(
        session.execute(select(Page.id).where(Page.competitor_id == competitor_id)).scalars()
    )
    resultado: dict = {"days": days, "since": since, "new": [], "paused": [], "scaled": []}
    if not page_ids:
        return resultado

    resultado["new"] = _cards(
        session,
        [Creative.page_id.in_(page_ids), Creative.first_seen_at >= agora - timedelta(days=days)],
        [Creative.first_seen_at.desc()],
        hoje,
    )
    resultado["paused"] = _cards(
        session,
        [
            Creative.page_id.in_(page_ids),
            Creative.is_active.is_(False),
            Creative.inactive_since.is_not(None),
            Creative.inactive_since >= since,
        ],
        [Creative.inactive_since.desc()],
        hoje,
    )

    escalados = _scaled_ids(session, page_ids, since)
    if escalados:
        from adspy.api.routes.creatives import _card, _card_select

        stmt = _card_select().where(Creative.id.in_(list(escalados)), Creative.is_active.is_(True))
        itens = []
        for row in session.execute(stmt).all():
            de, para = escalados[row[0].id]
            itens.append(
                ScaledCard(
                    **_card(row, hoje).model_dump(),
                    from_active_ads=de, to_active_ads=para, delta=para - de,
                )
            )
        itens.sort(key=lambda c: (-c.delta, c.id))
        resultado["scaled"] = itens[:LIMITE_POR_LISTA]
    return resultado
