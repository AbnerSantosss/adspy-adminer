"""download.py: escolha de URLs no JSON bruto, download em streaming e ffprobe."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import httpx
import pytest

from adspy.collector.parse import iter_fixture, parse_ad
from adspy.media.download import (
    MediaTooLargeError,
    ProbeError,
    download_file,
    pick_card_urls,
    pick_image_urls,
    pick_video_urls,
    probe_video,
)
from adspy.media.paths import asset_relpath, ensure_dir
from adspy.media.thumbs import MediaExpiredError

FIXTURE = Path(__file__).parent / "fixtures" / "ads-br-501.jsonl"
TEM_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
pula_sem_ffmpeg = pytest.mark.skipif(not TEM_FFMPEG, reason="ffmpeg não instalado neste ambiente")


def _cliente(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


# ------------------------------------------------------------------ paths


def test_asset_relpath_e_ensure_dir(tmp_path):
    assert asset_relpath(12345, "video", 0, "mp4") == "345/12345/video-0.mp4"
    assert asset_relpath(7, "storyboard", 3, ".webp") == "7/7/storyboard-3.webp"
    alvo = tmp_path / "a" / "b"
    assert ensure_dir(alvo) == alvo and alvo.is_dir()
    assert ensure_dir(alvo) == alvo  # repetir não falha


# ------------------------------------------------------------------ pick_*


RAW = {
    "snapshot": {
        "videos": [
            {"video_hd_url": "https://v/hd1.mp4", "video_sd_url": "https://v/sd1.mp4",
             "video_preview_image_url": "https://v/p1.jpg"},
            {"video_hd_url": None, "video_sd_url": "https://v/sd2.mp4"},
            {"video_hd_url": "", "video_sd_url": None},
        ],
        "images": [
            {"original_image_url": "https://i/o1.jpg", "resized_image_url": "https://i/r1.jpg"},
            {"original_image_url": None, "resized_image_url": "https://i/r2.jpg"},
            {"original_image_url": None, "resized_image_url": None},
        ],
        "cards": [
            {"original_image_url": "https://c/o1.jpg", "video_hd_url": None},
            {"original_image_url": None, "resized_image_url": None,
             "video_preview_image_url": "https://c/p2.jpg", "video_hd_url": "https://c/v2.mp4"},
        ],
    }
}


def test_pick_video_urls_ordem_e_filtro():
    assert pick_video_urls(RAW) == [
        ("https://v/hd1.mp4", "https://v/sd1.mp4", "https://v/p1.jpg"),
        (None, "https://v/sd2.mp4", None),
        ("https://c/v2.mp4", None, "https://c/p2.jpg"),  # vídeo de cartão vem depois
    ]


def test_pick_image_e_card_urls():
    assert pick_image_urls(RAW) == ["https://i/o1.jpg", "https://i/r2.jpg"]
    assert pick_card_urls(RAW) == ["https://c/o1.jpg", "https://c/p2.jpg"]


@pytest.mark.parametrize("raw", [None, {}, {"snapshot": None}, {"snapshot": {"videos": "x"}}])
def test_pick_tolera_raw_vazio_ou_estranho(raw):
    assert pick_video_urls(raw) == []
    assert pick_image_urls(raw) == []
    assert pick_card_urls(raw) == []


def test_pick_concorda_com_o_parser_nas_fixtures_reais():
    achou_video = achou_imagem = False
    for raw in iter_fixture(FIXTURE):
        rec = parse_ad(raw)
        videos = pick_video_urls(raw)
        if rec.video_hd_url or rec.video_sd_url:
            achou_video = True
            assert (videos[0][0], videos[0][1]) == (rec.video_hd_url, rec.video_sd_url)
        else:
            assert videos == []
        if rec.image_urls:
            achou_imagem = True
            assert pick_image_urls(raw) == rec.image_urls
    assert achou_video and achou_imagem


# ------------------------------------------------------------------ download_file


def test_download_file_grava_em_streaming(tmp_path):
    dados = b"x" * 700_000
    n = download_file("https://cdn/v.mp4", tmp_path / "p" / "v.mp4",
                      client=_cliente(lambda r: httpx.Response(200, content=dados)))
    assert n == len(dados)
    assert (tmp_path / "p" / "v.mp4").read_bytes() == dados
    assert not list((tmp_path / "p").glob("*.tmp"))


@pytest.mark.parametrize("status", [403, 404, 410])
def test_download_file_expirado(tmp_path, status):
    with pytest.raises(MediaExpiredError) as exc:
        download_file("https://cdn/v.mp4", tmp_path / "v.mp4",
                      client=_cliente(lambda r: httpx.Response(status)))
    assert exc.value.status_code == status
    assert not (tmp_path / "v.mp4").exists()


@pytest.mark.parametrize("status", [429, 500, 503])
def test_download_file_erro_do_servidor_e_repetivel(tmp_path, status):
    with pytest.raises(httpx.HTTPStatusError):
        download_file("https://cdn/v.mp4", tmp_path / "v.mp4",
                      client=_cliente(lambda r: httpx.Response(status)))


def test_download_file_acima_do_maximo_nao_deixa_arquivo(tmp_path):
    with pytest.raises(MediaTooLargeError):
        download_file("https://cdn/v.mp4", tmp_path / "v.mp4", max_bytes=1000,
                      client=_cliente(lambda r: httpx.Response(200, content=b"y" * 5000)))
    assert list(tmp_path.iterdir()) == []


def test_download_file_vazio_e_erro(tmp_path):
    with pytest.raises(MediaTooLargeError):
        download_file("https://cdn/v.mp4", tmp_path / "v.mp4",
                      client=_cliente(lambda r: httpx.Response(200, content=b"")))
    assert list(tmp_path.iterdir()) == []


def test_download_file_erro_de_rede_relanca(tmp_path):
    def cai(request):
        raise httpx.ConnectTimeout("sem rede", request=request)

    with pytest.raises(httpx.ConnectTimeout):
        download_file("https://cdn/v.mp4", tmp_path / "v.mp4", client=_cliente(cai))
    assert list(tmp_path.iterdir()) == []


# ------------------------------------------------------------------ probe_video


@pula_sem_ffmpeg
def test_probe_video_le_duracao_e_dimensoes(tmp_path):
    video = tmp_path / "t.mp4"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
         "color=c=red:s=320x240:d=2:r=10", "-pix_fmt", "yuv420p", str(video)],
        check=True,
    )
    duracao, largura, altura = probe_video(video)
    assert (largura, altura) == (320, 240)
    assert duracao == pytest.approx(2.0, abs=0.2)


@pula_sem_ffmpeg
def test_probe_video_arquivo_invalido(tmp_path):
    ruim = tmp_path / "ruim.mp4"
    ruim.write_bytes(b"isto nao e video")
    with pytest.raises(ProbeError):
        probe_video(ruim)


def test_probe_video_sem_ffprobe(monkeypatch, tmp_path):
    def nao_existe(*a, **k):
        raise FileNotFoundError("ffprobe")

    monkeypatch.setattr("adspy.media.download.subprocess.run", nao_existe)
    with pytest.raises(ProbeError):
        probe_video(tmp_path / "x.mp4")
