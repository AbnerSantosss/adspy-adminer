"""Tarefas diárias: `rollup_day` (fila `compute`) e, na fila `ops`, `send_digest`, `backup_db` e
`cleanup_ops`.

Payload de `rollup_day`: `{"day": "AAAA-MM-DD"}`. Sem `day`, consolida ontem e hoje (no fuso do
sistema), porque o dia de ontem só fecha depois da última coleta.

Para cada dia: estatísticas por página e por produto. Depois, uma vez só: contadores dos
produtos (criativos ativos, anúncios ativos, páginas, países) e temperatura (plano-backend §10).
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from sqlalchemy.orm import Session

from adspy.jobs.handlers import register
from adspy.jobs.scheduler import get_setting, local_day, utcnow
from adspy.ops import backup, cleanup, digest
from adspy.stats.rollup import (
    refresh_product_counters,
    rollup_page_day,
    rollup_product_day,
    score_products,
)

log = logging.getLogger(__name__)


@register("rollup_day")
def rollup_day(session: Session, payload: dict) -> None:
    texto = (payload or {}).get("day")
    if texto:
        dias = [date.fromisoformat(str(texto))]
    else:
        hoje = local_day()
        dias = [hoje - timedelta(days=1), hoje]
    for dia in dias:
        paginas = rollup_page_day(session, dia)
        produtos = rollup_product_day(session, dia)
        log.info(
            "rollup_day %s: %s página(s) e %s produto(s) consolidado(s)", dia, paginas, produtos
        )
    alterados = refresh_product_counters(session)
    calculados = score_products(session, utcnow())
    log.info(
        "rollup_day: contadores de %s produto(s) atualizados; temperatura de %s produto(s)",
        alterados, calculados,
    )


@register("send_digest")
def send_digest(session: Session, payload: dict) -> None:
    """Resumo diário (fila `ops`): envia por e-mail ou, sem SMTP, grava o HTML em `EXPORT_DIR`."""
    resultado = digest.send_digest(session)
    log.info("send_digest: %s", resultado["message"])


@register("backup_db")
def backup_db(session: Session, payload: dict) -> None:
    """Backup diário do banco com `pg_dump`, guardando as `backup_keep` cópias mais novas."""
    manter = get_setting(session, "backup_keep", backup.BACKUP_KEEP_DEFAULT)
    if isinstance(manter, bool) or not isinstance(manter, (int, float)) or manter < 1:
        manter = backup.BACKUP_KEEP_DEFAULT
    resultado = backup.run_backup(keep=int(manter))
    log.info("backup_db: %s (%s bytes)", resultado.path, resultado.size_bytes)


@register("cleanup_ops")
def cleanup_ops(session: Session, payload: dict) -> None:
    """Apaga tarefas antigas e confere a cota de disco da mídia (só avisa, não apaga vídeo)."""
    resultado = cleanup.cleanup(session)
    log.info("cleanup_ops: %s", resultado)
