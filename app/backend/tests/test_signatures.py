"""Detecção por assinaturas (enrich/signatures.py) com HTML de exemplo, sem internet."""

from pathlib import Path

import pytest

from adspy.enrich import signatures as sg
from adspy.enrich.signatures import Detected, Signature, detect, load_signatures
from adspy.models import TechSignature
from adspy.seeds.run import seed_tech_signatures

LANDING = Path(__file__).parent / "fixtures" / "landing"


def html(nome: str) -> str:
    return (LANDING / f"{nome}.html").read_text(encoding="utf-8")


@pytest.fixture
def sigs(db_session):
    sg.invalidate_signatures()
    seed_tech_signatures(db_session)
    db_session.commit()
    yield load_signatures(db_session)
    sg.invalidate_signatures()


# (fixture, URL final, checkout, info_platform, store_platform, vsl_player)
CASOS = [
    ("shopify", "https://loja-exemplo.com/products/oculos", None, None, "Shopify", None),
    ("kiwify", "https://pay.kiwify.com.br/AbC123x", None, "Kiwify", None, None),
    ("hotmart", "https://pay.hotmart.com/K12345678Z", None, "Hotmart", None, None),
    ("cartpanda", "https://loja.com.br/produto/massageador", "CartPanda", None, None, None),
    ("yampi", "https://skin.com.br/kit", "Yampi", None, None, None),
    ("woocommerce", "https://store-example.com/product/posture/", None, None, "WooCommerce", None),
    (
        "nuvemshop",
        "https://faja.mitiendanube.com/productos/faja",
        None,
        None,
        "Nuvemshop/Tiendanube",
        None,
    ),
    ("vturb_meta", "https://sono.com.br/vsl", None, None, None, "VTurb"),
    ("cloaker", "https://x.com.br/", None, None, None, None),
    ("sem_assinatura", "https://receitas.com.br/bolo", None, None, None, None),
]


@pytest.mark.parametrize("nome,url,checkout,info,loja,player", CASOS)
def test_plataformas_principais_reconhecidas(sigs, nome, url, checkout, info, loja, player):
    d = detect(html(nome), url, sigs)
    assert (d.checkout, d.info_platform, d.store_platform, d.vsl_player) == (
        checkout,
        info,
        loja,
        player,
    )


def test_pixels_vem_do_html(sigs):
    d = detect(html("vturb_meta"), "https://sono.com.br/vsl", sigs)
    assert d.pixels == {"meta": True, "tiktok": False, "google": False}
    assert detect(html("sem_assinatura"), None, sigs).pixels["meta"] is False


def test_url_final_casa_com_match_in_url(sigs):
    # HTML vazio: só a URL final entrega a plataforma
    d = detect("", "https://pay.kiwify.com.br/xyz", sigs)
    assert d.info_platform == "Kiwify"
    d = detect("", "https://loja.myshopify.com/products/a", sigs)
    assert d.store_platform == "Shopify"
    assert detect("", "https://exemplo.com/", sigs).has_sales_funnel is False


def test_padrao_html_nao_casa_na_url_e_vice_versa():
    lista = [
        Signature("A", "checkout", "marca-a", "html"),
        Signature("B", "checkout", "marca-b", "url"),
    ]
    assert detect("<p>marca-b</p>", "https://x.com/", lista).checkout is None
    assert detect("<p>x</p>", "https://x.com/marca-a", lista).checkout is None
    assert detect("<p>marca-a</p>", "https://x.com/", lista).checkout == "A"
    assert detect("<p>x</p>", "https://x.com/marca-b", lista).checkout == "B"


def test_sem_diferenciar_maiusculas():
    lista = [
        Signature("Meta", "pixel", "fbq(", "html"),
        Signature("Shopify", "store_platform", "cdn.shopify.com", "html"),
    ]
    d = detect("<script src='https://CDN.Shopify.COM/x.js'></script> FBQ('init')", None, lista)
    assert d.store_platform == "Shopify" and d.pixels == {"meta": True}


def test_primeira_assinatura_da_categoria_vence_na_ordem_da_tabela():
    lista = [
        Signature("Primeira", "vsl_player", "player-a", "html"),
        Signature("Segunda", "vsl_player", "player-b", "html"),
    ]
    assert detect("player-b player-a", None, lista).vsl_player == "Primeira"
    assert detect("player-b", None, lista).vsl_player == "Segunda"


def test_categorias_sao_independentes():
    lista = [
        Signature("Kiwify", "info_platform", "kiwify", "html"),
        Signature("Yampi", "checkout", "yampi", "html"),
    ]
    d = detect("kiwify yampi", None, lista)
    assert d.info_platform == "Kiwify" and d.checkout == "Yampi"


def test_merge_missing_so_completa_vazios():
    a = Detected(checkout="Yampi", pixels={"meta": True, "google": False})
    b = Detected(
        checkout="CartPanda", store_platform="Shopify", pixels={"meta": False, "google": True}
    )
    a.merge_missing(b)
    assert a.checkout == "Yampi" and a.store_platform == "Shopify"
    assert a.pixels == {"meta": True, "google": True}


def test_load_signatures_ordem_ativas_e_invalidacao(db_session):
    sg.invalidate_signatures()
    db_session.add_all(
        [
            TechSignature(name="Um", category="checkout", pattern="AAA", match_in="html"),
            TechSignature(name="Dois", category="checkout", pattern="bbb", match_in="url"),
            TechSignature(
                name="Off", category="checkout", pattern="ccc", match_in="html", active=False
            ),
        ]
    )
    db_session.commit()
    lista = load_signatures(db_session)
    assert [s.name for s in lista] == ["Um", "Dois"]
    assert lista[0].pattern == "aaa" and lista[1].match_in == "url"

    # mudança na tabela (nova linha) invalida o cache sozinho
    db_session.add(TechSignature(name="Tres", category="checkout", pattern="ddd"))
    db_session.commit()
    assert [s.name for s in load_signatures(db_session)] == ["Um", "Dois", "Tres"]
    sg.invalidate_signatures()
