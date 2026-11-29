"""Saúde do sistema: banco, coleta, pausa, falhas, fila, orçamento, disco, backup e avisos."""

from __future__ import annotations

import logging
import tomllib
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.db import get_db
from adspy.modeling import llm
from adspy.models import CollectRun, Job, LandingPage, Setting
from adspy.ops import alerts as ops_alerts
from adspy.ops.alerts import FAILED_JOBS_WINDOW, FAILED_RUN_STATUSES, STREAK_SCAN  # noqa: F401
from adspy.schemas.health import AIStatus, HealthOut, PathsOut

log = logging.getLogger(__name__)

router = APIRouter(tags=["sistema"])

PAUSE_KEY = "collect_paused_until"


def _app_version() -> str | None:
    """Versão do programa, lida do `pyproject.toml` (o pacote roda da pasta, sem instalação)."""
    try:
        caminho = Path(__file__).resolve().parents[3] / "pyproject.toml"
        return str(tomllib.loads(caminho.read_text(encoding="utf-8"))["project"]["version"])
    except Exception as exc:
        log.warning("Não foi possível ler a versão do programa: %s", exc)
        return None


APP_VERSION = _app_version()


def _parse_dt(value: object) -> datetime | None:
    """Lê a data guardada em `settings` (texto ISO ou nulo). Valor ilegível vira None."""
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def failing_streak(db: Session) -> int:
    """Execuções seguidas (da mais recente para trás) que terminaram em erro ou bloqueio."""
    return ops_alerts.count_failing_streak(db)


def _jobs_by_queue(db: Session, *where) -> dict[str, int]:
    rows = db.execute(
        select(Job.queue, func.count()).where(*where).group_by(Job.queue).order_by(Job.queue)
    ).all()
    return {fila: n for fila, n in rows}


def _disk_usage_gb(db: Session) -> float | None:
    """Espaço ocupado pelos vídeos baixados, em GB. Sem o dado, None (não derruba o health)."""
    try:
        from adspy.media.tasks import disk_usage_bytes

        return round(disk_usage_bytes(db) / 1024**3, 3)
    except Exception as exc:
        log.warning("Não foi possível medir o uso de disco: %s", exc)
        db.rollback()
        return None


def _ai_status(db: Session) -> AIStatus | None:
    """Estado da IA (chave, gasto do mês, teto). Sem o dado, None: não derruba o health."""
    try:
        return AIStatus(**llm.status(db))
    except Exception as exc:
        log.warning("Não foi possível ler o estado da IA: %s", exc)
        db.rollback()
        return None


def _ops_fields(
    db: Session, agora: datetime, streak: int, pausa: datetime | None, falhas: int,
    ai: AIStatus | None,
) -> dict:
    """Campos de operação do health. Qualquer falha de leitura vira campo vazio, nunca erro."""
    try:
        taxa, execucoes = ops_alerts.error_rate_7d(db, agora)
        orcamento = ops_alerts.budget_info(db, agora)
        disco = ops_alerts.disk_info(db)
        backup = ops_alerts.backup_info()
        avisos = ops_alerts.build_alerts(
            now=agora, streak=streak, paused_until=pausa, budget=orcamento,
            failed_jobs_24h=falhas, disk=disco, ai=ai.model_dump() if ai else None,
            backup=backup,
        )
        return {
            "error_rate_7d": taxa,
            "runs_7d": execucoes,
            "budget": orcamento,
            "disk": disco,
            "backup": backup,
            "smtp_enabled": settings.smtp_enabled,
            "digest": ops_alerts.digest_info(db),
            "alerts": avisos,
        }
    except Exception as exc:
        log.warning("Não foi possível montar os dados de operação do health: %s", exc)
        db.rollback()
        return {"smtp_enabled": settings.smtp_enabled, "alerts": []}


@router.get("/health", response_model=HealthOut)
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        log.error("Banco indisponível no health check: %s", exc)
        # 200 de propósito: a interface lê o corpo e mostra "banco fora do ar"
        return HealthOut(status="down", db=False, detail="Banco de dados indisponível.")

    ultima = db.execute(
        select(CollectRun.finished_at, CollectRun.status)
        .where(CollectRun.finished_at.is_not(None))
        .order_by(CollectRun.finished_at.desc(), CollectRun.id.desc())
        .limit(1)
    ).first()
    pausa = _parse_dt(db.execute(select(Setting.value).where(Setting.key == PAUSE_KEY)).scalar())
    streak = failing_streak(db)
    pendentes = _jobs_by_queue(db, Job.status == "pending")
    rodando = _jobs_by_queue(db, Job.status == "running")
    falhas = _jobs_by_queue(
        db, Job.status == "failed", Job.finished_at >= datetime.now(UTC) - FAILED_JOBS_WINDOW
    )

    agora = datetime.now(UTC)
    em_pausa = pausa is not None and pausa > agora
    ai = _ai_status(db)
    extras = _ops_fields(db, agora, streak, pausa, sum(falhas.values()), ai)
    degradado = (
        em_pausa or streak > 0 or bool(falhas)
        or any(a["level"] == "erro" for a in extras["alerts"])
    )
    return HealthOut(
        status="degraded" if degradado else "ok",
        db=True,
        last_collect_at=ultima[0] if ultima else None,
        last_collect_status=ultima[1] if ultima else None,
        collect_paused_until=pausa,
        failing_streak=streak,
        pending_jobs=pendentes,
        running_jobs=rodando,
        version=APP_VERSION,
        failed_jobs=falhas,
        disk_usage_gb=_disk_usage_gb(db),
        ai=ai,
        failed_landings=db.execute(
            select(func.count()).select_from(LandingPage).where(LandingPage.status == "failed")
        ).scalar_one(),
        paths=PathsOut(
            media_dir=settings.media_dir,
            export_dir=settings.export_dir,
            models_dir=settings.models_dir,
        ),
        **extras,
    )
