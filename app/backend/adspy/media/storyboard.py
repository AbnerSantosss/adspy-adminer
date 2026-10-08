"""Storyboard de um vídeo: quadros-chave em WebP de 480 px (plano-backend §9).

Quadros fixos em 0,5 s, 1,5 s e 3 s (ajustados à duração) mais um por troca de cena
(`select='gt(scene,0.35)'`), no máximo 12. Usa `ffmpeg` (presente só na imagem do worker).
"""

from __future__ import annotations

import logging
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from adspy.media.download import ProbeError, probe_video
from adspy.media.paths import ensure_dir

log = logging.getLogger(__name__)

MAX_FRAMES = 12
FRAME_WIDTH = 480
SCENE_THRESHOLD = 0.35
FIXED_TIMES = (0.5, 1.5, 3.0)
MIN_GAP_S = 0.4  # quadros mais próximos que isso são praticamente o mesmo momento
FFMPEG_TIMEOUT_S = 180
_PTS = re.compile(r"pts_time:([0-9]+(?:\.[0-9]+)?)")


class StoryboardError(RuntimeError):
    """Não foi possível gerar o storyboard."""


@dataclass(frozen=True)
class Frame:
    position: int
    time_s: float
    path: Path
    width: int
    height: int


def scene_times(video_path: Path | str, *, threshold: float = SCENE_THRESHOLD) -> list[float]:
    """Instantes (s) das trocas de cena, lidos do `showinfo` no stderr do ffmpeg."""
    cmd = [
        "ffmpeg", "-hide_banner", "-nostdin", "-i", str(video_path),
        "-vf", f"select='gt(scene,{threshold})',showinfo",
        "-vsync", "vfr", "-an", "-f", "null", "-",
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=FFMPEG_TIMEOUT_S, check=False
        )
    except FileNotFoundError as exc:
        raise StoryboardError("ffmpeg não está instalado neste ambiente.") from exc
    except subprocess.TimeoutExpired as exc:
        raise StoryboardError("ffmpeg demorou demais ao detectar cenas.") from exc
    if proc.returncode != 0:
        raise StoryboardError(f"ffmpeg falhou ao detectar cenas: {proc.stderr.strip()[-200:]}")
    return [float(m.group(1)) for m in _PTS.finditer(proc.stderr)]


def choose_times(
    duration_s: float, scenes: list[float], *, max_frames: int = MAX_FRAMES
) -> list[float]:
    """Instantes dos quadros: fixos + trocas de cena, sem repetir momentos, no máximo `max_frames`.

    Vídeo com 3 s ou mais sempre tem os 3 quadros fixos; vídeo mais curto usa 10%, 40% e 80%
    da duração. Nenhum instante passa de `duração - 0,1 s`.
    """
    fim = max(0.0, duration_s - 0.1)
    if duration_s >= FIXED_TIMES[-1]:
        fixos = [min(t, fim) for t in FIXED_TIMES]
    else:
        fixos = [min(duration_s * f, fim) for f in (0.1, 0.4, 0.8)]
    escolhidos: list[float] = []

    def _cabe(t: float) -> bool:
        return all(abs(t - e) >= MIN_GAP_S for e in escolhidos)

    for t in fixos:
        if _cabe(t):
            escolhidos.append(round(t, 2))
    for t in sorted(scenes):
        if len(escolhidos) >= max_frames:
            break
        t = min(t, fim)
        if _cabe(t):
            escolhidos.append(round(t, 2))
    return sorted(escolhidos)[:max_frames]


def _extract_frame(video_path: Path, t: float, dest: Path) -> tuple[int, int]:
    """Extrai um quadro em `t` segundos e grava como WebP de até 480 px de largura."""
    tmp_png = dest.with_name(dest.stem + ".tmp.png")
    cmd = [
        "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
        "-ss", f"{t:.2f}", "-i", str(video_path),
        "-frames:v", "1", "-vf", f"scale='min({FRAME_WIDTH},iw)':-2", str(tmp_png),
    ]
    proc = subprocess.run(
        cmd, capture_output=True, text=True, timeout=FFMPEG_TIMEOUT_S, check=False
    )
    if proc.returncode != 0 or not tmp_png.is_file() or tmp_png.stat().st_size == 0:
        tmp_png.unlink(missing_ok=True)
        raise StoryboardError(
            f"ffmpeg não extraiu o quadro de {t:.2f}s: {proc.stderr.strip()[-200:]}"
        )
    try:
        with Image.open(tmp_png) as img:
            img.load()
            img = img.convert("RGB")
            img.save(dest, format="WEBP", quality=80, method=4)
            return img.size
    finally:
        tmp_png.unlink(missing_ok=True)


def make_storyboard(
    video_path: Path | str,
    out_dir: Path | str,
    creative_id: int,
    *,
    max_frames: int = MAX_FRAMES,
) -> list[Frame]:
    """Gera `out_dir/storyboard-<n>.webp` e devolve os quadros (posição, instante, caminho...).

    Levanta `StoryboardError` se o vídeo não puder ser lido ou se nenhum quadro sair.
    """
    video_path = Path(video_path)
    out = ensure_dir(out_dir)
    try:
        duracao, _largura, _altura = probe_video(video_path)
    except ProbeError as exc:
        raise StoryboardError(str(exc)) from exc
    try:
        cenas = scene_times(video_path)
    except StoryboardError as exc:
        log.warning("Criativo %s: sem detecção de cenas (%s); só quadros fixos", creative_id, exc)
        cenas = []
    quadros: list[Frame] = []
    for t in choose_times(duracao, cenas, max_frames=max_frames):
        dest = out / f"storyboard-{len(quadros)}.webp"
        try:
            w, h = _extract_frame(video_path, t, dest)
        except StoryboardError as exc:
            log.warning("Criativo %s: %s", creative_id, exc)
            continue
        quadros.append(Frame(position=len(quadros), time_s=t, path=dest, width=w, height=h))
    if not quadros:
        raise StoryboardError("Nenhum quadro foi extraído do vídeo.")
    # apaga sobras de uma execução anterior que tinha mais quadros
    for sobra in out.glob("storyboard-*.webp"):
        n = sobra.stem.rsplit("-", 1)[-1]
        if n.isdigit() and int(n) >= len(quadros):
            sobra.unlink(missing_ok=True)
    log.info("Criativo %s: storyboard com %s quadro(s)", creative_id, len(quadros))
    return quadros
