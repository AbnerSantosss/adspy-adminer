"""Registro de handlers: tipo de tarefa -> função."""

from __future__ import annotations

import importlib
import logging
from collections.abc import Callable

from sqlalchemy.orm import Session

log = logging.getLogger(__name__)

Handler = Callable[[Session, dict], None]

HANDLERS: dict[str, Handler] = {}

# Módulos que registram handlers com @register("tipo"). Cada um pode ainda não existir.
HANDLER_MODULES = [
    "adspy.ingest.tasks",
    "adspy.media.tasks",
    "adspy.scoring.tasks",
    "adspy.scoring.opportunity_tasks",
    "adspy.enrich.tasks",
    "adspy.enrich.store_proof",
    "adspy.lexicon.tasks",
    "adspy.lexicon.backfill",
    "adspy.lexicon.keywords",
    "adspy.lexicon.mine_tasks",
    "adspy.modeling.tasks",
    "adspy.modeling.opportunity_ai",
    "adspy.modeling.sensitive_ai",
    "adspy.ops.tasks",
    "adspy.digital.tasks",
]


def register(kind: str) -> Callable[[Handler], Handler]:
    """Decorador: @register("fetch_thumb") def run(session, payload): ..."""

    def decorador(func: Handler) -> Handler:
        HANDLERS[kind] = func
        return func

    return decorador


@register("noop")
def noop(session: Session, payload: dict) -> None:
    """Tarefa de teste: não faz nada."""
    log.info("noop executado com payload %s", payload)


def load_all() -> None:
    """Importa os módulos de handlers que já existem (os ausentes são ignorados)."""
    for nome in HANDLER_MODULES:
        try:
            importlib.import_module(nome)
        except ModuleNotFoundError as exc:
            if exc.name == nome:
                log.debug("Módulo de tarefas %s ainda não existe; ignorado", nome)
            else:
                # o módulo existe, mas importa algo que falta: não derruba o worker, mas avisa
                log.warning("Módulo de tarefas %s não carregou: %s", nome, exc)
