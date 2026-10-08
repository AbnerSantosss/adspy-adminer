"""Miniaturas: baixar, validar, redimensionar para WebP de 480 px (plano-backend §9).

`make_thumb` é pura (bytes -> arquivo) e não toca a rede; `download_image` é a única
função daqui que usa a internet e pode ser trocada por um fake nos testes.
"""

from __future__ import annotations

import io
import logging
import os
from dataclasses import dataclass
from pathlib import Path

import httpx
from PIL import Image, ImageOps, UnidentifiedImageError

log = logging.getLogger(__name__)

THUMB_WIDTH = 480
THUMB_QUALITY = 80
DOWNLOAD_TIMEOUT_S = 20.0
MAX_DOWNLOAD_BYTES = 25 * 1024 * 1024
# Links de mídia da Meta expirados respondem assim (plano-backend §9, H4).
EXPIRED_STATUSES = frozenset({403, 404, 410})
THUMBS_SUBDIR = "thumbs"


class InvalidImageError(ValueError):
    """Os bytes baixados não são uma imagem utilizável."""


class MediaExpiredError(Exception):
    """O link de origem não vale mais (HTTP 403, 404 ou 410)."""

    def __init__(self, status_code: int, url: str):
        super().__init__(f"Link de mídia expirado (HTTP {status_code})")
        self.status_code = status_code
        self.url = url


@dataclass(frozen=True)
class ThumbInfo:
    path: str  # relativo ao media_dir quando `media_dir` foi informado; senão, o destino
    bytes: int
    width: int
    height: int


def thumb_relpath(creative_id: int, position: int = 0) -> str:
    """`thumbs/<id>.webp` para a posição 0; `thumbs/<id>-<posição>.webp` para as demais."""
    nome = f"{creative_id}.webp" if position == 0 else f"{creative_id}-{position}.webp"
    return f"{THUMBS_SUBDIR}/{nome}"


def make_thumb(
    data: bytes, dest: Path, *, media_dir: Path | None = None, width: int = THUMB_WIDTH
) -> ThumbInfo:
    """Valida `data` como imagem, reduz para `width` px de largura (sem ampliar) e grava WebP.

    A escrita é atômica (arquivo temporário + rename). Levanta `InvalidImageError`.
    """
    if not data:
        raise InvalidImageError("Imagem vazia.")
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.load()  # decodifica de verdade: pega arquivo truncado
            img.seek(0)  # GIF/WebP animado: só o primeiro quadro
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "RGBA"):
                tem_alfa = img.mode in ("LA", "PA") or "transparency" in img.info
                img = img.convert("RGBA" if tem_alfa else "RGB")
            if img.width < 1 or img.height < 1:
                raise InvalidImageError("Imagem sem dimensões.")
            if img.width > width:
                altura = max(1, round(img.height * width / img.width))
                img = img.resize((width, altura), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="WEBP", quality=THUMB_QUALITY, method=4)
            w, h = img.size
    except InvalidImageError:
        raise
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        EOFError,
        Image.DecompressionBombError,
    ) as exc:
        raise InvalidImageError(f"Arquivo não é uma imagem válida: {exc}") from exc

    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    tmp.write_bytes(buf.getvalue())
    os.replace(tmp, dest)

    caminho = dest.relative_to(media_dir).as_posix() if media_dir else str(dest)
    return ThumbInfo(path=caminho, bytes=len(buf.getvalue()), width=w, height=h)


def download_image(url: str, *, timeout: float = DOWNLOAD_TIMEOUT_S) -> bytes:
    """Baixa `url` (httpx, timeout de 20 s).

    Levanta `MediaExpiredError` em 403/404/410; `httpx.HTTPError` em erro de rede ou outro
    status de erro (a fila repete a tarefa); `InvalidImageError` se passar do tamanho máximo.
    """
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url, headers={"Accept": "image/*,*/*;q=0.5"})
    if resp.status_code in EXPIRED_STATUSES:
        raise MediaExpiredError(resp.status_code, url)
    resp.raise_for_status()
    if len(resp.content) > MAX_DOWNLOAD_BYTES:
        raise InvalidImageError("Imagem grande demais.")
    return resp.content


def store_thumb(
    data: bytes, media_dir: Path | str, creative_id: int, position: int = 0
) -> ThumbInfo:
    """Grava a miniatura em `<media_dir>/thumbs/<creative_id>[-<posição>].webp`."""
    base = Path(media_dir)
    return make_thumb(data, base / thumb_relpath(creative_id, position), media_dir=base)
