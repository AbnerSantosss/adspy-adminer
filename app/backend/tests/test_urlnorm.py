"""Testes de ingest/urlnorm.py (sem banco, sem internet)."""

import pytest

from adspy.ingest.urlnorm import NormalizedUrl, normalize_url, product_key, slugify


def test_remove_utm_fbclid_e_fragmento():
    n = normalize_url("https://lojax.com.br/products/escova?utm_source=fb&utm_medium=cpc&fbclid=IwAR1#reviews")
    assert n == NormalizedUrl("lojax.com.br", "/products/escova", "lojax.com.br/products/escova")
    assert normalize_url("https://lojax.com.br/?fbclid=abc").url_key == "lojax.com.br/"


def test_www_barra_final_e_caixa():
    n = normalize_url("https://WWW.LojaX.com.br/Products/Escova/")
    assert n.url_key == "lojax.com.br/Products/Escova"
    assert normalize_url("http://www.lojax.com.br").url_key == "lojax.com.br/"
    assert normalize_url("https://lojax.com.br///a//b/").path == "/a/b"


def test_esquema_ausente_assume_https():
    assert normalize_url("lojax.com.br/produto/x?y=1").url_key == "lojax.com.br/produto/x"
    assert normalize_url("//lojax.com.br/a").url_key == "lojax.com.br/a"


def test_vazio():
    assert normalize_url(None).url_key == "/"
    assert normalize_url("").host == ""


def test_product_key_loja():
    pk = product_key("https://lojax.com.br/products/escova/algo?x=1")
    assert pk == "lojax.com.br/products/escova"
    pk2 = product_key("https://www.lojax.com.br/produto/escova-v2/extra")
    assert pk2 == "lojax.com.br/produto/escova-v2"
    assert product_key("https://lojax.com.br/produtos/escova/") == "lojax.com.br/produtos/escova"
    assert product_key("https://lojax.com.br/p/escova/1234?utm=1") == "lojax.com.br/p/escova"
    assert product_key("https://lojax.com.br/colecao/verao") == "lojax.com.br/colecao/verao"
    assert product_key("https://lojax.com.br/") == "lojax.com.br/"
    # /products sem slug não é produto; fica como está
    assert product_key("https://lojax.com.br/products") == "lojax.com.br/products"


@pytest.mark.parametrize(
    "url, esperado",
    [
        ("https://pay.kiwify.com.br/ABC123/extra?x", "pay.kiwify.com.br/ABC123"),
        ("https://pay.hotmart.com/X123?off=1", "pay.hotmart.com/X123"),
        ("https://go.hotmart.com/A1/b", "go.hotmart.com/A1"),
        ("https://pay.cakto.com.br/abc_123/x", "pay.cakto.com.br/abc_123"),
        ("https://go.perfectpay.com.br/PPU1/x", "go.perfectpay.com.br/PPU1"),
        ("https://app.monetizze.com.br/checkout/ABC/x", "app.monetizze.com.br/checkout"),
        ("https://sun.eduzz.com/123/x", "sun.eduzz.com/123"),
        ("https://ev.braip.com/ref?pl=1", "ev.braip.com/ref"),
        ("https://checkout.lojax.com.br/cart/abc/x", "checkout.lojax.com.br/cart"),
        ("https://pay.qualquer.com/ID9/extra", "pay.qualquer.com/ID9"),
        ("https://seguro.lojax.com.br/pedido/1", "seguro.lojax.com.br/pedido"),
        ("https://pay.kiwify.com.br/", "pay.kiwify.com.br/"),
    ],
)
def test_product_key_checkout(url, esperado):
    assert product_key(url) == esperado


def test_product_key_funciona_com_url_ja_normalizada():
    u = "lojax.com.br/products/escova/algo"
    assert product_key(u) == "lojax.com.br/products/escova"
    assert product_key(normalize_url("https://lojax.com.br/products/escova/algo?x=1").url_key) == (
        "lojax.com.br/products/escova"
    )
    assert product_key("pay.kiwify.com.br/ABC123/extra") == "pay.kiwify.com.br/ABC123"


def test_slugify():
    assert slugify("Óculos Dobrável V4X") == "oculos-dobravel-v4x"
    assert slugify("  Frete   grátis!! 50% ") == "frete-gratis-50"
    assert slugify("") == ""
    assert slugify(None) == ""
