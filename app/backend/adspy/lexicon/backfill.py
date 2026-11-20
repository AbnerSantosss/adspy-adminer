"""Reenvio diário dos duvidosos à IA (plano v5, N1b).

A classificação por regra (`adspy.lexicon.tasks`) só põe um duvidoso na fila da IA no momento em
que o classifica, e só com a IA ligada. Fica sem resposta o duvidoso de antes de ligar a IA, o do
dia em que o teto acabou e o que perdeu a vez. A tarefa `sensitive_ai_backfill` (fila `ops`,
uma vez por dia, enfileirada por `adspy.jobs.scheduler.run_daily_tasks`) recupera esses:

- só roda com `sensitive_classify.ai_enabled`;
- escolhe duvidosos da regra (`method = "regra"`, sem veredito do usuário) que não têm nenhuma
  resposta da IA (`ai_results`, tarefa `sensitive_classify`, boa ou com erro: erro pago não é
  repetido sozinho) e que não estão na fila; os de maior nota primeiro, depois os mais novos;
- enfileira no máximo o que sobra do teto do dia: `ai_daily_max` − chamadas feitas hoje −
  classificações da IA já na fila. A tarefa da IA confere o teto de novo na hora de chamar
  (`adspy.modeling.sensitive_ai.classify_creative`), então o teto nunca passa;
- usa o mesmo contrato da classificação: fila `analyze`, tipo `ai_classify_sensitive`, payload
  `{"creative_id"}`, dedupe `ai_classify_sensitive:<id>` e prioridade `AI_PRIORITY`.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

from sqlalchemy import exists, func, literal, select
from sqlalchemy.orm import Session

from adspy.jobs import queue
from adspy.jobs.handlers import register
from adspy.lexicon.tasks import AI_KIND, AI_PRIORITY, DUVIDOSO, QUEUE_ANALYZE, RULE
from adspy.models import AiResult, CreativeSensitive, Job

log = logging.getLogger(__name__)

BACKFILL_KIND = "sensitive_ai_backfill"
BACKFILL_QUEUE = "ops"
BACKFILL_PRIORITY = 80  # a mesma das outras tarefas diárias
_EM_FILA = ("pending", "running")


def enqueue_ai_backfill(session: Session, day: date) -> Any:
    """Enfileira o reenvio do dia (dedupe por dia), só com a IA dos sensíveis ligada. Devolve a
    tarefa, ou None (IA desligada ou já enfileirada hoje). Não faz commit."""
    from adspy.modeling.sensitive_ai import ai_enabled

    if not ai_enabled(session):
        return None
    return queue.enqueue(
        session, BACKFILL_QUEUE, BACKFILL_KIND, {},
        dedupe_key=f"{BACKFILL_KIND}:{day.isoformat()}", priority=BACKFILL_PRIORITY,
    )


def _ai_queued(session: Session) -> int:
    """Classificações da IA esperando ou rodando (elas gastam o teto de hoje)."""
    total = session.scalar(
        select(func.count())
        .select_from(Job)
        .where(Job.kind == AI_KIND, Job.status.in_(_EM_FILA))
    )
    return int(total or 0)


def pending_doubtful(session: Session, limit: int) -> list[int]:
    """Ids dos duvidosos da regra sem resposta da IA e fora da fila, os de maior nota primeiro."""
    from adspy.modeling.sensitive_ai import SUBJECT, TASK_CLASSIFY

    if limit <= 0:
        return []
    cs = CreativeSensitive
    respondido = exists().where(
        AiResult.subject_type == SUBJECT,
        AiResult.subject_id == cs.creative_id,
        AiResult.task == TASK_CLASSIFY,
    )
    na_fila = exists().where(
        Job.dedupe_key == func.concat(literal(f"{AI_KIND}:"), cs.creative_id),
        Job.status.in_(_EM_FILA),
    )
    return list(
        session.scalars(
            select(cs.creative_id)
            .where(
                cs.status == DUVIDOSO,
                cs.method == RULE,
                cs.user_verdict.is_(None),
                ~respondido,
                ~na_fila,
            )
            .order_by(cs.score.desc(), cs.creative_id.desc())
            .limit(limit)
        )
    )


def backfill_ai(session: Session, now: datetime | None = None) -> dict[str, int | str]:
    """Põe na fila da IA os duvidosos sem resposta, até o que sobra do teto do dia. Devolve
    `{"code", "teto", "feitos", "na_fila", "enfileirados"}`. Não faz commit."""
    from adspy.modeling.sensitive_ai import ai_enabled, classified_today, daily_max

    if not ai_enabled(session):
        return {"code": "desligado", "enfileirados": 0}
    teto = daily_max(session)
    feitos = classified_today(session, now)
    na_fila = _ai_queued(session)
    vagas = max(0, teto - feitos - na_fila)
    n = 0
    for creative_id in pending_doubtful(session, vagas):
        job = queue.enqueue(
            session, QUEUE_ANALYZE, AI_KIND, {"creative_id": creative_id},
            dedupe_key=f"{AI_KIND}:{creative_id}", priority=AI_PRIORITY,
        )
        n += 1 if job is not None else 0
    return {
        "code": "ok" if vagas else "teto_diario",
        "teto": teto, "feitos": feitos, "na_fila": na_fila, "enfileirados": n,
    }


@register(BACKFILL_KIND)
def sensitive_ai_backfill(session: Session, payload: dict) -> None:
    resultado = backfill_ai(session)
    log.info("%s -> %s", BACKFILL_KIND, resultado)
