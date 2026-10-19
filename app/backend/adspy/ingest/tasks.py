"""Tarefas de coleta: `collect_keyword` e `collect_page` (plano-backend §6.3, §7 e §12).

Payloads:
- `collect_keyword`: `{"keyword_id": <id interno de keywords>}`
- `collect_page`: `{"page_id": <id interno de pages>}`
Ambos aceitam `"manual": true` (botão da tela): ignora janela e orçamento do dia, mas nunca a
pausa por bloqueio.

Ao fim de cada coleta com anúncios gravados, enfileira `score_creatives` (fila `compute`) para os
criativos tocados. Coleta COMPLETA de página também aplica a prova de pausa (`apply_pause_proof`):
o que sumiu vira pausado, com a trava dos 50% (nesse caso a execução fica `partial`, com aviso em
`error`). Coleta por palavra-chave nunca pausa nada.

Antes de coletar, a tarefa confere pausa, janela e orçamento (§6.3). Se não puder, não coleta e
devolve o alvo ao agendador (`next_run_at` = fim da pausa ou agora). Falha do coletor não levanta
exceção: vira uma linha em `collect_runs` com status `error` e o alvo tenta de novo em 1 h.
"""

from __future__ import annotations

import hashlib
import logging
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from adspy.collector.base import Collector, CollectResult, get_collector
from adspy.config import settings
from adspy.ingest.upsert import (
    IngestStats,
    apply_pause_proof,
    creative_ids_for_keys,
    ingest_run,
    seen_creative_keys,
)
from adspy.jobs import queue
from adspy.jobs.handlers import register
from adspy.jobs.scheduler import (
    BUDGET_USED_KEY,
    ads_seen_today,
    blocked_runs_today,
    collect_gate,
    get_paused_until,
    get_tz,
    local_day,
    set_paused_until,
    set_setting,
    utcnow,
)
from adspy.models import CollectRun, Keyword, Page
from adspy.scoring.opportunity_tasks import enqueue_classify

log = logging.getLogger(__name__)

PAGE_MAX_ADS = 3000
PAUSA_BLOQUEIO_H = 6  # primeiro bloqueio do dia
PAUSA_BLOQUEIO_REPETIDO_H = 24  # segundo bloqueio no mesmo dia
RETENTAR_APOS_ERRO = timedelta(hours=1)
PAUSA_ENTRE_COLETAS_S = (20.0, 60.0)  # §6.3; só vale para o coletor real
SCORE_QUEUE = "compute"
SCORE_KIND = "score_creatives"
# Nota antes de miniatura (20) e de enriquecimento (50): e barata e e o que a interface precisa
# para mostrar o anuncio (Hoje, Produtos quentes e a ordem de Criativos). Em 18/10/2026 ela
# ficou horas atras de milhares de capas e paginas de venda e nada novo aparecia.
SCORE_PRIORITY = 15


def _now() -> datetime:
    return utcnow()


def _pausa_entre_coletas() -> None:
    """Pausa aleatória de 20 a 60 s depois de cada execução real (a fixture não espera)."""
    if settings.collector == "fixture":
        return
    time.sleep(random.uniform(*PAUSA_ENTRE_COLETAS_S))


@dataclass
class _Outcome:
    run: CollectRun
    result: CollectResult
    stats: IngestStats | None
    paused_until: datetime | None = None


# --------------------------------------------------------------------------- núcleo comum


def _adiar(session: Session, agora: datetime, motivo: str) -> datetime:
    """Quando o alvo deve voltar ao agendador: fim da pausa, ou agora (janela/orçamento)."""
    ate = get_paused_until(session)
    retomar = ate if ate is not None and ate > agora else agora
    log.info("Coleta adiada: %s", motivo)
    return retomar


def _run_collection(
    session: Session,
    *,
    kind: str,
    keyword_id: int | None,
    page_id: int | None,
    country: str,
    agora: datetime,
    call: Callable[[Collector], CollectResult],
) -> _Outcome:
    """Cria o `collect_runs`, coleta, grava e fecha a execução (status, contadores, bloqueio)."""
    run = CollectRun(
        kind=kind, keyword_id=keyword_id, page_id=page_id, country=country,
        started_at=agora, status="running",
    )
    session.add(run)
    session.commit()  # a execução aparece como "rodando" enquanto coleta

    try:
        resultado = call(get_collector())
    except Exception as exc:  # coletor ausente, navegador caiu etc.
        log.exception("Falha no coletor (%s)", kind)
        resultado = CollectResult(error=f"Não foi possível coletar: {exc}")

    stats: IngestStats | None = None
    if resultado.ads:
        try:
            stats = ingest_run(session, run, resultado, now=agora)
        except Exception as exc:
            session.rollback()
            log.exception("Falha ao gravar os anúncios da execução %s", run.id)
            resultado.error = f"Os anúncios foram lidos, mas não puderam ser gravados: {exc}"
            resultado.complete = False

    # status
    if resultado.blocked:
        run.status = "blocked"
    elif resultado.error and not resultado.ads:
        run.status = "error"
    elif resultado.error or (kind == "page" and not resultado.complete):
        run.status = "partial"
    else:
        run.status = "ok"
    run.complete = bool(resultado.complete and not resultado.blocked and not resultado.error)
    run.error = resultado.error
    run.finished_at = _now()
    session.flush()

    chaves: set[str] = seen_creative_keys(resultado.ads) if stats is not None else set()
    if kind == "page" and run.complete and page_id is not None:
        pagina = session.get(Page, page_id)
        if pagina is not None:
            # só aqui (coleta completa de página) algum criativo pode ser pausado
            apply_pause_proof(session, pagina, chaves, run, agora)
    if stats is not None:
        _enqueue_score(session, run, page_id, chaves)

    paused_until: datetime | None = None
    if resultado.blocked:
        horas = (
            PAUSA_BLOQUEIO_REPETIDO_H
            if blocked_runs_today(session, agora) >= 2
            else PAUSA_BLOQUEIO_H
        )
        novo = agora + timedelta(hours=horas)
        atual = get_paused_until(session)
        paused_until = max(novo, atual) if atual is not None else novo
        set_paused_until(session, paused_until)
        quando = paused_until.astimezone(get_tz()).strftime("%d/%m %H:%M")
        aviso = f"Possível bloqueio da Meta. Coletas pausadas até {quando}."
        run.error = f"{resultado.error} {aviso}" if resultado.error else aviso
        log.warning("Bloqueio detectado na execução %s; coletas pausadas até %s", run.id, quando)

    set_setting(
        session, BUDGET_USED_KEY,
        {"day": local_day(agora).isoformat(), "ads": ads_seen_today(session, agora)},
    )
    session.flush()
    return _Outcome(run=run, result=resultado, stats=stats, paused_until=paused_until)


