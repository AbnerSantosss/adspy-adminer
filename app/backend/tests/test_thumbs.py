"""Miniaturas: make_thumb (pura), download_image (transporte falso) e a tarefa fetch_thumb."""

from __future__ import annotations

import io

import httpx
import pytest
from PIL import Image

from adspy.jobs import handlers
from adspy.media import tasks as media_tasks
from adspy.media.tasks import fetch_thumb_asset
from adspy.media.thumbs import (
    InvalidImageError,
    MediaExpiredError,
    download_image,
    make_thumb,
    store_thumb,
    thumb_relpath,
)
from adspy.models import Creative, MediaAsset, Page


def png_bytes(w: int, h: int, mode: str = "RGB", color=(200, 30, 30), fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    Image.new(mode, (w, h), color).save(buf, format=fmt)
    return buf.getvalue()


# ------------------------------------------------------------------ make_thumb


def test_make_thumb_reduz_para_480_e_grava_webp(tmp_path):
    dest = tmp_path / "thumbs" / "7.webp"
    info = make_thumb(png_bytes(1000, 600), dest, media_dir=tmp_path)

    assert (info.width, info.height) == (480, 288)  # proporção mantida
    assert info.path == "thumbs/7.webp"  # relativo ao media_dir
    assert info.bytes == dest.stat().st_size > 0
    with Image.open(dest) as img:
        assert img.format == "WEBP"
        assert img.size == (480, 288)
    assert not list(dest.parent.glob("*.tmp"))  # nada de arquivo temporário sobrando


def test_make_thumb_sem_media_dir_devolve_o_destino(tmp_path):
    dest = tmp_path / "x.webp"
    info = make_thumb(png_bytes(600, 600), dest)
    assert info.path == str(dest)


def test_make_thumb_nao_amplia_imagem_pequena(tmp_path):
    info = make_thumb(png_bytes(120, 80), tmp_path / "p.webp")
    assert (info.width, info.height) == (120, 80)


def test_make_thumb_aceita_alfa_paleta_e_cmyk(tmp_path):
    rgba = png_bytes(800, 400, "RGBA", (10, 20, 30, 128))
    assert make_thumb(rgba, tmp_path / "a.webp").width == 480
    paleta = png_bytes(700, 700, "P", 3)
    assert make_thumb(paleta, tmp_path / "b.webp").width == 480
    cmyk = png_bytes(900, 300, "CMYK", (0, 10, 20, 30), fmt="JPEG")
    info = make_thumb(cmyk, tmp_path / "c.webp")
    assert (info.width, info.height) == (480, 160)


def test_make_thumb_usa_so_o_primeiro_quadro_de_gif_animado(tmp_path):
    quadros = [Image.new("RGB", (900, 500), c) for c in ((255, 0, 0), (0, 255, 0))]
    buf = io.BytesIO()
    quadros[0].save(buf, format="GIF", save_all=True, append_images=quadros[1:])
    info = make_thumb(buf.getvalue(), tmp_path / "g.webp")
    assert info.width == 480


@pytest.mark.parametrize(
    "dados",
    [b"", b"isto nao e uma imagem", b"<html>403</html>", png_bytes(500, 500)[:60]],
    ids=["vazio", "texto", "html", "truncada"],
)
def test_make_thumb_rejeita_o_que_nao_e_imagem(tmp_path, dados):
    dest = tmp_path / "ruim.webp"
    with pytest.raises(InvalidImageError):
        make_thumb(dados, dest)
    assert not dest.exists()


def test_thumb_relpath_e_store_thumb(tmp_path):
    assert thumb_relpath(12) == "thumbs/12.webp"
    assert thumb_relpath(12, 2) == "thumbs/12-2.webp"
    info = store_thumb(png_bytes(960, 960), tmp_path, 12)
    assert info.path == "thumbs/12.webp"
    assert (tmp_path / "thumbs" / "12.webp").is_file()
    assert store_thumb(png_bytes(960, 960), tmp_path, 12, 3).path == "thumbs/12-3.webp"


# ------------------------------------------------------------------ download_image


def _client_falso(monkeypatch, handler):
    """Faz o download_image usar um transporte em memória (nenhuma conexão de rede)."""
    real = httpx.Client

    def fabrica(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real(*args, **kwargs)

    monkeypatch.setattr("adspy.media.thumbs.httpx.Client", fabrica)


def test_download_image_devolve_os_bytes(monkeypatch):
    dados = png_bytes(10, 10)
    _client_falso(monkeypatch, lambda req: httpx.Response(200, content=dados))
    assert download_image("https://cdn.exemplo/a.jpg") == dados


@pytest.mark.parametrize("status", [403, 404, 410])
def test_download_image_link_expirado(monkeypatch, status):
    _client_falso(monkeypatch, lambda req: httpx.Response(status))
    with pytest.raises(MediaExpiredError) as exc:
        download_image("https://cdn.exemplo/a.jpg")
    assert exc.value.status_code == status


@pytest.mark.parametrize("status", [429, 500, 503])
def test_download_image_erro_do_servidor_e_repetivel(monkeypatch, status):
    _client_falso(monkeypatch, lambda req: httpx.Response(status))
    with pytest.raises(httpx.HTTPStatusError):
        download_image("https://cdn.exemplo/a.jpg")


# ------------------------------------------------------------------ fetch_thumb


def _asset(db, source_url="https://cdn.exemplo/t.jpg", status="pending", media_status="none"):
    page = Page(page_id="111", name="Loja Teste")
    db.add(page)
    db.flush()
    creative = Creative(
        creative_key="k1", page_id=page.id, display_format="video", destination="site",
        qualified=True, media_status=media_status,
    )
    db.add(creative)
    db.flush()
    asset = MediaAsset(
        creative_id=creative.id, kind="thumb", position=0, source_url=source_url, status=status
    )
    db.add(asset)
    db.commit()
    return creative, asset


def test_fetch_thumb_grava_arquivo_e_atualiza_banco(db_session, tmp_path):
    creative, asset = _asset(db_session)
    chamadas = []

    def falso(url):
        chamadas.append(url)
        return png_bytes(1200, 900)

    resultado = fetch_thumb_asset(db_session, asset.id, download=falso, media_dir=tmp_path)
    db_session.commit()
    db_session.refresh(asset)
    db_session.refresh(creative)

    assert resultado == "ok"
    assert chamadas == ["https://cdn.exemplo/t.jpg"]
    assert asset.status == "ok"
    assert asset.path == f"thumbs/{creative.id}.webp"
    assert (asset.width, asset.height) == (480, 360)
    assert asset.bytes == (tmp_path / asset.path).stat().st_size
    assert asset.downloaded_at is not None
    assert creative.media_status == "thumb"


def test_fetch_thumb_nao_rebaixa_media_full(db_session, tmp_path):
    creative, asset = _asset(db_session, media_status="full")
    fetch_thumb_asset(db_session, asset.id, download=lambda u: png_bytes(500, 500),
                      media_dir=tmp_path)
    db_session.commit()
    db_session.refresh(creative)
    assert creative.media_status == "full"


def test_fetch_thumb_ja_baixada_nao_baixa_de_novo(db_session, tmp_path):
    creative, asset = _asset(db_session)
    fetch_thumb_asset(db_session, asset.id, download=lambda u: png_bytes(600, 600),
                      media_dir=tmp_path)

    def nao_deve_chamar(url):
        raise AssertionError("não deveria baixar de novo")

    assert fetch_thumb_asset(db_session, asset.id, download=nao_deve_chamar,
                             media_dir=tmp_path) == "ok"


def test_fetch_thumb_link_expirado_marca_expired_sem_relancar(db_session, tmp_path):
    creative, asset = _asset(db_session)

    def expirado(url):
        raise MediaExpiredError(403, url)

    assert fetch_thumb_asset(db_session, asset.id, download=expirado,
                             media_dir=tmp_path) == "expired"
    db_session.commit()
    db_session.refresh(asset)
    db_session.refresh(creative)
    assert asset.status == "expired"
    assert asset.path is None
    assert creative.media_status == "failed"


def test_fetch_thumb_erro_de_rede_marca_failed_e_relanca(db_session, tmp_path):
    creative, asset = _asset(db_session)

    def sem_rede(url):
        raise httpx.ConnectTimeout("sem rede")

    with pytest.raises(httpx.ConnectTimeout):
        fetch_thumb_asset(db_session, asset.id, download=sem_rede, media_dir=tmp_path)
    # o estado 'failed' já foi confirmado (o worker desfaz a sessão ao receber a exceção)
    db_session.rollback()
    db_session.refresh(asset)
    db_session.refresh(creative)
    assert asset.status == "failed"
    assert creative.media_status == "failed"


def test_fetch_thumb_imagem_invalida_marca_failed_sem_relancar(db_session, tmp_path):
    creative, asset = _asset(db_session)
    resultado = fetch_thumb_asset(db_session, asset.id, download=lambda u: b"<html>oops</html>",
                                  media_dir=tmp_path)
    db_session.commit()
    db_session.refresh(asset)
    assert resultado == "failed"
    assert asset.status == "failed"
    assert not (tmp_path / "thumbs").exists()


def test_fetch_thumb_sem_source_url_e_asset_inexistente(db_session, tmp_path):
    _, asset = _asset(db_session, source_url=None)
    assert fetch_thumb_asset(db_session, asset.id, media_dir=tmp_path) == "failed"
    assert fetch_thumb_asset(db_session, 99999, media_dir=tmp_path) == "missing"


def test_handler_fetch_thumb_registrado_usa_o_downloader_injetado(db_session, tmp_path,
                                                                  monkeypatch):
    creative, asset = _asset(db_session)
    monkeypatch.setattr(media_tasks.settings, "media_dir", str(tmp_path))
    media_tasks.set_downloader(lambda url: png_bytes(640, 640))
    try:
        assert handlers.HANDLERS["fetch_thumb"] is media_tasks.fetch_thumb
        handlers.HANDLERS["fetch_thumb"](db_session, {"media_asset_id": asset.id})
    finally:
        media_tasks.set_downloader(None)
    db_session.commit()
    db_session.refresh(asset)
    assert asset.status == "ok"
    assert (tmp_path / asset.path).is_file()
