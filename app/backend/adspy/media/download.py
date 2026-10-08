"""Escolha das URLs de mídia no JSON bruto do anúncio e download de arquivos grandes (vídeo).

`pick_*` são funções puras (leem `Ad.raw`, o anúncio como veio da Meta). `download_file` baixa em
streaming e é a única função daqui que usa a rede; os testes passam um `client` com transporte
falso. `probe_video` usa o `ffprobe` (presente só na imagem do worker).
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
from pathlib import Path

import httpx

from adspy.media.thumbs import EXPIRED_STATUSES, MediaExpiredError

log = logging.getLogger(__name__)

DOWNLOAD_TIMEOUT_S = 60.0
MAX_VIDEO_BYTES = 200 * 1024 * 1024
FFPROBE_TIMEOUT_S = 60


class MediaTooLargeError(ValueError):
    """O arquivo passou do tamanho máximo permitido (ou veio vazio): repetir não ajuda."""


class ProbeError(ValueError):
    """O `ffprobe` não conseguiu ler o arquivo."""


def _s(value) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _first(*values) -> str | None:
    for v in values:
        if (s := _s(v)) is not None:
            return s
    return None


def _snapshot(raw: dict | None) -> dict:
    snap = (raw or {}).get("snapshot")
    return snap if isinstance(snap, dict) else {}


def _dicts(value) -> list[dict]:
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def pick_video_urls(raw: dict | None) -> list[tuple[str | None, str | None, str | None]]:
    """Vídeos do anúncio como `(hd_url, sd_url, preview_url)`: primeiro `videos`, depois `cards`.

    Só entram itens com pelo menos um link de vídeo (HD ou SD).
    """
    snap = _snapshot(raw)
    achados = []
    for item in _dicts(snap.get("videos")) + _dicts(snap.get("cards")):
        hd, sd = _s(item.get("video_hd_url")), _s(item.get("video_sd_url"))
        if hd or sd:
            achados.append((hd, sd, _s(item.get("video_preview_image_url"))))
    return achados


def pick_image_urls(raw: dict | None) -> list[str]:
    """Imagens do anúncio (`snapshot.images`): a original; senão a redimensionada."""
    snap = _snapshot(raw)
    urls = [
        _first(i.get("original_image_url"), i.get("resized_image_url"))
        for i in _dicts(snap.get("images"))
    ]
    return [u for u in urls if u]


def pick_card_urls(raw: dict | None) -> list[str]:
    """Imagem de cada cartão de carrossel (`snapshot.cards`); sem imagem, o preview do vídeo."""
    snap = _snapshot(raw)
    urls = [
        _first(
            c.get("original_image_url"),
            c.get("resized_image_url"),
            c.get("video_preview_image_url"),
        )
        for c in _dicts(snap.get("cards"))
    ]
    return [u for u in urls if u]


def download_file(
    url: str,
    dest: Path | str,
    *,
    timeout: float = DOWNLOAD_TIMEOUT_S,
    max_bytes: int = MAX_VIDEO_BYTES,
    client: httpx.Client | None = None,
) -> int:
    """Baixa `url` em streaming para `dest` (arquivo temporário + rename). Devolve os bytes.

    Levanta `MediaExpiredError` em 403/404/410, `MediaTooLargeError` acima de `max_bytes` (ou
    arquivo vazio) e `httpx.HTTPError` em erro de rede ou outro status de erro (a fila repete).
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    proprio = client is None
    http = client or httpx.Client(timeout=timeout, follow_redirects=True)
    total = 0
    try:
        with http.stream("GET", url) as resp:
            if resp.status_code in EXPIRED_STATUSES:
                raise MediaExpiredError(resp.status_code, url)
            resp.raise_for_status()
            declarado = resp.headers.get("content-length")
            if declarado and declarado.isdigit() and int(declarado) > max_bytes:
                raise MediaTooLargeError(f"Arquivo declara {declarado} bytes (máx. {max_bytes}).")
            with tmp.open("wb") as fh:
                for pedaco in resp.iter_bytes(chunk_size=256 * 1024):
                    total += len(pedaco)
                    if total > max_bytes:
                        raise MediaTooLargeError(f"Arquivo passou de {max_bytes} bytes.")
                    fh.write(pedaco)
        if total == 0:
            raise MediaTooLargeError("Arquivo vazio.")
        os.replace(tmp, dest)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    finally:
        if proprio:
            http.close()
    return total


def probe_video(path: Path | str) -> tuple[float, int, int]:
    """`(duração em segundos, largura, altura)` via ffprobe. Levanta `ProbeError`."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration:stream=width,height",
        "-of", "json", str(path),
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=FFPROBE_TIMEOUT_S, check=False
        )
    except FileNotFoundError as exc:
        raise ProbeError("ffprobe não está instalado neste ambiente.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ProbeError("ffprobe demorou demais.") from exc
    if proc.returncode != 0:
        raise ProbeError(f"ffprobe falhou: {proc.stderr.strip()[:200]}")
    try:
        data = json.loads(proc.stdout or "{}")
        duracao = float(data["format"]["duration"])
        streams = [s for s in data.get("streams", []) if s.get("width") and s.get("height")]
        largura, altura = int(streams[0]["width"]), int(streams[0]["height"])
    except (KeyError, ValueError, IndexError, TypeError) as exc:
        raise ProbeError("ffprobe não devolveu duração e dimensões.") from exc
    return duracao, largura, altura
