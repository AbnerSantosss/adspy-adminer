"""Schemas das tarefas da fila (`/jobs`)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    queue: str
    kind: str
    payload: dict
    status: str
    attempts: int
    max_attempts: int
    last_error: str | None = None
    run_after: datetime
    created_at: datetime
    finished_at: datetime | None = None


class JobList(BaseModel):
    items: list[JobOut]
    total: int


class RetryFailedIn(BaseModel):
    queue: str | None = None


class RetryFailedOut(BaseModel):
    retried: int
