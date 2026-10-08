"""Captura da página de venda (enrich/render.py): lógica pura e gravação sem navegador, mais
testes com o Chromium de verdade (só rodam onde Playwright e navegador existem: `worker-geral`)."""

import functools
import http.server
import io
import threading
from decimal import Decimal
from pathlib import Path

import pytest
from PIL import Image

from adspy.config import settings
from adspy.enrich import render as rd
from adspy.enrich import signatures as sg
from adspy.enrich import tasks as et
from adspy.enrich.render import (
    Captured,
    RenderError,
    is_cloaker_suspect,
    render_landing_page,
)
from adspy.enrich.signatures import Detected
from adspy.models import Creative, LandingPage, Page, Product
from adspy.seeds.run import seed_tech_signatures

LANDING = Path(__file__).parent / "fixtures" / "landing"
TEXTO_LONGO = "Oferta imperdível de óculos dobrável com frete grátis para todo o Brasil. " * 6


# --------------------------------------------------------------------------- cloaker (puro)


def test_pouco_texto_visivel_e_suspeito():
    assert is_cloaker_suspect("Em breve.", "Loja", ["Óculos dobrável"], Detected(checkout="Yampi"))
    assert is_cloaker_suspect("", None, [], None)
    assert is_cloaker_suspect("x" * 199, "t", [], None)


def test_com_assinatura_de_venda_e_texto_suficiente_nao_e_suspeito():
    d = Detected(store_platform="Shopify")
    assert not is_cloaker_suspect(TEXTO_LONGO, "Nada a ver", ["Massageador cervical"], d)


def test_sem_assinatura_e_titulo_sem_relacao_com_o_anuncio_e_suspeito():
    anuncios = ["Massageador cervical com desconto", "Alivie a dor no pescoço hoje"]
    assert is_cloaker_suspect(TEXTO_LONGO, "Receitas de bolo da vovó", anuncios, Detected())


def test_sem_assinatura_mas_titulo_com_palavra_do_anuncio_nao_e_suspeito():
    anuncios = ["Massageador cervical com desconto"]
    assert not is_cloaker_suspect(TEXTO_LONGO, "Massageador Pro", anuncios, Detected())
    # acento e caixa não atrapalham
    assert not is_cloaker_suspect(TEXTO_LONGO, "CERVICAL", ["cervical"], None)


def test_sem_texto_de_anuncio_so_vale_a_regra_do_texto_curto():
    assert not is_cloaker_suspect(TEXTO_LONGO, "Qualquer", [], Detected())
    assert not is_cloaker_suspect(TEXTO_LONGO, "Qualquer", [None, ""], Detected())


def test_palavras_curtas_e_comuns_nao_contam():
    # só "para"/"com"/"sua" em comum: palavras de ligação são ignoradas
    assert is_cloaker_suspect(TEXTO_LONGO, "Para sua casa", ["Compre para sua família"], Detected())


# --------------------------------------------------------------------------- render sem navegador


