"""Limpeza da cota de vídeos pela linha de comando (fora da fila).

    python -m adspy.media.cleanup_cmd           # simulação: não apaga nada
    python -m adspy.media.cleanup_cmd --apply   # apaga de verdade (mesma regra da tarefa diária)
    python -m adspy.media.cleanup_cmd --all-candidates          # simula apagar TODOS os candidatos
    python -m adspy.media.cleanup_cmd --all-candidates --apply  # apaga todos, ignorando a cota

`--all-candidates` não para na cota de 90 %: apaga (ou simula) todo vídeo que a política permite
apagar (sem favorito, coleção, selo >= `archive_min_badge` nem download nas últimas 24 h). O
criativo volta a ficar só com a miniatura; o vídeo pode ser baixado de novo pelo play.

Mostra também os arquivos órfãos (no disco, sem registro `ok` em `media_assets`), só contando:
órfão nunca é apagado por aqui.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.config import setup_logging
from adspy.db import session_scope
from adspy.media.paths import media_base
from adspy.media.tasks import run_media_cleanup
from adspy.models import MediaAsset

GB = 1024**3


def orphan_files(session: Session, media_dir: Path | str | None = None) -> dict:
    """Arquivos de criativo sob `MEDIA_DIR` sem `media_assets` `ok` apontando (só conta)."""
    base = media_base(media_dir)
    registrados = set(
        session.execute(
            select(MediaAsset.path).where(MediaAsset.status == "ok", MediaAsset.path.is_not(None))
        ).scalars()
    )
    total = {"files": 0, "bytes": 0, "videos": 0, "video_bytes": 0}
    for arq in base.rglob("*"):
        if not arq.is_file():
            continue
        rel = arq.relative_to(base).as_posix()
        topo = rel.split("/", 1)[0]
        # só as pastas de `media_assets` (thumbs/ e <id%1000>/<id>/): products/ e landing/
        # pertencem a outras tabelas e não são órfãos
        if rel in registrados or "/" not in rel or not (topo == "thumbs" or topo.isdigit()):
            continue
        tamanho = arq.stat().st_size
        total["files"] += 1
        total["bytes"] += tamanho
        if arq.suffix == ".mp4":
            total["videos"] += 1
            total["video_bytes"] += tamanho
    return total


def _in_gb(dados: dict) -> dict:
    """Troca cada `*bytes` por `*gb` (GiB, 2 casas) para leitura humana."""
    saida: dict = {}
    for chave, valor in dados.items():
        if isinstance(valor, dict):
            saida[chave] = _in_gb(valor)
        elif chave.endswith("bytes") and isinstance(valor, int):
            saida[chave[: -len("bytes")] + "gb"] = round(valor / GB, 2)
        else:
            saida[chave] = valor
    return saida


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(description="Limpeza da cota de vídeos")
    parser.add_argument("--apply", action="store_true", help="apaga de verdade")
    parser.add_argument("--no-orphans", action="store_true", help="não varre órfãos no disco")
    parser.add_argument(
        "--all-candidates", action="store_true",
        help="apaga todos os vídeos candidatos, sem parar na cota de 90 %%",
    )
    args = parser.parse_args(argv)
    setup_logging()
    with session_scope() as session:
        resumo = run_media_cleanup(
            session, dry_run=not args.apply, all_candidates=args.all_candidates
        )
        if not args.no_orphans:
            resumo["orphans"] = orphan_files(session)
        if not args.apply:
            session.rollback()
    print(json.dumps(_in_gb(resumo), ensure_ascii=False, indent=2, default=str))
    return resumo


if __name__ == "__main__":
    main()
