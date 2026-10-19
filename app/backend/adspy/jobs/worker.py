"""Laço do worker.

Uso:
    python -m adspy.jobs.worker --queues collect
    python -m adspy.jobs.worker --queues media,compute,analyze,ops --scheduler
    python -m adspy.jobs.worker --queues enrich
"""

from __future__ import annotations

import argparse
import importlib
import logging
import signal
import time
import traceback

from adspy.config import setup_logging
from adspy.db import SessionLocal
from adspy.jobs import handlers, queue
from adspy.models import Job

log = logging.getLogger("adspy.worker")

POLL_VAZIO_S = 2
MANUTENCAO_A_CADA_S = 60

_parar = False


def _sinal_parar(signum, frame) -> None:  # pragma: no cover
    global _parar
    _parar = True
    log.info("Sinal de parada recebido; encerrando após a tarefa atual")


def process_one(queues: list[str]) -> bool:
    """Pega e executa uma tarefa. Devolve True se havia tarefa. Falha de handler não levanta."""
    with SessionLocal() as session:
        job = queue.pick(session, queues)
        if job is None:
            session.rollback()
            return False
        job_id, kind, payload = job.id, job.kind, dict(job.payload or {})
        session.commit()  # confirma o "running"; o handler roda sem segurar a trava da linha

    log.info("Iniciando tarefa %s #%s", kind, job_id)
    inicio = time.monotonic()
    erro: str | None = None
    try:
        handler = handlers.HANDLERS.get(kind)
        if handler is None:
            raise RuntimeError(f"Não há handler registrado para a tarefa '{kind}'")
        with SessionLocal() as work:
            try:
                handler(work, payload)
                work.commit()
            except Exception:
                work.rollback()
                raise
    except Exception as exc:  # a falha de uma tarefa nunca derruba o worker
        erro = f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=8)}"
        log.error("Tarefa %s #%s falhou: %s", kind, job_id, exc)

    with SessionLocal() as session:
        job = session.get(Job, job_id)
        if job is not None:
            if erro is None:
                queue.complete(session, job)
                duracao = time.monotonic() - inicio
                log.info("Tarefa %s #%s concluída em %.1fs", kind, job_id, duracao)
            else:
                queue.fail(session, job, erro)
        session.commit()
    return True


def maintenance(use_scheduler: bool) -> None:
    """Devolve tarefas travadas à fila e, no worker geral, roda o agendador."""
    try:
        with SessionLocal() as session:
            queue.requeue_stuck(session)
            session.commit()
    except Exception as exc:
        log.error("Falha ao devolver tarefas travadas: %s", exc)

    if not use_scheduler:
        return
    try:
        scheduler = importlib.import_module("adspy.jobs.scheduler")
    except ModuleNotFoundError as exc:
        if exc.name != "adspy.jobs.scheduler":
            log.error("Agendador não carregou: %s", exc)
        return
    tick = getattr(scheduler, "tick", None)
    if tick is None:
        return
    try:
        with SessionLocal() as session:
            tick(session)
            session.commit()
    except Exception as exc:
        log.error("Falha no agendador: %s", exc)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Worker de tarefas do AdSpy")
    parser.add_argument("--queues", required=True, help="filas separadas por vírgula")
    parser.add_argument("--scheduler", action="store_true", help="roda o agendador a cada 60 s")
    parser.add_argument("--once", action="store_true", help="processa uma tarefa e sai")
    args = parser.parse_args(argv)

    setup_logging()
    queues = [q.strip() for q in args.queues.split(",") if q.strip()]
    handlers.load_all()
    tipos = ", ".join(sorted(handlers.HANDLERS))
    log.info("Worker iniciado nas filas %s (tipos: %s)", queues, tipos)

    if args.once:
        if not process_one(queues):
            log.info("Nenhuma tarefa pronta")
        return

    signal.signal(signal.SIGTERM, _sinal_parar)
    signal.signal(signal.SIGINT, _sinal_parar)

    ultima_manutencao = 0.0
    while not _parar:
        agora = time.monotonic()
        if agora - ultima_manutencao >= MANUTENCAO_A_CADA_S:
            maintenance(args.scheduler)
            ultima_manutencao = time.monotonic()
        try:
            achou = process_one(queues)
        except Exception as exc:  # banco fora do ar etc.: espera e tenta de novo
            log.error("Erro no laço do worker: %s", exc)
            achou = False
        if not achou:
            time.sleep(POLL_VAZIO_S)
    log.info("Worker encerrado")


if __name__ == "__main__":
    main()
