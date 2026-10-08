"""Leitura da página de venda: download simulado, extração de preço/título e Shopify."""

from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from adspy.enrich import landing as ld
from adspy.enrich import shopify

LANDING = Path(__file__).parent / "fixtures" / "landing"


def html(nome: str) -> str:
    return (LANDING / f"{nome}.html").read_text(encoding="utf-8")


# --------------------------------------------------------------------------- download


def cliente(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def test_fetch_segue_redirecionamento_e_manda_agente_de_celular():
    vistos = []

    def handler(req: httpx.Request) -> httpx.Response:
        vistos.append(req)
        if req.url.path == "/anuncio":
            return httpx.Response(302, headers={"location": "https://loja.com.br/products/x?a=1"})
        return httpx.Response(
            200,
            text="<html><title>Oi</title></html>",
            headers={"content-type": "text/html; charset=utf-8"},
        )

    r = ld.fetch_landing("https://trk.com/anuncio?utm_source=fb", client=cliente(handler))
    assert r.error is None and r.status_code == 200
    assert r.final_url == "https://loja.com.br/products/x?a=1"
    assert "<title>Oi</title>" in r.html
    ua = vistos[0].headers["user-agent"]
    assert "Mobile" in ua and "Android" in ua


def test_fetch_para_de_ler_em_2_mb():
    grande = b"<html>" + b"a" * (5 * 1024 * 1024)
    r = ld.fetch_landing(
        "https://x.com/", client=cliente(lambda req: httpx.Response(200, content=grande))
    )
    assert r.truncated is True and len(r.html) <= ld.MAX_HTML_BYTES


def test_fetch_erro_de_rede_vira_mensagem_em_portugues():
    def cai(req):
        raise httpx.ConnectError("sem rota")

    r = ld.fetch_landing("https://x.com/", client=cliente(cai))
    assert r.status_code is None and r.html == "" and "rede" in r.error.lower()

    def lento(req):
        raise httpx.ReadTimeout("devagar")

    assert "Tempo esgotado" in ld.fetch_landing("https://x.com/", client=cliente(lento)).error


def test_fetch_devolve_status_de_erro_sem_levantar():
    r = ld.fetch_landing(
        "https://x.com/", client=cliente(lambda req: httpx.Response(404, text="nada"))
    )
    assert r.status_code == 404 and r.error is None


def test_fetch_decodifica_latin1_pelo_meta():
    corpo = '<html><head><meta charset="iso-8859-1"><title>Promoção</title></head></html>'
    r = ld.fetch_landing(
        "https://x.com/",
        client=cliente(lambda req: httpx.Response(200, content=corpo.encode("latin-1"))),
    )
    assert "Promoção" in r.html


# --------------------------------------------------------------------------- preço


@pytest.mark.parametrize(
    "texto,esperado",
    [
        ("29,90", "29.90"),
        ("1.299,90", "1299.90"),
        ("1299.90", "1299.90"),
        ("R$ 97", "97.00"),
        ("1.497", "1497.00"),
        ("1,299.50", "1299.50"),
        ("49.9", "49.90"),
        (59.9, "59.90"),
        ("0", None),
        ("", None),
        ("abc", None),
        (None, None),
        ("-5", None),
    ],
)
def test_parse_price_number(texto, esperado):
    assert ld.parse_price_number(texto) == (Decimal(esperado) if esperado else None)


@pytest.mark.parametrize(
    "texto,url,preco,moeda",
    [
        ("Por R$ 1.497,00 à vista", None, "1497.00", "BRL"),
        ("Só US$ 59.90 hoje", None, "59.90", "USD"),
        ("Precio MX$ 499,00", None, "499.00", "MXN"),
        ("Precio MXN 499", None, "499.00", "MXN"),
        ("Apenas $ 499.00", "https://faja.com.mx/p", "499.00", "MXN"),
        ("Only $19.99 today", "https://store.com/", "19.99", "USD"),
        ("De R$ 0,00 por R$ 29,90", None, "29.90", "BRL"),
        ("sem preço nenhum", None, None, None),
    ],
)
def test_price_from_text(texto, url, preco, moeda):
    p, m = ld.price_from_text(texto, url)
    assert (p, m) == (Decimal(preco) if preco else None, moeda)


# --------------------------------------------------------------------------- extração


def test_extract_shopify_json_ld_e_og():
    e = ld.extract(html("shopify"), "https://loja-exemplo.com/products/oculos")
    assert e.title == "Óculos Dobrável V4X"
    assert e.price == Decimal("197.90") and e.currency == "BRL"
    assert e.image_url and e.image_url.startswith("https://cdn.shopify.com/")
    assert "fbq" not in e.text_excerpt
    assert 0 < len(e.text_excerpt) <= 6000


def test_extract_og_price_com_imagem_relativa():
    e = ld.extract(html("cartpanda"), "https://loja.com.br/produto/massageador")
    assert e.price == Decimal("149.90") and e.currency == "BRL"
    assert e.image_url and e.image_url.startswith("https://loja.com.br/")


def test_extract_preco_por_texto_e_titulo():
    e = ld.extract(html("hotmart"), "https://pay.hotmart.com/K1")
    assert e.price == Decimal("97.00") and e.currency == "BRL" and e.title
    e = ld.extract(html("kiwify"), "https://pay.kiwify.com.br/AbC")
    assert e.price == Decimal("1497.00")
    e = ld.extract(html("yampi"), "https://skin.com.br/kit")
    assert e.price == Decimal("249.90")  # primeira ocorrência (o "De R$")


def test_extract_aggregate_offer_dentro_de_graph():
    e = ld.extract(html("woocommerce"), "https://store-example.com/product/posture/")
    assert e.price == Decimal("59.90") and e.currency == "USD"


def test_extract_moeda_pelo_dominio_quando_so_tem_cifrao():
    e = ld.extract(html("nuvemshop"), "https://faja.mitiendanube.com/productos/faja")
    assert e.price == Decimal("499.00") and e.currency == "USD"  # domínio .com: dólar
    e = ld.extract(html("nuvemshop"), "https://faja.com.mx/productos/faja")
    assert e.price == Decimal("499.00") and e.currency == "MXN"


def test_extract_sem_preco_fica_nulo_e_pagina_vazia_nao_quebra():
    e = ld.extract(html("sem_assinatura"), "https://receitas.com.br/bolo")
    assert e.price is None and e.currency is None and e.image_url is None
    assert e.title
    assert ld.extract("", "https://x.com/") == ld.Extracted()
    assert ld.extract(None) == ld.Extracted()


def test_extract_cloaker_tem_pouco_texto():
    e = ld.extract(html("cloaker"), "https://x.com.br/")
    assert len(e.text_excerpt) < 200


def test_extract_json_ld_invalido_e_oferta_em_lista():
    h = """<html><head><script type="application/ld+json">{quebrado</script>
    <script type="application/ld+json">[{"@type":["Thing","Product"],"image":"/i.png",
    "offers":[{"price":"0"},{"@type":"Offer","price":"1.299,90","priceCurrency":"brl"}]}]</script>
    </head><body><p>texto</p></body></html>"""
    e = ld.extract(h, "https://x.com.br/p")
    assert e.price == Decimal("1299.90") and e.currency == "BRL"
    assert e.image_url == "https://x.com.br/i.png"


# --------------------------------------------------------------------------- Shopify


def test_shopify_urls():
    assert shopify.is_shopify_product_url("https://loja.com/products/oculos-v4x?utm_source=fb")
    assert shopify.is_shopify_product_url("https://loja.com/pt-br/products/oculos-v4x")
    assert shopify.is_shopify_product_url("https://loja.com/products/oculos.json")
    assert not shopify.is_shopify_product_url("https://loja.com/collections/todos")
    assert not shopify.is_shopify_product_url("https://loja.com/")
    assert not shopify.is_shopify_product_url(None)
    assert shopify.product_json_url("https://loja.com/products/oculos-v4x?utm=1#x") == (
        "https://loja.com/products/oculos-v4x.json"
    )
    assert shopify.product_json_url("https://loja.com/pt-br/products/a/") == (
        "https://loja.com/pt-br/products/a.json"
    )
    assert shopify.product_json_url("https://loja.com/") is None


def test_shopify_parse_product_json():
    dados = {
        "product": {
            "title": " Óculos V4X ",
            "image": {"src": "https://cdn.shopify.com/a.jpg"},
            "variants": [{"price": "249.90"}, {"price": "197.90"}, {"price": "0.00"}],
        }
    }
    assert shopify.parse_product_json(dados) == (
        "Óculos V4X",
        Decimal("197.90"),
        None,
        "https://cdn.shopify.com/a.jpg",
    )
    com_lista = {"product": {"title": "A", "images": [{"src": "https://x/1.jpg"}], "variants": []}}
    assert shopify.parse_product_json(com_lista) == ("A", None, None, "https://x/1.jpg")
    assert shopify.parse_product_json(None) == (None, None, None, None)
    assert shopify.parse_product_json({"product": "x"}) == (None, None, None, None)


def test_shopify_fetch_product_json_com_transporte_falso():
    def ok(req):
        assert req.url.path == "/products/oculos.json"
        return httpx.Response(200, json={"product": {"title": "A"}})

    assert shopify.fetch_product_json("https://l.com/products/oculos?x=1", client=cliente(ok)) == {
        "product": {"title": "A"}
    }
    assert (
        shopify.fetch_product_json(
            "https://l.com/products/oculos", client=cliente(lambda r: httpx.Response(404))
        )
        is None
    )
    assert shopify.fetch_product_json("https://l.com/", client=cliente(ok)) is None
