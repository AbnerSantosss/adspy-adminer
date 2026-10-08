"""Caminhos de mídia no disco (plano-backend §9).

Tudo é relativo ao `MEDIA_DIR`: `<creative_id % 1000>/<creative_id>/<kind>-<posição>.<ext>`.
A URL pública é sempre `/media/<caminho relativo>`.
"""

from __future__ import annotations

from pathlib import Path

from adspy.config import settings


def media_base(media_dir: Path | str | None = None) -> Path:
    """Pasta raiz das mídias (`MEDIA_DIR` quando não informada)."""
    return Path(media_dir or settings.media_dir)


def asset_relpath(creative_id: int, kind: str, position: int, ext: str) -> str:
    """`<id % 1000>/<id>/<kind>-<posição>.<ext>` (sempre com barras normais)."""
    ext = ext.lstrip(".")
    return f"{creative_id % 1000}/{creative_id}/{kind}-{position}.{ext}"


def ensure_dir(path: Path | str) -> Path:
    """Cria a pasta (e as de cima) se não existir. Devolve o próprio caminho."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p
