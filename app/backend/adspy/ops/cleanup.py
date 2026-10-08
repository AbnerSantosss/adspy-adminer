"""Limpeza periódica (plano-backend §14): tarefas antigas e cota de disco da mídia.

- tarefas `done` com mais de `cleanup_done_days` dias (padrão 30) e `failed` com mais de
  `cleanup_failed_days` (padrão 90) são apagadas;
- a cota de mídia (`media_policy.max_gb`) só gera aviso: quem apaga vídeo é a tarefa
  `cleanup_media`, que respeita favoritos, coleções e campeões.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from adspy.jobs.scheduler import get_setting, utcnow
from adspy.models import Job

log = logging.getLogger(__name__)

DONE_DAYS_DEFAULT = 30
FAILED_DAYS_DEFAULT = 90


def _days(session: Session, key: str, padrao: int) -> int:
    valor = get_setting(session, key, padrao)
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor < 1:
        return padrao
    return int(valor)


def media_quota(session: Session) -> tuple[float, float | None]:
    """`(uso em GB dos vídeos, limite em GB)`; limite None se a política não existir."""
    from adspy.media.tasks import disk_usage_bytes

    politica = get_setting(session, "media_policy", {})
    limite = politica.get("max_gb") if isinstance(politica, dict) else None
    if isinstance(limite, bool) or not isinstance(limite, (int, float)):
        limite = None
    return disk_usage_bytes(session) / 1024**3, (float(limite) if limite is not None else None)


def cleanup(session: Session, *, now: datetime | None = None) -> dict:
    """Apaga tarefas antigas e confere a cota de mídia. Não faz commit."""
    agora = now or utcnow()
    dias_ok = _days(session, "cleanup_done_days", DONE_DAYS_DEFAULT)
    dias_falha = _days(session, "cleanup_failed_days", FAILED_DAYS_DEFAULT)
    feitas = session.execute(
        delete(Job).where(Job.status == "done", Job.finished_at < agora - timedelta(days=dias_ok))
    ).rowcount
    com_falha = session.execute(
        delete(Job).where(
            Job.status == "failed", Job.finished_at < agora - timedelta(days=dias_falha)
        )
    ).rowcount
    uso, limite = media_quota(session)
    acima = limite is not None and uso > limite
    if acima:
        log.warning(
            "Limpeza: vídeos ocupam %.1f GB, acima do limite de %.1f GB (nada foi apagado "
            "aqui; a limpeza de mídia roda sozinha uma vez por dia)", uso, limite,
        )
    log.info("Limpeza: %s tarefa(s) concluída(s) e %s com falha apagadas", feitas, com_falha)
    return {
        "done_deleted": feitas,
        "failed_deleted": com_falha,
        "media_gb": round(uso, 3),
        "media_limit_gb": limite,
        "media_over_limit": acima,
    }
