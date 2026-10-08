"""Backup do banco com `pg_dump` (plano-backend §14).

Formato escolhido: **custom** (`pg_dump -Fc`), que já sai compactado e é restaurado com
`pg_restore` (inclusive só algumas tabelas, se um dia precisar). Os arquivos ficam em `BACKUP_DIR`
(padrão `/data/backups`, que no Windows é `app/data/backups`) com o nome
`adspy-AAAA-MM-DD_HHMM.dump` (hora local). Depois de cada backup, as cópias mais antigas além de
`backup_keep` (setting, padrão 14) são apagadas. Como restaurar: `app/README.md`.
"""

from __future__ import annotations

import logging
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.engine import make_url

from adspy.config import settings
from adspy.jobs.scheduler import get_tz, utcnow

log = logging.getLogger(__name__)

BACKUP_KEEP_DEFAULT = 14
PREFIXO = "adspy-"
SUFIXO = ".dump"
_NOME_RE = re.compile(r"^adspy-(\d{4})-(\d{2})-(\d{2})_(\d{2})(\d{2})\.dump$")
PG_DUMP_TIMEOUT_S = 1800


@dataclass
class BackupResult:
    path: str
    size_bytes: int
    created_at: datetime


def backup_dir(directory: str | Path | None = None) -> Path:
    return Path(directory or settings.backup_dir)


def backup_filename(now: datetime) -> str:
    local = (now if now.tzinfo else now.replace(tzinfo=UTC)).astimezone(get_tz())
    return f"{PREFIXO}{local:%Y-%m-%d_%H%M}{SUFIXO}"


def _created_at(arquivo: Path) -> datetime:
    """Data do backup: a do nome do arquivo (hora local); se o nome fugir, a de modificação."""
    achou = _NOME_RE.match(arquivo.name)
    if achou:
        a, m, d, h, mi = (int(g) for g in achou.groups())
        try:
            return datetime(a, m, d, h, mi, tzinfo=get_tz()).astimezone(UTC)
        except ValueError:
            pass
    return datetime.fromtimestamp(arquivo.stat().st_mtime, UTC)


def list_backups(directory: str | Path | None = None) -> list[dict]:
    """Cópias existentes, da mais nova para a mais antiga: `{name, size_bytes, created_at}`."""
    pasta = backup_dir(directory)
    if not pasta.is_dir():
        return []
    itens = [
        {"name": f.name, "size_bytes": f.stat().st_size, "created_at": _created_at(f)}
        for f in pasta.iterdir()
        if f.is_file() and f.name.startswith(PREFIXO) and f.name.endswith(SUFIXO)
    ]
    itens.sort(key=lambda i: (i["created_at"], i["name"]), reverse=True)
    return itens


def _pg_command(destino: Path) -> tuple[list[str], dict[str, str]]:
    """Comando do `pg_dump` e ambiente (a senha vai em `PGPASSWORD`, nunca na linha de comando)."""
    url = make_url(settings.database_url)
    cmd = [
        "pg_dump", "-Fc",
        "-h", url.host or "db",
        "-p", str(url.port or 5432),
        "-U", url.username or "adspy",
        "-d", url.database or "adspy",
        "-f", str(destino),
    ]
    env = dict(os.environ)
    if url.password:
        env["PGPASSWORD"] = url.password
    return cmd, env


def rotate(keep: int, directory: str | Path | None = None) -> int:
    """Apaga as cópias além das `keep` mais novas. Devolve quantas apagou."""
    keep = max(1, int(keep))
    apagadas = 0
    for item in list_backups(directory)[keep:]:
        try:
            (backup_dir(directory) / item["name"]).unlink()
            apagadas += 1
        except OSError as exc:
            log.warning("Não foi possível apagar o backup antigo %s: %s", item["name"], exc)
    if apagadas:
        log.info("Backup: %s cópia(s) antiga(s) apagada(s); ficam as %s mais novas", apagadas, keep)
    return apagadas


def run_backup(
    *, now: datetime | None = None, keep: int | None = None, directory: str | Path | None = None
) -> BackupResult:
    """Gera o backup agora e apaga as cópias antigas. Levanta `RuntimeError` se falhar."""
    agora = now or utcnow()
    pasta = backup_dir(directory)
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / backup_filename(agora)
    parcial = destino.with_name(destino.name + ".parcial")
    cmd, env = _pg_command(parcial)
    try:
        proc = subprocess.run(cmd, env=env, capture_output=True, text=True,
                              timeout=PG_DUMP_TIMEOUT_S)
    except FileNotFoundError as exc:
        raise RuntimeError("O programa pg_dump não está instalado neste contêiner.") from exc
    except subprocess.TimeoutExpired as exc:
        parcial.unlink(missing_ok=True)
        raise RuntimeError("O backup demorou demais e foi cancelado.") from exc
    if proc.returncode != 0:
        parcial.unlink(missing_ok=True)
        detalhe = (proc.stderr or "").strip().splitlines()
        raise RuntimeError(f"O pg_dump falhou: {detalhe[-1] if detalhe else proc.returncode}")
    if not parcial.is_file() or parcial.stat().st_size == 0:
        parcial.unlink(missing_ok=True)
        raise RuntimeError("O pg_dump terminou sem gerar o arquivo de backup.")
    os.replace(parcial, destino)
    tamanho = destino.stat().st_size
    log.info("Backup gerado: %s (%.1f MB)", destino, tamanho / 1024**2)
    rotate(BACKUP_KEEP_DEFAULT if keep is None else keep, pasta)
    return BackupResult(path=str(destino), size_bytes=tamanho, created_at=_created_at(destino))
