"""Tarefa `score_creatives` (plano-backend §10): grava nota, decomposição, confiança e selo.

Payload (fila `compute`), qualquer combinação:
- `{"creative_ids": [1, 2, ...]}`: só esses criativos;
- `{"page_id": <id interno>}`: todos os criativos da página;
- `{"all": true}`: todos os criativos (botão "recalcular", mudança de pesos ou limites).

Pesos e limites vêm de `settings` (`score_weights` e `badge_rules`); o que faltar usa o padrão.
Depois de pontuar, `pages.priority` das páginas tocadas passa a ser a maior nota entre os criativos
ativos e qualificados da página (o agendador usa isso para ordenar as páginas `auto`).
Páginas `watch` não são tocadas: a prioridade delas é a que o usuário definiu.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta

from sqlalchemy import and_, bindparam, exists, select, text
from sqlalchemy.orm import Session

from adspy.jobs.handlers import register
from adspy.jobs.scheduler import get_setting, local_day, utcnow
from adspy.media.phash import is_degenerate_phash
from adspy.media.tasks import enqueue_promote_media
from adspy.modeling.transcribe import enqueue_transcribe
from adspy.models import Creative, CreativeAnalysis, CreativeSnapshot, MediaAsset
from adspy.scoring.creative import (
    GROWTH_TOLERANCE_DAYS,
    GROWTH_WINDOW_DAYS,
    ScoreInput,
    growth_baseline,
    growth_pct,
    merge_config,
    score_creative,
)

log = logging.getLogger(__name__)

QUEUE_COMPUTE = "compute"
BATCH_SIZE = 500
PROMOTE_BATCH = 200  # criativos por tarefa promote_media
TRANSCRIBE_BATCH = 200  # máximo de tarefas transcribe enfileiradas por chamada
TRANSCRIBE_BADGES = ("validado", "ascensao", "campeao")


def load_config(session: Session) -> tuple[dict, dict]:
    """(pesos, regras de selo) atuais de `settings`, completos com os padrões."""
    return merge_config(
        get_setting(session, "score_weights"), get_setting(session, "badge_rules")
    )


def _days_active(c: Creative, today: date) -> int | None:
    if c.start_date is None:
        return None
    fim = today if c.is_active else (c.inactive_since or today)
    return max(0, (fim - c.start_date).days)


def _snapshots(
    session: Session, ids: Sequence[int], today: date
) -> dict[int, list[tuple[date, int]]]:
    """Snapshots de hoje-9 até ontem dos criativos informados.

    Cobre a janela de 7 dias da nota (hoje-9 a hoje-5) e a de 72 horas (hoje-4 a hoje-2).
    """
    if not ids:
        return {}
    alvo = today - timedelta(days=GROWTH_WINDOW_DAYS)
    rows = session.execute(
        select(CreativeSnapshot.creative_id, CreativeSnapshot.day, CreativeSnapshot.active_ads)
        .where(
            CreativeSnapshot.creative_id.in_(list(ids)),
            CreativeSnapshot.day >= alvo - timedelta(days=GROWTH_TOLERANCE_DAYS),
            CreativeSnapshot.day < today,
        )
    ).all()
    por_criativo: dict[int, list[tuple[date, int]]] = defaultdict(list)
    for cid, dia, n in rows:
        por_criativo[cid].append((dia, n))
    return por_criativo


GROWTH_72H_DAYS = 3
GROWTH_72H_TOLERANCE_DAYS = 1  # snapshot de hoje-4 a hoje-2


def real_growth(
    active_now: int, snapshots: Sequence[tuple[date, int]], today: date
) -> tuple[float | None, int | None]:
    """Crescimento real do criativo pelas fotos do dia: (% em 7 dias, variação em 72 horas).

    Cada valor é None quando não existe foto na janela ("sem dado"); nunca vira zero.
    """
    pct = delta = None
    base = growth_baseline(snapshots, today)
    if base is not None:
        pct = round(growth_pct(active_now, base[1]), 1)
    alvo = today - timedelta(days=GROWTH_72H_DAYS)
    perto = [
        (dia, n) for dia, n in snapshots
        if abs((dia - alvo).days) <= GROWTH_72H_TOLERANCE_DAYS
    ]
    if perto:
        _, antes = min(perto, key=lambda f: (abs((f[0] - alvo).days), f[0]))
        delta = active_now - antes
    return pct, delta


def score_ids(
    session: Session,
    ids: Iterable[int],
    *,
    now: datetime | None = None,
    config: tuple[dict, dict] | None = None,
) -> int:
    """Recalcula e grava os criativos informados (um lote). Não faz commit. Devolve quantos."""
    lista = sorted(set(int(i) for i in ids))
    if not lista:
        return 0
    agora = now or utcnow()
    hoje = local_day(agora)
    pesos, regras = config or load_config(session)
    criativos = session.execute(select(Creative).where(Creative.id.in_(lista))).scalars().all()
    fotos = _snapshots(session, [c.id for c in criativos if c.is_active], hoje)
    for c in criativos:
        res = score_creative(
            ScoreInput(
                today=hoje,
                is_active=c.is_active,
                days_active=_days_active(c, hoje),
                active_ads=c.active_ads,
                peak_active_ads=c.peak_active_ads,
                replicas=c.replicas,
                replication_available=(
                    c.media_phash is not None and not is_degenerate_phash(c.media_phash)
                ),
                impressions_index=c.impressions_index,
                snapshots=fotos.get(c.id, ()),
                badge=c.badge,
                peak_badge=c.peak_badge,
                inactive_since=c.inactive_since,
                prev_score=c.score,
                prev_confidence=c.confidence,
                prev_breakdown=c.score_breakdown,
            ),
            pesos,
            regras,
            agora,
        )
        c.score = res.score
        c.score_breakdown = res.breakdown
        c.confidence = res.confidence
        c.badge = res.badge
        c.peak_badge = res.peak_badge
        if c.is_active:
            c.growth_7d_pct, c.growth_72h_delta = real_growth(
                c.active_ads, fotos.get(c.id, ()), hoje
            )
        else:  # criativo parado não está "em alta"
            c.growth_7d_pct = c.growth_72h_delta = None
    session.flush()
    return len(criativos)


def update_page_priorities(session: Session, page_ids: Iterable[int] | None = None) -> int:
    """`pages.priority` = maior nota entre criativos ativos e qualificados (0 se não houver).

    Só páginas fora de `watch`. `page_ids=None` vale para todas.
    """
    sql = (
        "UPDATE pages p SET priority = COALESCE((SELECT max(c.score) FROM creatives c "
        "WHERE c.page_id = p.id AND c.is_active AND c.qualified), 0) "
        "WHERE p.tracking <> 'watch'"
    )
    if page_ids is None:
        return session.execute(text(sql)).rowcount
    ids = sorted(set(int(i) for i in page_ids))
    if not ids:
        return 0
    stmt = text(sql + " AND p.id IN :ids").bindparams(bindparam("ids", expanding=True))
    return session.execute(stmt, {"ids": ids}).rowcount


def score_page(session: Session, page_id: int, *, now: datetime | None = None) -> int:
    """Recalcula todos os criativos de uma página. Não faz commit."""
    ids = session.execute(select(Creative.id).where(Creative.page_id == page_id)).scalars().all()
    return score_ids(session, ids, now=now)


def score_all(
    session: Session, *, now: datetime | None = None, batch_size: int = BATCH_SIZE,
    commit: bool = True,
) -> int:
    """Recalcula todos os criativos, em lotes (um commit por lote). Devolve quantos."""
    agora = now or utcnow()
    config = load_config(session)
    total = 0
    ultimo = 0
    while True:
        ids = (
            session.execute(
                select(Creative.id).where(Creative.id > ultimo).order_by(Creative.id)
                .limit(batch_size)
            )
            .scalars()
            .all()
        )
        if not ids:
            break
        total += score_ids(session, ids, now=agora, config=config)
        ultimo = ids[-1]
        if commit:
            session.commit()
    update_page_priorities(session)
    if commit:
        session.commit()
    log.info("Nota recalculada para %s criativo(s)", total)
    return total


def enqueue_promotions(session: Session, ids: Iterable[int]) -> int:
    """Depois de pontuar: enfileira `promote_media` para os qualificados que ainda não têm
    mídia completa (`media_status` none/thumb). Em lotes de 200. Devolve quantas tarefas novas.
    """
    lista = sorted({int(i) for i in ids})
    candidatos: list[int] = []
    for i in range(0, len(lista), BATCH_SIZE):
        candidatos += list(
            session.execute(
                select(Creative.id).where(
                    Creative.id.in_(lista[i : i + BATCH_SIZE]),
                    Creative.qualified.is_(True),
                    Creative.media_status.in_(("none", "thumb")),
                )
            )
            .scalars()
            .all()
        )
    candidatos.sort()
    novas = 0
    for i in range(0, len(candidatos), PROMOTE_BATCH):
        novas += int(enqueue_promote_media(session, candidatos[i : i + PROMOTE_BATCH]))
    return novas


def enqueue_transcriptions(session: Session, ids: Iterable[int] | None = None) -> int:
    """Enfileira `transcribe` (fila `analyze`) para criativos com selo validado ou superior, vídeo
    arquivado e sem transcrição. `ids=None` olha todos. Só transcrição local: nenhuma IA paga é
    enfileirada aqui. Devolve quantas tarefas novas.
    """
    cond = [
        Creative.qualified.is_(True),
        Creative.badge.in_(TRANSCRIBE_BADGES),
        exists().where(
            and_(
                MediaAsset.creative_id == Creative.id,
                MediaAsset.kind == "video",
                MediaAsset.status == "ok",
            )
        ),
        ~exists().where(
            and_(
                CreativeAnalysis.creative_id == Creative.id,
                CreativeAnalysis.transcribed_at.is_not(None),
            )
        ),
    ]
    if ids is not None:
        lista = sorted({int(i) for i in ids})
        if not lista:
            return 0
        cond.append(Creative.id.in_(lista))
    candidatos = (
        session.execute(
            select(Creative.id).where(*cond).order_by(Creative.score.desc(), Creative.id)
            .limit(TRANSCRIBE_BATCH)
        )
        .scalars()
        .all()
    )
    novas = 0
    for cid in candidatos:
        novas += 1 if enqueue_transcribe(session, cid) is not None else 0
    return novas


@register("score_creatives")
def score_creatives(session: Session, payload: dict) -> None:
    if payload.get("all"):
        score_all(session)
        todos = session.execute(select(Creative.id).order_by(Creative.id)).scalars().all()
        enqueue_promotions(session, todos)
        enqueue_transcriptions(session)
        session.commit()
        return
    ids: set[int] = {int(i) for i in payload.get("creative_ids") or []}
    page_id = payload.get("page_id")
    if page_id is not None:
        ids.update(
            session.execute(select(Creative.id).where(Creative.page_id == int(page_id)))
            .scalars()
            .all()
        )
    if not ids:
        log.info("score_creatives: nada para recalcular (payload %s)", payload)
        return
    config = load_config(session)
    agora = utcnow()
    lista = sorted(ids)
    n = 0
    for i in range(0, len(lista), BATCH_SIZE):
        n += score_ids(session, lista[i : i + BATCH_SIZE], now=agora, config=config)
    paginas = session.execute(
        select(Creative.page_id).where(Creative.id.in_(lista)).distinct()
    ).scalars().all()
    update_page_priorities(session, paginas)
    enqueue_promotions(session, lista)
    enqueue_transcriptions(session, lista)
    session.commit()
    log.info("Nota recalculada para %s criativo(s)", n)
