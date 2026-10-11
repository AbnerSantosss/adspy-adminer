"""`/media` serve arquivos com suporte a Range (o player de vídeo precisa de 206)."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from adspy.api.main import mount_media

CONTEUDO = bytes(range(256)) * 4  # 1024 bytes, cada posição reconhecível


@pytest.fixture
def cliente(tmp_path):
    pasta = tmp_path / "media"
    (pasta / "7" / "7").mkdir(parents=True)
    (pasta / "7" / "7" / "video-0.mp4").write_bytes(CONTEUDO)
    (tmp_path / "segredo.txt").write_text("fora do media_dir")
    app = FastAPI()
    assert mount_media(app, pasta) is True
    return TestClient(app)


URL = "/media/7/7/video-0.mp4"


def test_arquivo_inteiro_anuncia_accept_ranges(cliente):
    r = cliente.get(URL)
    assert r.status_code == 200
    assert r.content == CONTEUDO
    assert r.headers["accept-ranges"] == "bytes"
    assert r.headers["content-type"] == "video/mp4"
    assert int(r.headers["content-length"]) == len(CONTEUDO)


def test_range_com_inicio_e_fim_devolve_206(cliente):
    r = cliente.get(URL, headers={"Range": "bytes=0-99"})
    assert r.status_code == 206
    assert r.content == CONTEUDO[:100]
    assert r.headers["content-range"] == f"bytes 0-99/{len(CONTEUDO)}"
    assert int(r.headers["content-length"]) == 100
    assert r.headers["accept-ranges"] == "bytes"


def test_range_aberto_vai_ate_o_fim(cliente):
    r = cliente.get(URL, headers={"Range": "bytes=1000-"})
    assert r.status_code == 206
    assert r.content == CONTEUDO[1000:]
    assert r.headers["content-range"] == f"bytes 1000-1023/{len(CONTEUDO)}"


def test_range_de_sufixo_pega_os_ultimos_bytes(cliente):
    r = cliente.get(URL, headers={"Range": "bytes=-24"})
    assert r.status_code == 206
    assert r.content == CONTEUDO[-24:]
    assert r.headers["content-range"] == f"bytes 1000-1023/{len(CONTEUDO)}"


def test_range_fora_do_arquivo_devolve_416(cliente):
    r = cliente.get(URL, headers={"Range": "bytes=5000-6000"})
    assert r.status_code == 416
    assert r.headers["content-range"] == f"bytes */{len(CONTEUDO)}"


def test_head_nao_traz_corpo_mas_traz_tamanho(cliente):
    r = cliente.head(URL)
    assert r.status_code == 200
    assert r.content == b""
    assert int(r.headers["content-length"]) == len(CONTEUDO)
    assert r.headers["accept-ranges"] == "bytes"


def test_arquivo_inexistente_e_404(cliente):
    assert cliente.get("/media/7/7/nao-existe.mp4").status_code == 404


@pytest.mark.parametrize(
    "caminho", ["/media/../segredo.txt", "/media/%2e%2e/segredo.txt", "/media/7/../../segredo.txt"]
)
def test_nao_sai_do_media_dir(cliente, caminho):
    r = cliente.get(caminho)
    assert r.status_code in (400, 404)
    assert "fora do media_dir" not in r.text


def test_mount_media_sem_pasta_nao_monta(tmp_path):
    app = FastAPI()
    assert mount_media(app, tmp_path / "nao-existe") is False
    assert TestClient(app).get("/media/x").status_code == 404


def test_midia_sai_com_cache_longo(cliente):
    esperado = "public, max-age=2592000, immutable"
    assert cliente.get(URL).headers["cache-control"] == esperado
    assert cliente.head(URL).headers["cache-control"] == esperado
    assert cliente.get(URL, headers={"Range": "bytes=0-99"}).headers["cache-control"] == esperado
    etag = cliente.get(URL).headers["etag"]
    r = cliente.get(URL, headers={"If-None-Match": etag})
    assert r.status_code == 304
    assert r.headers["cache-control"] == esperado
    assert "cache-control" not in cliente.get("/media/7/7/nao-existe.mp4").headers
