"""Tarefas da fila: lista (com as que falharam) e "tentar de novo"."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.db import get_db
from adspy.models import Job
from adspy.schemas.jobs import JobList, JobOut, RetryFailedIn, RetryFailedOut

router = APIRouter(tags=["tarefas"])


def _has_twin(db: Session, job: Job) -> bool:
    """Já existe outra tarefa pendente ou rodando com a mesma chave de repetição?"""
    if not job.dedupe_key:
        return False
    return (
        db.execute(
            select(Job.id)
            .where(
                Job.dedupe_key == job.dedupe_key,
                Job.status.in_(("pending", "running")),
                Job.id != job.id,
            )
            .limit(1)
        ).first()
        is not None
    )


def _requeue(job: Job) -> None:
    """Volta a tarefa para a fila do zero. O último erro fica guardado para consulta."""
    job.status = "pending"
    job.attempts = 0
    job.run_after = datetime.now(UTC)
    job.locked_at = None
    job.finished_at = None


@router.get("/jobs", response_model=JobList)
def list_jobs(
    status: Literal["failed", "pending", "running", "done"] | None = None,
    queue: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    filtros = []
    if status:
        filtros.append(Job.status == status)
    if queue:
        filtros.append(Job.queue == queue)
    total = db.execute(select(func.count()).select_from(Job).where(*filtros)).scalar_one()
    itens = db.execute(
        select(Job).where(*filtros).order_by(Job.id.desc()).limit(limit)
    ).scalars().all()
    return JobList(items=[JobOut.model_validate(j) for j in itens], total=total)


# a rota fixa vem antes da `{job_id}` só por clareza: os caminhos já não se confundem
@router.post("/jobs/retry-failed", response_model=RetryFailedOut)
def retry_failed(body: RetryFailedIn | None = Body(default=None), db: Session = Depends(get_db)):
    stmt = select(Job).where(Job.status == "failed").order_by(Job.id)
    if body and body.queue:
        stmt = stmt.where(Job.queue == body.queue)
    n = 0
    for job in db.execute(stmt).scalars().all():
        if _has_twin(db, job):
            continue  # já há uma igual na fila: repetir duplicaria o trabalho
        _requeue(job)
        db.flush()
        n += 1
    db.commit()
    return RetryFailedOut(retried=n)


@router.post("/jobs/{job_id}/retry", response_model=JobOut)
def retry_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada.")
    if job.status != "failed":
        raise HTTPException(status_code=409, detail="Só tarefas com falha podem ser repetidas.")
    if _has_twin(db, job):
        raise HTTPException(status_code=409, detail="Já existe uma tarefa igual na fila.")
    _requeue(job)
    db.commit()
    db.refresh(job)
    return JobOut.model_validate(job)
