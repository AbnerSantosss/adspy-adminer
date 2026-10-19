"""Operação: liberar a coleta, resumo diário de teste e backups."""

from __future__ import annotations

import logging
import shutil
import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.db import get_db
from adspy.jobs import queue, scheduler
from adspy.jobs.scheduler import PAUSED_UNTIL_KEY, get_setting, set_setting
from adspy.models import Job, Keyword, LandingPage, Page
from adspy.ops import backup, digest
from adspy.schemas.ops import (
    BackupList,
    BackupOut,
    CollectNowOut,
    DigestTestOut,
    OkOut,
    RetryLandingsOut,
)

log = logging.getLogger(__name__)

router = APIRouter(tags=["operação"])

BACKUP_JOB_KEY = "backup_db:manual"
BACKUP_WAIT_S = 180
BACKUP_POLL_S = 1.0


def _keep(db: Session) -> int:
    valor = get_setting(db, "backup_keep", backup.BACKUP_KEEP_DEFAULT)
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor < 1:
        return backup.BACKUP_KEEP_DEFAULT
    return int(valor)


def _wait_job(db: Session, job_id: int) -> Job:
    """Espera o worker terminar a tarefa (até `BACKUP_WAIT_S`). Devolve a tarefa como está."""
    limite = time.monotonic() + BACKUP_WAIT_S
    while True:
        job = db.get(Job, job_id, populate_existing=True)
        if job is None or job.status in ("done", "failed"):
            return job
        if job.attempts and job.last_error:  # falhou e está esperando nova tentativa
            return job
        if time.monotonic() >= limite:
            return job
        db.rollback()  # encerra a transação para a próxima leitura ver o que o worker gravou
        time.sleep(BACKUP_POLL_S)


def _backup_through_worker(db: Session) -> None:
    """A API não tem `pg_dump`: pede a tarefa `backup_db` ao worker e espera ela terminar."""
    job = queue.enqueue(db, "ops", "backup_db", {}, dedupe_key=BACKUP_JOB_KEY, priority=20)
    db.commit()
    if job is None:  # já há um backup manual na fila: espera por ele
        job = (
            db.query(Job)
            .filter(Job.dedupe_key == BACKUP_JOB_KEY, Job.status.in_(("pending", "running")))
            .order_by(Job.id.desc())
            .first()
        )
        if job is None:
            return
    job = _wait_job(db, job.id)
    if job is None or job.status == "done":
        return
    if job.status == "failed" or job.last_error:
        erro = (job.last_error or "").strip().splitlines()
        raise HTTPException(
            status_code=500, detail=f"O backup falhou: {erro[0] if erro else 'erro desconhecido'}"
        )
    raise HTTPException(
        status_code=504,
        detail="O backup ainda está sendo feito. Veja a lista de backups em alguns instantes.",
    )


@router.post("/ops/resume-collect", response_model=OkOut)
def resume_collect(db: Session = Depends(get_db)):
    """Libera a coleta agora: apaga a pausa por bloqueio (`collect_paused_until`)."""
    set_setting(db, PAUSED_UNTIL_KEY, None)
    db.commit()
    log.info("Pausa da coleta removida pelo usuário")
    return OkOut(ok=True)


@router.post("/ops/collect-now", response_model=CollectNowOut)
def collect_now(db: Session = Depends(get_db)):
    """Varredura nova agora: toda palavra-chave ativa e página acompanhada volta a vencer e
    entra na fila como coleta manual (ignora a janela; respeita a pausa por bloqueio e o rodízio
    de orçamento). O atalho `abrir.cmd` chama isto a cada abertura do app; a análise (notas,
    selos, miniaturas) segue sozinha depois de cada coleta.
    """
    agora = scheduler.utcnow()
    db.execute(update(Keyword).where(Keyword.active.is_(True)).values(next_run_at=agora))
    db.execute(update(Page).where(Page.tracking != "none").values(next_collect_at=agora))
    res = scheduler.tick(db, agora, daily=False, manual=True)
    db.commit()
    log.info(
        "Varredura pedida pelo usuário: %s palavra(s)-chave e %s página(s) enfileiradas%s",
        res.keywords, res.pages, f" ({res.skipped})" if res.skipped else "",
    )
    return CollectNowOut(keywords=res.keywords, pages=res.pages, skipped=res.skipped)


@router.post("/ops/retry-landings", response_model=RetryLandingsOut)
def retry_landings(db: Session = Depends(get_db)):
    """Tenta ler de novo todas as páginas de venda que deram erro."""
    from adspy.enrich.tasks import enqueue_failed_landings

    com_erro = db.execute(
        select(func.count()).select_from(LandingPage).where(LandingPage.status == "failed")
    ).scalar_one()
    novas = enqueue_failed_landings(db, priority=10)
    db.commit()
    return RetryLandingsOut(failed=int(com_erro), queued=novas)


@router.post("/ops/digest/test", response_model=DigestTestOut)
def digest_test(db: Session = Depends(get_db)):
    """Gera o resumo na hora: envia por e-mail se houver SMTP; senão grava o HTML em arquivo."""
    resultado = digest.send_digest(db, test=True)
    db.commit()
    return DigestTestOut(**resultado)


@router.post("/ops/backup", response_model=BackupOut)
def make_backup(db: Session = Depends(get_db)):
    """Faz um backup agora e devolve o arquivo gerado."""
    if shutil.which("pg_dump"):
        try:
            res = backup.run_backup(keep=_keep(db))
        except RuntimeError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        return BackupOut(path=res.path, size_bytes=res.size_bytes, created_at=res.created_at)
    _backup_through_worker(db)
    itens = backup.list_backups()
    if not itens:
        raise HTTPException(
            status_code=500, detail="O backup terminou, mas o arquivo não apareceu."
        )
    novo = itens[0]
    return BackupOut(
        path=f"{settings.backup_dir.rstrip('/')}/{novo['name']}",
        size_bytes=novo["size_bytes"],
        created_at=novo["created_at"],
    )


@router.get("/ops/backups", response_model=BackupList)
def list_backups():
    return BackupList(items=backup.list_backups(), dir=settings.backup_dir)
