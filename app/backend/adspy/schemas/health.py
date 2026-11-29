"""Schema do /health."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class AIStatus(BaseModel):
    enabled: bool
    provider: str = "deepseek"  # "deepseek" ou "muapi"
    key_source: str | None = None  # "app" (Configurações), "env" (.env) ou None
    model: str
    spent_month_usd: float
    cap_usd: float
    cap_reached: bool


class PathsOut(BaseModel):
    media_dir: str
    export_dir: str
    models_dir: str


class BudgetOut(BaseModel):
    used: int
    limit: int
    window: str


class DiskOut(BaseModel):
    media_gb: float
    export_gb: float
    backups_gb: float
    limit_gb: float | None = None


class BackupInfoOut(BaseModel):
    last_at: datetime | None = None
    count: int = 0
    dir: str


class DigestInfoOut(BaseModel):
    to_masked: str | None = None
    time: str
    last_sent_at: datetime | None = None


class AlertOut(BaseModel):
    level: Literal["erro", "aviso"]
    code: str
    message: str


class HealthOut(BaseModel):
    status: Literal["ok", "degraded", "down"]
    db: bool
    last_collect_at: datetime | None = None
    last_collect_status: str | None = None
    collect_paused_until: datetime | None = None
    failing_streak: int = 0
    pending_jobs: dict[str, int] = {}
    running_jobs: dict[str, int] = {}  # tarefas em execução agora, por fila
    failed_jobs: dict[str, int] = {}
    disk_usage_gb: float | None = None
    ai: AIStatus | None = None
    paths: PathsOut | None = None
    error_rate_7d: float = 0.0
    runs_7d: int = 0
    budget: BudgetOut | None = None
    disk: DiskOut | None = None
    backup: BackupInfoOut | None = None
    smtp_enabled: bool = False
    digest: DigestInfoOut | None = None
    alerts: list[AlertOut] = []
    detail: str | None = None
    failed_landings: int = 0  # páginas de venda com erro de leitura
    version: str | None = None  # versão do programa (do `pyproject.toml`)