def _enqueue_score(
    session: Session, run: CollectRun, page_id: int | None, chaves: set[str]
) -> None:
    """Pede o recálculo de nota dos criativos tocados (página: todos os criativos dela) e a
    classificação de categoria e ruído deles (`classify_categories`, plano v4)."""
    if run.kind == "page" and page_id is not None:
        payload = {"page_id": page_id, "run_id": run.id}
        dedupe = f"score:page:{page_id}"
        ids = None
    else:
        ids = creative_ids_for_keys(session, chaves)
        if not ids:
            return
        payload = {"creative_ids": ids, "run_id": run.id}
        digest = hashlib.sha1(",".join(map(str, sorted(ids))).encode()).hexdigest()[:16]
        dedupe = f"score:ids:{digest}"  # mesmo conjunto ainda na fila: não duplica
    queue.enqueue(
        session, SCORE_QUEUE, SCORE_KIND, payload, dedupe_key=dedupe, priority=SCORE_PRIORITY
    )
    enqueue_classify(session, creative_ids=ids, page_id=page_id if ids is None else None)


def _next_after(out: _Outcome, agora: datetime, intervalo: timedelta) -> datetime:
    """Próxima coleta do alvo: fim da pausa (bloqueio), 1 h (erro) ou intervalo normal."""
    if out.paused_until is not None:
        return out.paused_until
    if out.run.status == "error":
        return agora + min(RETENTAR_APOS_ERRO, intervalo)
    return agora + intervalo


# --------------------------------------------------------------------------- tarefas


@register("collect_keyword")
def collect_keyword(session: Session, payload: dict) -> None:
    kw = session.get(Keyword, int(payload["keyword_id"]))
    if kw is None:
        log.warning("collect_keyword: palavra-chave %s não existe mais", payload.get("keyword_id"))
        return
    manual = bool(payload.get("manual"))
    if not kw.active and not manual:
        log.info("collect_keyword: '%s' (%s) está desativada; ignorada", kw.term, kw.country)
        return

    agora = _now()
    motivo = collect_gate(session, agora, manual=manual)
    if motivo is not None:
        kw.next_run_at = _adiar(session, agora, motivo)
        session.commit()
        return

    out = _run_collection(
        session, kind="keyword", keyword_id=kw.id, page_id=None, country=kw.country,
        agora=agora, call=lambda c: c.collect_keyword(kw.term, kw.country, kw.max_ads),
    )
    if out.stats is not None:
        kw.last_run_at = agora
        kw.ads_seen_total = (kw.ads_seen_total or 0) + out.stats.ads_seen
        kw.ads_qualified_total = (kw.ads_qualified_total or 0) + out.stats.ads_qualified
    elif out.run.status == "ok":  # coleta válida, sem anúncios
        kw.last_run_at = agora
    kw.next_run_at = _next_after(out, agora, timedelta(hours=kw.interval_h))
    session.commit()
    log.info(
        "Coleta da palavra-chave '%s' (%s): %s, %s anúncio(s), %s novo(s), %s qualificado(s)",
        kw.term, kw.country, out.run.status, out.run.ads_seen, out.run.ads_new,
        out.run.ads_qualified,
    )
    if out.paused_until is None:
        _pausa_entre_coletas()


@register("collect_page")
def collect_page(session: Session, payload: dict) -> None:
    pg = session.get(Page, int(payload["page_id"]))
    if pg is None:
        log.warning("collect_page: página %s não existe mais", payload.get("page_id"))
        return
    manual = bool(payload.get("manual"))

    agora = _now()
    motivo = collect_gate(session, agora, manual=manual)
    if motivo is not None:
        pg.next_collect_at = _adiar(session, agora, motivo)
        session.commit()
        return

    # concorrente (`watch`): todos os países de uma vez (H5 confirmada); demais: país da página
    country = "ALL" if pg.tracking == "watch" else (pg.home_country or "BR")
    out = _run_collection(
        session, kind="page", keyword_id=None, page_id=pg.id, country=country, agora=agora,
        call=lambda c: c.collect_page(pg.page_id, country, PAGE_MAX_ADS),
    )
    if out.run.status == "ok" and out.run.complete:
        pg.last_complete_collect_at = agora
    pg.next_collect_at = _next_after(out, agora, timedelta(hours=pg.collect_interval_h))
    pg.updated_at = agora
    session.commit()
    log.info(
        "Coleta da página '%s': %s, %s anúncio(s), %s novo(s), completa=%s",
        pg.name, out.run.status, out.run.ads_seen, out.run.ads_new, out.run.complete,
    )
    if out.paused_until is None:
        _pausa_entre_coletas()