def png(w=1560, h=6000) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (20, 120, 200)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def media(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    return tmp_path


@pytest.fixture
def sigs(db_session):
    sg.invalidate_signatures()
    seed_tech_signatures(db_session)
    db_session.commit()
    yield
    sg.invalidate_signatures()


def captura_falsa(html_nome="shopify", texto=TEXTO_LONGO, titulo="Óculos V4X", url=None, **kw):
    html = (LANDING / f"{html_nome}.html").read_text(encoding="utf-8") if html_nome else ""

    def _cap(u: str) -> Captured:
        return Captured(
            png=kw.get("png") or png(),
            html=html,
            visible_text=texto,
            title=titulo,
            final_url=url or u,
        )

    return _cap


def mk_landing(s, **kw) -> LandingPage:
    lp = LandingPage(
        url_key="loja.com/p", first_url="https://loja.com.br/p", domain="loja.com.br", **kw
    )
    s.add(lp)
    s.flush()
    return lp


def test_render_grava_webp_e_completa_vazios(db_session, media, sigs):
    lp = mk_landing(db_session, status="ok", checkout="Yampi")
    res = render_landing_page(
        db_session, lp.id, capture=captura_falsa(url="https://loja-exemplo.com/products/oculos")
    )
    assert res == "ok"
    assert lp.screenshot_path == f"landing/{lp.id}.webp"
    with Image.open(media / lp.screenshot_path) as im:
        assert im.format == "WEBP" and im.width == 780  # 780 px de largura máxima
        assert im.height == 3000  # proporção mantida (1560x6000 -> 780x3000)
    assert lp.checkout == "Yampi"  # o que já existia não muda
    assert lp.store_platform == "Shopify" and lp.pixels["meta"] is True  # vazio foi completado
    assert lp.title == "Óculos V4X" and lp.status == "ok"
    assert lp.text_excerpt.startswith("Oferta imperdível")
    assert lp.cloaker_suspect is False


def test_render_marca_cloaker_quando_pagina_quase_vazia(db_session, media, sigs):
    lp = mk_landing(db_session)
    render_landing_page(
        db_session, lp.id,
        capture=captura_falsa("cloaker", texto="Em breve.", titulo="Site"),
    )
    assert lp.cloaker_suspect is True and lp.screenshot_path


def test_render_marca_cloaker_por_titulo_sem_relacao(db_session, media, sigs):
    lp = mk_landing(db_session)
    pg = Page(page_id="1", name="p")
    db_session.add(pg)
    db_session.flush()
    db_session.add(
        Creative(
            creative_key="c1", page_id=pg.id, landing_page_id=lp.id, display_format="IMAGE",
            destination="landing", body_text="Massageador cervical com desconto hoje",
        )
    )
    db_session.flush()
    render_landing_page(
        db_session, lp.id,
        capture=captura_falsa("sem_assinatura", titulo="Receitas de bolo da vovó"),
    )
    assert lp.cloaker_suspect is True


def test_render_nao_sobrescreve_titulo_nem_preco_existentes_e_completa_produto(
    db_session, media, sigs
):
    lp = mk_landing(db_session, title="Já tinha", price=Decimal("10.00"), currency="BRL")
    sem_preco = Product(product_key="a", domain="loja.com.br", landing_page_id=lp.id)
    db_session.add(sem_preco)
    db_session.flush()
    render_landing_page(db_session, lp.id, capture=captura_falsa())
    assert lp.title == "Já tinha" and lp.price == Decimal("10.00")
    assert sem_preco.price == Decimal("10.00") and sem_preco.title == "Já tinha"


def test_render_completa_preco_vazio_pelo_html_renderizado(db_session, media, sigs):
    lp = mk_landing(db_session)
    render_landing_page(
        db_session, lp.id,
        capture=captura_falsa("shopify", url="https://loja-exemplo.com/products/oculos"),
    )
    assert lp.price == Decimal("197.90") and lp.currency == "BRL"


def test_falha_do_navegador_levanta_e_nao_muda_o_status(db_session, media, sigs):
    lp = mk_landing(db_session, status="ok")

    def quebra(url):
        raise RenderError("O navegador não conseguiu abrir a página: boom")

    with pytest.raises(RenderError):
        render_landing_page(db_session, lp.id, capture=quebra)
    assert lp.status == "ok" and lp.screenshot_path is None
    assert not (media / "landing").exists()


def test_captura_que_nao_e_imagem_levanta(db_session, media, sigs):
    lp = mk_landing(db_session)
    with pytest.raises(RenderError):
        render_landing_page(db_session, lp.id, capture=captura_falsa(png=b"nao e png"))
    assert lp.screenshot_path is None


def test_render_pagina_inexistente(db_session):
    assert render_landing_page(db_session, 12345) == "missing"


def test_png_muito_alto_e_cortado_em_16000(tmp_path):
    destino = tmp_path / "landing" / "1.webp"
    rel = rd.png_to_webp(png(780, 20000), destino, media_dir=tmp_path)
    assert rel == "landing/1.webp"
    with Image.open(destino) as im:
        assert im.width == 780 and im.height == 16000


def test_handler_render_landing_usa_render_landing_page(db_session, monkeypatch):
    chamadas = []
    monkeypatch.setattr(
        rd, "render_landing_page", lambda s, i, **kw: chamadas.append(i) or "ok"
    )
    et.render_landing(db_session, {"landing_page_id": 7})
    assert chamadas == [7]


def test_handler_render_landing_propaga_erro_do_navegador(db_session, media, sigs, monkeypatch):
    lp = mk_landing(db_session, status="ok")
    monkeypatch.setattr(
        rd, "capture_page", lambda url: (_ for _ in ()).throw(RenderError("sem Chromium"))
    )
    with pytest.raises(RenderError):
        et.render_landing(db_session, {"landing_page_id": lp.id})
    assert lp.status == "ok"


# --------------------------------------------------------------------------- Chromium de verdade


def _chromium_disponivel() -> bool:
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            return Path(pw.chromium.executable_path).exists()
    except Exception:
        return False


@pytest.fixture
def servidor_local():
    pasta = str(LANDING)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=pasta)
    handler.log_message = lambda *a, **k: None  # type: ignore[attr-defined]
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


@pytest.mark.skipif(not _chromium_disponivel(), reason="Playwright/Chromium não instalados aqui")
def test_chromium_real_captura_a_fixture(db_session, media, sigs, servidor_local):
    lp = LandingPage(
        url_key="local/vturb", first_url=f"{servidor_local}/vturb_meta.html",
        domain="127.0.0.1", status="ok",
    )
    db_session.add(lp)
    db_session.flush()

    assert render_landing_page(db_session, lp.id) == "ok"

    arquivo = media / "landing" / f"{lp.id}.webp"
    assert lp.screenshot_path == f"landing/{lp.id}.webp" and arquivo.exists()
    with Image.open(arquivo) as im:
        assert im.format == "WEBP" and im.width <= 780 and im.height > 100
    assert lp.vsl_player == "VTurb" and lp.pixels["meta"] is True
    assert lp.text_excerpt
    assert isinstance(lp.cloaker_suspect, bool)  # a suspeita foi avaliada


@pytest.mark.skipif(not _chromium_disponivel(), reason="Playwright/Chromium não instalados aqui")
def test_chromium_real_pagina_quase_vazia_e_cloaker(db_session, media, sigs, servidor_local):
    lp = LandingPage(
        url_key="local/cloaker", first_url=f"{servidor_local}/cloaker.html",
        domain="127.0.0.1",
    )
    db_session.add(lp)
    db_session.flush()
    render_landing_page(db_session, lp.id)
    assert lp.cloaker_suspect is True and lp.screenshot_path


@pytest.mark.skipif(not _chromium_disponivel(), reason="Playwright/Chromium não instalados aqui")
def test_chromium_real_porta_fechada_levanta_render_error(db_session, media, sigs):
    lp = LandingPage(
        url_key="x", first_url="http://127.0.0.1:9/nada", domain="127.0.0.1", status="ok"
    )
    db_session.add(lp)
    db_session.flush()
    with pytest.raises(RenderError):
        render_landing_page(db_session, lp.id)
    assert lp.status == "ok"
