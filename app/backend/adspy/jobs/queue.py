"""Fila de tarefas no PostgreSQL (plano-backend §12.1)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from adspy.models import Job

log = logging.getLogger(__name__)


def enqueue(
    session: Session,
    queue: str,
    kind: str,
    payload: dict | None = None,
    *,
    dedupe_key: str | None = None,
    priority: int = 100,
    run_after: datetime | None = None,
    max_attempts: int = 3,
) -> Job | None:
    """Enfileira uma tarefa. Devolve None se o dedupe_key barrou (já existe pendente/rodando).

    Não faz commit: quem chama decide quando confirmar a transação.
    """
    valores = {
        "queue": queue,
        "kind": kind,
        "payload": payload or {},
        "dedupe_key": dedupe_key,
        "priority": priority,
        "max_attempts": max_attempts,
    }
    if run_after is not None:
        valores["run_after"] = run_after
    stmt = (
        pg_insert(Job)
        .values(**valores)
        .on_conflict_do_nothing(
            index_elements=[Job.dedupe_key],
            index_where=text("status IN ('pending','running')"),
        )
        .returning(Job.id)
    )
    novo_id = session.execute(stmt).scalar_one_or_none()
    if novo_id is None:
        log.debug("Tarefa %s ignorada: já existe uma igual na fila (%s)", kind, dedupe_key)
        return None
    return session.get(Job, novo_id)


def pick(session: Session, queues: list[str]) -> Job | None:
    """Pega a próxima tarefa pronta (SKIP LOCKED) e marca como running."""
    stmt = (
        select(Job)
        .where(Job.queue.in_(queues), Job.status == "pending", Job.run_after <= func.now())
        .order_by(Job.priority, Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = session.execute(stmt).scalar_one_or_none()
    if job is None:
        return None
    job.status = "running"
    job.locked_at = func.now()
    session.flush()
    session.refresh(job)
    return job


def complete(session: Session, job: Job) -> None:
    """Marca a tarefa como concluída."""
    job.status = "done"
    job.finished_at = func.now()
    job.locked_at = None
    session.flush()


def fail(session: Session, job: Job, error: str) -> None:
    """Registra a falha: volta para a fila com espera crescente ou encerra como failed."""
    job.attempts = (job.attempts or 0) + 1
    job.last_error = error[:4000]
    job.locked_at = None
    if job.attempts < job.max_attempts:
        job.status = "pending"
        espera = timedelta(minutes=2**job.attempts)
        job.run_after = func.now() + espera
        log.warning(
            "Tarefa %s #%s falhou (tentativa %s de %s); nova tentativa em %s min",
            job.kind, job.id, job.attempts, job.max_attempts, 2**job.attempts,
        )
    else:
        job.status = "failed"
        job.finished_at = func.now()
        log.error("Tarefa %s #%s falhou de vez: %s", job.kind, job.id, error[:200])
    session.flush()
    session.refresh(job)


def requeue_stuck(session: Session, minutes: int = 30) -> int:
    """Devolve à fila as tarefas running há mais de `minutes` (worker caiu)."""
    stmt = (
        update(Job)
        .where(Job.status == "running", Job.locked_at < func.now() - timedelta(minutes=minutes))
        .values(status="pending", locked_at=None)
    )
    n = session.execute(stmt).rowcount
    if n:
        log.warning("%s tarefa(s) travada(s) devolvida(s) à fila", n)
    return n


def purge_done(session: Session, days: int = 7) -> int:
    """Apaga tarefas concluídas há mais de `days` dias."""
    stmt = delete(Job).where(
        Job.status == "done", Job.finished_at < func.now() - timedelta(days=days)
    )
    return session.execute(stmt).rowcount
