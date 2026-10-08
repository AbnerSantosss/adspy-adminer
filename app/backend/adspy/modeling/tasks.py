"""Tarefas da fila `analyze` (plano-backend §12.4): `transcribe` e `analyze_creative`.

- `transcribe` `{"creative_id": N}`: transcrição local (sem IA paga, sem chave).
- `analyze_creative` `{"creative_id": N, "force"?: bool}`: anatomia com IA (precisa de chave e de
  teto mensal livre). IA desligada ou teto atingido falham sem repetir (mensagem em português
  em `jobs.last_error`): repetir não adiantaria.

Importar este módulo registra os handlers (`adspy.jobs.handlers.HANDLER_MODULES` já o lista).
"""

from __future__ import annotations

import logging

from openai import AuthenticationError
from sqlalchemy import update
from sqlalchemy.orm import Session

from adspy.jobs.handlers import register
from adspy.modeling import llm
from adspy.modeling.analyze import analyze_creative as run_analyze
from adspy.modeling.transcribe import transcribe_creative
from adspy.models import Job

log = logging.getLogger(__name__)

QUEUE_ANALYZE = "analyze"
ANALYZE_MAX_ATTEMPTS = 2


@register("transcribe")
def transcribe(session: Session, payload: dict) -> None:
    resultado = transcribe_creative(session, int(payload["creative_id"]))
    log.info("transcribe: criativo %s -> %s", payload["creative_id"], resultado)


def _no_retry(session: Session, kind: str, dedupe_key: str) -> None:
    """Marca a tarefa em execução como na última tentativa, para a falha ser definitiva.

    O worker soma 1 às tentativas ao registrar a falha; com `attempts = max - 1` gravado antes,
    o resultado é `failed` em vez de voltar para a fila.
    """
    session.execute(
        update(Job)
        .where(Job.kind == kind, Job.dedupe_key == dedupe_key, Job.status == "running")
        .values(attempts=Job.max_attempts - 1)
    )
    session.commit()


@register("analyze_creative")
def analyze_creative(session: Session, payload: dict) -> None:
    creative_id = int(payload["creative_id"])
    try:
        resultado = run_analyze(session, creative_id, force=bool(payload.get("force")))
    except (llm.LLMDisabledError, llm.LLMBudgetError) as exc:
        log.warning("analyze_creative: criativo %s não analisado: %s", creative_id, exc)
        _no_retry(session, "analyze_creative", f"analyze:{creative_id}")
        raise
    except AuthenticationError as exc:
        log.warning("analyze_creative: criativo %s, chave recusada: %s", creative_id, exc)
        _no_retry(session, "analyze_creative", f"analyze:{creative_id}")
        raise llm.LLMError(llm.INVALID_KEY_MESSAGE) from exc
    log.info("analyze_creative: criativo %s -> %s", creative_id, resultado)


# `modeling_brief` (roteiro modelado) é registrado em `adspy.modeling.brief_tasks`; importar aqui
# garante que o worker o conheça. Enquanto o módulo não existir, é ignorado.
try:
    import adspy.modeling.brief_tasks  # noqa: F401
except ModuleNotFoundError as exc:  # pragma: no cover
    if exc.name != "adspy.modeling.brief_tasks":
        raise
