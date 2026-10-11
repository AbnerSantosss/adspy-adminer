"""Números e avisos de saúde do sistema, usados por `GET /health` e pelo resumo diário.

Tudo aqui só LÊ: nenhum aviso muda estado. Os níveis são `erro` (a coleta está quebrada) e `aviso`
(algo pede atenção). Só `erro` deixa o status geral do `/health` como `degraded`.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.jobs.scheduler import (
    _aware,
    ads_seen_today,
    get_collect_window,
    get_daily_budget,
    get_paused_until,
    get_setting,
    get_tz,
    utcnow,
)
from adspy.models import CollectRun, Job
from adspy.ops import backup as backup_mod

log = logging.getLogger(__name__)

FAILED_RUN_STATUSES = frozenset({"error", "blocked", "failed"})
STREAK_SCAN = 20
STREAK_ALERT = 3
FAILED_JOBS_WINDOW = timedelta(hours=24)
BACKUP_MAX_AGE = timedelta(days=2)
RATE_WINDOW = timedelta(days=7)
DIGEST_TIME_DEFAULT = "08:00"


def count_failing_streak(db: Session) -> int:
    """Execuções seguidas (da mais recente para trás) que terminaram em erro ou bloqueio."""
    status = db.execute(
        select(CollectRun.status)
        .where(CollectRun.status != "running")
        .order_by(CollectRun.started_at.desc(), CollectRun.id.desc())
        .limit(STREAK_SCAN)
    ).scalars()
    n = 0
    for s in status:
        if s not in FAILED_RUN_STATUSES:
            break
        n += 1
    return n


def error_rate_7d(db: Session, now: datetime | None = None) -> tuple[float, int]:
    """`(taxa de erro de 0 a 1, execuções)` dos últimos 7 dias; execução em andamento não conta."""
    desde = _aware(now or utcnow()) - RATE_WINDOW
    total, ruins = db.execute(
        select(
            func.count(),
            func.count().filter(CollectRun.status.in_(FAILED_RUN_STATUSES)),
        ).where(CollectRun.started_at >= desde, CollectRun.status != "running")
    ).one()
    return (round(ruins / total, 4) if total else 0.0), int(total)


# --------------------------------------------------------------------------- blocos do /health


def budget_info(db: Session, now: datetime | None = None) -> dict:
    return {
        "used": ads_seen_today(db, now),
        "limit": get_daily_budget(db),
        "window": get_collect_window(db),
    }


def _dir_gb(pasta: str | Path) -> float:
    """Tamanho total dos arquivos de uma pasta, em GB. Pasta ausente ou ilegível vale 0."""
    total = 0
    try:
        for arquivo in Path(pasta).rglob("*"):
            try:
                if arquivo.is_file():
                    total += arquivo.stat().st_size
            except OSError:
                continue
    except OSError as exc:
        log.warning("Não foi possível medir %s: %s", pasta, exc)
    return round(total / 1024**3, 3)


def disk_info(db: Session) -> dict:
    """GB usados por mídia (vídeos baixados), exportações e backups, e a cota de mídia."""
    from adspy.ops.cleanup import media_quota

    uso, limite = media_quota(db)
    return {
        "media_gb": round(uso, 3),
        "export_gb": _dir_gb(settings.export_dir),
        "backups_gb": _dir_gb(settings.backup_dir),
        "limit_gb": limite,
    }


def backup_info() -> dict:
    itens = backup_mod.list_backups()
    return {
        "last_at": itens[0]["created_at"] if itens else None,
        "count": len(itens),
        "dir": settings.backup_dir,
    }


def mask_email(texto: str) -> str | None:
    """"bia@hotmail.com" vira "b***@hotmail.com"; vários endereços ficam separados por vírgula."""
    saida = []
    for parte in texto.split(","):
        parte = parte.strip()
        if not parte:
            continue
        usuario, arroba, dominio = parte.partition("@")
        saida.append(f"{usuario[:1]}***{arroba}{dominio}" if arroba else f"{parte[:1]}***")
    return ", ".join(saida) or None


def digest_info(db: Session) -> dict:
    """Destinatário (mascarado), horário e último envio do resumo diário."""
    horario = get_setting(db, "digest_time", DIGEST_TIME_DEFAULT)
    return {
        "to_masked": mask_email(settings.digest_to),
        "time": horario if isinstance(horario, str) else DIGEST_TIME_DEFAULT,
        "last_sent_at": last_digest_sent(db),
    }


# --------------------------------------------------------------------------- avisos


def build_alerts(
    *,
    now: datetime,
    streak: int,
    paused_until: datetime | None,
    budget: dict,
    failed_jobs_24h: int,
    disk: dict,
    ai: dict | None,
    backup: dict,
) -> list[dict]:
    """Lista de avisos em português, do mais grave ao menos grave."""
    avisos: list[dict] = []

    def add(level: str, code: str, message: str) -> None:
        avisos.append({"level": level, "code": code, "message": message})

    if streak >= STREAK_ALERT:
        add(
            "erro", "coleta_falhando",
            f"Coleta falhou {streak} vezes seguidas. Veja a aba Execuções; se foi bloqueio, "
            "espere a pausa terminar antes de tentar de novo.",
        )
    if paused_until is not None and paused_until > now:
        quando = paused_until.astimezone(get_tz()).strftime("%d/%m às %H:%M")
        add("aviso", "coleta_pausada", f"Coleta pausada por bloqueio até {quando}.")
    if budget["limit"] > 0 and budget["used"] >= budget["limit"]:
        add(
            "aviso", "orcamento_esgotado",
            f"Orçamento do dia esgotado: {budget['used']} de {budget['limit']} anúncios lidos. "
            "A coleta volta amanhã.",
        )
    if failed_jobs_24h:
        add(
            "aviso", "tarefas_com_falha",
            f"{failed_jobs_24h} tarefa(s) com falha nas últimas 24 horas. "
            "Use \"tentar de novo\" na aba Saúde.",
        )
    if disk.get("limit_gb") is not None and disk["media_gb"] > disk["limit_gb"]:
        add(
            "aviso", "disco_cota",
            f"Os vídeos ocupam {disk['media_gb']:.1f} GB, acima do limite de "
            f"{disk['limit_gb']:g} GB. A limpeza automática (uma vez por dia) só apaga vídeos "
            "sem favorito, fora de coleção e com selo abaixo do mínimo para arquivar; aumente "
            "o limite em Configurações se preferir.",
        )
    if ai and ai.get("enabled") and ai.get("cap_reached"):
        add(
            "aviso", "ia_teto",
            "O teto mensal de gasto com IA foi atingido. A IA fica parada até o mês seguinte "
            "ou até você aumentar o limite em Configurações.",
        )
    ultimo = backup.get("last_at")
    if backup.get("count") and ultimo is not None and now - ultimo > BACKUP_MAX_AGE:
        add(
            "aviso", "backup_atrasado",
            "O último backup do banco tem mais de 2 dias. Veja se o worker está ligado "
            "ou faça um backup agora.",
        )
    return avisos


def failed_jobs_last_24h(db: Session, now: datetime | None = None) -> int:
    desde = _aware(now or utcnow()) - FAILED_JOBS_WINDOW
    return int(
        db.execute(
            select(func.count()).select_from(Job).where(
                Job.status == "failed", Job.finished_at >= desde
            )
        ).scalar_one()
    )


def current_alerts(db: Session, now: datetime | None = None) -> list[dict]:
    """Avisos de saúde de agora (usado pelo resumo diário)."""
    from adspy.modeling import llm

    agora = _aware(now or utcnow())
    try:
        ai = llm.status(db, agora)
    except Exception as exc:
        log.warning("Não foi possível ler o estado da IA: %s", exc)
        db.rollback()
        ai = None
    return build_alerts(
        now=agora,
        streak=count_failing_streak(db),
        paused_until=get_paused_until(db),
        budget=budget_info(db, agora),
        failed_jobs_24h=failed_jobs_last_24h(db, agora),
        disk=disk_info(db),
        ai=ai,
        backup=backup_info(),
    )


def last_digest_sent(db: Session) -> datetime | None:
    valor = get_setting(db, "digest_last_sent_at")
    if not isinstance(valor, str) or not valor:
        return None
    try:
        return _aware(datetime.fromisoformat(valor.replace("Z", "+00:00")))
    except ValueError:
        return None
