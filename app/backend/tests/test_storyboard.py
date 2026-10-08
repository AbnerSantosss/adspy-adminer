"""Storyboard: quadros fixos + trocas de cena, WebP de 480 px (precisa de ffmpeg)."""

from __future__ import annotations

import shutil
import subprocess

import pytest
from PIL import Image

from adspy.media.storyboard import (
    MAX_FRAMES,
    StoryboardError,
    choose_times,
    make_storyboard,
    scene_times,
)

TEM_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
pula_sem_ffmpeg = pytest.mark.skipif(not TEM_FFMPEG, reason="ffmpeg não instalado neste ambiente")


def _video(path, cores, seg_por_cor, largura=640, altura=360):
    """Vídeo sintético: uma cor lisa por trecho, concatenadas (cada troca é uma cena)."""
    entradas, filtros = [], []
    for i, cor in enumerate(cores):
        entradas += [
            "-f", "lavfi", "-i", f"color=c={cor}:s={largura}x{altura}:d={seg_por_cor}:r=10"
        ]
        filtros.append(f"[{i}:v]")
    filtro = "".join(filtros) + f"concat=n={len(cores)}:v=1:a=0[v]"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", *entradas, "-filter_complex", filtro,
         "-map", "[v]", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )


# ------------------------------------------------------------------ choose_times (puro)


def test_choose_times_video_longo_traz_os_tres_fixos_e_as_cenas():
    t = choose_times(10.0, [2.0, 4.0, 4.1, 8.0])
    assert {0.5, 1.5, 3.0} <= set(t)
    assert 2.0 in t and 4.0 in t and 8.0 in t
    assert 4.1 not in t  # colado em 4.0: mesmo momento
    assert t == sorted(t)


def test_choose_times_limita_a_12():
    cenas = [float(x) for x in range(4, 60, 2)]
    assert len(choose_times(70.0, cenas)) == MAX_FRAMES
    assert len(choose_times(70.0, cenas, max_frames=5)) == 5


def test_choose_times_video_curto_ajusta_a_duracao():
    t = choose_times(2.0, [])
    assert len(t) == 3 and max(t) <= 1.9 and min(t) >= 0


def test_choose_times_nunca_passa_do_fim():
    assert max(choose_times(3.0, [2.99, 3.0])) <= 2.9 + 1e-9


# ------------------------------------------------------------------ com ffmpeg


@pula_sem_ffmpeg
def test_scene_times_acha_as_trocas(tmp_path):
    video = tmp_path / "v.mp4"
    _video(video, ["red", "blue", "green"], 2)
    cenas = scene_times(video)
    assert len(cenas) == 2
    assert cenas[0] == pytest.approx(2.0, abs=0.3)
    assert cenas[1] == pytest.approx(4.0, abs=0.3)


@pula_sem_ffmpeg
def test_make_storyboard_gera_quadros_webp_de_480(tmp_path):
    video = tmp_path / "v.mp4"
    _video(video, ["red", "blue", "green"], 2)  # 6 s, duas trocas de cena
    out = tmp_path / "sb"
    quadros = make_storyboard(video, out, creative_id=1)

    assert 3 <= len(quadros) <= 12
    assert [q.position for q in quadros] == list(range(len(quadros)))
    tempos = [q.time_s for q in quadros]
    assert tempos == sorted(tempos) and len(set(tempos)) == len(tempos)
    assert any(abs(t - 2.0) < 0.4 for t in tempos) and any(abs(t - 4.0) < 0.4 for t in tempos)
    for q in quadros:
        assert q.path == out / f"storyboard-{q.position}.webp"
        with Image.open(q.path) as img:
            assert img.format == "WEBP"
            assert img.size == (q.width, q.height) == (480, 270)
    assert not list(out.glob("*.tmp*"))


@pula_sem_ffmpeg
def test_make_storyboard_cores_dos_quadros_acompanham_as_cenas(tmp_path):
    video = tmp_path / "v.mp4"
    _video(video, ["red", "blue", "green"], 2)
    quadros = make_storyboard(video, tmp_path / "sb", creative_id=1)
    for q in quadros:
        if abs(q.time_s - 2.0) < 0.3 or abs(q.time_s - 4.0) < 0.3:
            continue  # colado na emenda: pode pegar qualquer um dos lados
        with Image.open(q.path) as img:
            r, g, b = img.convert("RGB").getpixel((240, 135))
        esperado = "red" if q.time_s < 2.0 else "blue" if q.time_s < 4.0 else "green"
        dominante = max(("red", r), ("green", g), ("blue", b), key=lambda x: x[1])[0]
        assert dominante == esperado


@pula_sem_ffmpeg
def test_make_storyboard_video_de_3s_tem_pelo_menos_3_quadros(tmp_path):
    video = tmp_path / "v.mp4"
    _video(video, ["red"], 3)
    assert len(make_storyboard(video, tmp_path / "sb", creative_id=1)) >= 3


@pula_sem_ffmpeg
def test_make_storyboard_respeita_max_frames_e_limpa_sobras(tmp_path):
    video = tmp_path / "v.mp4"
    _video(video, ["red", "blue", "green", "yellow", "white"], 2)
    out = tmp_path / "sb"
    assert len(make_storyboard(video, out, 1)) > 4
    assert len(make_storyboard(video, out, 1, max_frames=4)) == 4
    assert len(list(out.glob("storyboard-*.webp"))) == 4  # sobras da primeira rodada sumiram


@pula_sem_ffmpeg
def test_make_storyboard_video_invalido(tmp_path):
    ruim = tmp_path / "v.mp4"
    ruim.write_bytes(b"nao e video")
    with pytest.raises(StoryboardError):
        make_storyboard(ruim, tmp_path / "sb", 1)
