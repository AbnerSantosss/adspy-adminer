"""Tarefa `modeling_brief` (fila `analyze`): roteiro modelado para o produto do usuário.

Payload: `{"creative_id": N, "my_product": {name, audience, promise, price, proof, notes,
appearance?, image_url?}, "mode": "gravar" | "ia"}`. Sem `mode` vale `gravar`.
Enfileirada com `max_attempts=2` por `POST /api/creatives/{id}/brief`.

IA desligada, teto de gasto atingido ou criativo sem anatomia não melhoram com nova tentativa:
a tarefa registra a mensagem em português em `jobs.last_error` e encerra como falha de vez.
Falha de rede ou da API de IA levanta o erro normal e a fila repete.
"""

from __future__ import annotations

import logging

from openai import AuthenticationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.jobs.handlers import register
from adspy.modeling import llm
from adspy.modeling.brief import MODE_RECORD, generate_brief
from adspy.models import Job

log = logging.getLogger(__name__)

BRIEF_QUEUE = "analyze"
BRIEF_KIND = "modeling_brief"
BRIEF_PRIORITY = 20
BRIEF_MAX_ATTEMPTS = 2


def _stop_retrying(session: Session, creative_id: int) -> None:
    """Faz a fila tratar a tentativa atual como a última (a falha vira definitiva)."""
    job = session.execute(
        select(Job)
        .where(
            Job.kind == BRIEF_KIND,
            Job.status == "running",
            Job.payload["creative_id"].as_string() == str(creative_id),
        )
        .order_by(Job.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if job is not None:
        job.max_attempts = (job.attempts or 0) + 1
    session.commit()  # o worker faz rollback ao ver a exceção: grava antes de levantar


@register(BRIEF_KIND)
def modeling_brief(session: Session, payload: dict) -> None:
    creative_id = int(payload["creative_id"])
    try:
        brief = generate_brief(
            session,
            creative_id,
            dict(payload.get("my_product") or {}),
            mode=payload.get("mode") or MODE_RECORD,
        )
    except (*llm.NO_RETRY_ERRORS, ValueError) as exc:
        log.warning("Roteiro do criativo %s não gerado: %s", creative_id, exc)
        _stop_retrying(session, creative_id)
        raise
    except AuthenticationError as exc:
        log.warning("Roteiro do criativo %s: chave de IA recusada: %s", creative_id, exc)
        _stop_retrying(session, creative_id)
        raise llm.LLMError(llm.INVALID_KEY_MESSAGE) from exc
    log.info(
        "Roteiro #%s do criativo %s gravado (modo %s, US$ %s)",
        brief.id, creative_id, brief.mode, brief.cost_usd,
    )
