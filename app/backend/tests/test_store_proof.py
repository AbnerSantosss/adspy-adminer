"""Prova de loja (plano v6, E5): catálogo Shopify diário e lista Tranco."""

from __future__ import annotations

import io
import zipfile
from datetime import date, timedelta
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import select

from adspy.enrich import shopify, store_proof
from adspy.jobs import scheduler
from adspy.models import Job, LandingPage, Product, StoreCatalogItem, StoreSnapshot

DIA = date(2026, 11, 20)


def prod(handle, preco="99.90", variacoes=((1, True),), pid=None):
    return {
        "id": pid or abs(hash(handle)) % 10**9,
        "handle": handle,
        "title": handle.replace("-", " ").title(),
        "published_at": "2026-11-01T10:00:00-03:00",
        "variants": [{"id": v, "price": preco, "available": ok} for v, ok in variacoes],
    }


def cliente(paginas: dict[int, object] | None = None, status: int = 200) -> httpx.Client:
    """Cliente falso: devolve `{"products": [...]}` por página, ou o status pedido."""
    paginas = paginas or {}

    def responder(req: httpx.Request) -> httpx.Response:
        if status != 200:
            return httpx.Response(status)
        pagina = int(req.url.params.get("page", "1"))
        return httpx.Response(200, json={"products": paginas.get(pagina, [])})

    return httpx.Client(transport=httpx.MockTransport(responder))


def mk_loja(s, dominio="loja.com", plataforma="Shopify", oportunidade=70.0, ruido=False):
    lp = LandingPage(
        url_key=f"k-{dominio}", first_url=f"https://{dominio}/products/x", domain=dominio,
        store_platform=plataforma,
    )
    s.add(lp)
    s.flush()
    s.add(
        Product(
            product_key=f"{dominio}/x", domain=dominio, landing_page_id=lp.id,
            opportunity=oportunidade, is_noise=ruido,
        )
    )
    s.flush()
    return lp


# --------------------------------------------------------------------------- leitura


def test_parse_catalog_product_menor_preco_e_estoque():
    p = shopify.parse_catalog_product(
        {
            "id": 7, "handle": "kit-a", "title": " Kit A ", "published_at": "2026-11-02T00:00:00Z",
            "variants": [
                {"id": 1, "price": "120.00", "available": False},
                {"id": 2, "price": "89,90", "available": True},
            ],
        }
    )
    assert p["handle"] == "kit-a" and p["title"] == "Kit A" and p["shopify_id"] == 7
    assert p["price"] == Decimal("89.90")
    assert p["available"] is True
    assert p["variants"] == {"1": False, "2": True}
    assert p["published_at"] == date(2026, 11, 2)
    assert shopify.parse_catalog_product({"title": "sem handle"}) is None


def test_fetch_catalog_le_varias_paginas_e_para_na_ultima():
    cheia = [prod(f"p{i}") for i in range(shopify.CATALOG_PAGE_SIZE)]
    with cliente({1: cheia, 2: [prod("ultimo")]}) as cli:
        produtos, truncado = shopify.fetch_catalog("loja.com", client=cli, pause_s=0)
    assert len(produtos) == shopify.CATALOG_PAGE_SIZE + 1 and truncado is False


def test_fetch_catalog_marca_parcial_no_limite_de_paginas():
    cheia = [prod(f"p{i}") for i in range(shopify.CATALOG_PAGE_SIZE)]
    with cliente({1: cheia, 2: cheia}) as cli:
        produtos, truncado = shopify.fetch_catalog("loja.com", client=cli, max_pages=1, pause_s=0)
    assert len(produtos) == shopify.CATALOG_PAGE_SIZE and truncado is True


@pytest.mark.parametrize(
    ("status", "trecho"), [(404, "desligado"), (403, "bloqueou"), (429, "limitou"), (500, "500")]
)
def test_fetch_catalog_falha_com_motivo(status, trecho):
    with cliente(status=status) as cli, pytest.raises(shopify.CatalogError, match=trecho):
        shopify.fetch_catalog("loja.com", client=cli, pause_s=0)


def test_fetch_catalog_pagina_que_nao_e_shopify():
    def responder(req):
        return httpx.Response(200, text="<html>loja com senha</html>")

    with httpx.Client(transport=httpx.MockTransport(responder)) as cli:
        with pytest.raises(shopify.CatalogError, match="Shopify"):
            shopify.fetch_catalog("loja.com", client=cli, pause_s=0)


# --------------------------------------------------------------------------- comparação diária


def _itens(s, dominio="loja.com"):
    return {
        i.handle: i
        for i in s.execute(
            select(StoreCatalogItem).where(StoreCatalogItem.domain == dominio)
        ).scalars()
    }


def test_primeira_leitura_vira_base_e_nao_conta_novo(db_session):
    s = db_session
    with cliente({1: [prod("a"), prod("b")]}) as cli:
        r = store_proof.sync_catalog(s, "loja.com", DIA, client=cli)
    s.commit()
    assert r["new_count"] == 0 and r["products_count"] == 2
    assert all(i.baseline and i.first_seen == DIA for i in _itens(s).values())


def test_segundo_dia_marca_novo_preco_volta_e_esgota(db_session):
    s = db_session
    ontem = [
        prod("a", "100.00"),
        prod("b", variacoes=((10, False), (11, True))),
        prod("c", variacoes=((20, True),)),
    ]
    with cliente({1: ontem}) as cli:
        store_proof.sync_catalog(s, "loja.com", DIA, client=cli)
    s.commit()

    hoje = [
        prod("a", "79.90"),  # preço mudou
        prod("b", variacoes=((10, True), (11, True))),  # variação voltou
        prod("c", variacoes=((20, False),)),  # esgotou
        prod("d"),  # novo
    ]
    amanha = DIA + timedelta(days=1)
    with cliente({1: hoje}) as cli:
        r = store_proof.sync_catalog(s, "loja.com", amanha, client=cli)
    s.commit()

    assert (r["new_count"], r["price_changes"], r["restocks"], r["sold_outs"]) == (1, 1, 1, 1)
    it = _itens(s)
    assert it["a"].prev_price == Decimal("100.00") and it["a"].price == Decimal("79.90")
    assert it["a"].price_changed_at == amanha
    assert it["b"].restocked_at == amanha and it["c"].sold_out_at == amanha
    assert it["d"].baseline is False and it["d"].first_seen == amanha
    assert all(i.last_seen == amanha for i in it.values())

    # ler de novo no mesmo dia não conta os movimentos outra vez
    with cliente({1: hoje}) as cli:
        r2 = store_proof.sync_catalog(s, "loja.com", amanha, client=cli)
    s.commit()
    assert (r2["new_count"], r2["price_changes"], r2["restocks"]) == (0, 0, 0)
    fotos = s.execute(select(StoreSnapshot).where(StoreSnapshot.day == amanha)).scalars().all()
    assert len(fotos) == 1  # uma foto por loja por dia


def test_falha_grava_o_motivo_e_nao_mexe_nos_itens(db_session):
    s = db_session
    with cliente({1: [prod("a")]}) as cli:
        store_proof.sync_catalog(s, "loja.com", DIA, client=cli)
    s.commit()
    amanha = DIA + timedelta(days=1)
    with cliente(status=404) as cli:
        r = store_proof.sync_catalog(s, "loja.com", amanha, client=cli)
    s.commit()
    assert r["catalog_ok"] is False and "404" in r["catalog_error"]
    assert _itens(s)["a"].last_seen == DIA


# --------------------------------------------------------------------------- lojas e fila


def test_catalog_domains_so_shopify_com_nota_e_sem_ruido(db_session):
    s = db_session
    mk_loja(s, "boa.com", oportunidade=80)
    mk_loja(s, "media.com", oportunidade=40)
    mk_loja(s, "outra.com", plataforma="WooCommerce")
    mk_loja(s, "ruido.com", ruido=True)
    mk_loja(s, "semnota.com", oportunidade=None)
    s.commit()
    assert store_proof.catalog_domains(s) == ["boa.com", "media.com"]


def test_enfileira_lotes_na_fila_enrich_sem_repetir(db_session, monkeypatch):
    s = db_session
    monkeypatch.setattr(store_proof, "BATCH_SIZE", 2)
    for i in range(5):
        mk_loja(s, f"loja{i}.com")
    s.commit()
    assert store_proof.enqueue_catalog_batches(s, DIA) == 3
    s.commit()
    assert store_proof.enqueue_catalog_batches(s, DIA) == 0  # mesmo dia: dedupe
    jobs = s.execute(select(Job).where(Job.kind == "store_catalog_batch")).scalars().all()
    assert {j.queue for j in jobs} == {"enrich"}
    assert {j.priority for j in jobs} == {store_proof.PRIORITY_STORE}
    assert sum(len(j.payload["domains"]) for j in jobs) == 5


def test_lote_segue_quando_uma_loja_falha(db_session, monkeypatch):
    s = db_session

    def falso(dominio, *, client=None):
        if dominio == "ruim.com":
            raise RuntimeError("quebrou")
        return [shopify.parse_catalog_product(prod("a"))], False

    monkeypatch.setattr(store_proof, "fetch_catalog", falso)
    store_proof.store_catalog_batch(
        s, {"day": DIA.isoformat(), "domains": ["ruim.com", "boa.com"]}
    )
    assert set(_itens(s, "boa.com")) == {"a"}


# --------------------------------------------------------------------------- Tranco


def tranco_zip(linhas: list[tuple[int, str]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("top-1m.csv", "\n".join(f"{r},{d}" for r, d in linhas))
    return buf.getvalue()


def test_tranco_grava_posicao_dos_dominios_conhecidos(db_session):
    s = db_session
    mk_loja(s, "loja.com")
    mk_loja(s, "shop.marca.com.br")
    mk_loja(s, "pequena.com")
    s.commit()
    conteudo = tranco_zip([(1, "google.com"), (5321, "loja.com"), (90210, "marca.com.br")])

    def responder(req):
        return httpx.Response(200, content=conteudo)

    with httpx.Client(transport=httpx.MockTransport(responder)) as cli:
        n = store_proof.sync_tranco(s, DIA, client=cli)
    s.commit()
    assert n == 2
    ranks = {
        f.domain: f.tranco_rank for f in s.execute(select(StoreSnapshot)).scalars()
    }
    assert ranks == {"loja.com": 5321, "shop.marca.com.br": 90210}
    assert scheduler.get_setting(s, store_proof.TRANCO_LAST_DAY_KEY) == DIA.isoformat()


def test_loja_em_subdominio_de_plataforma_usa_o_endereco_exato(db_session):
    s = db_session
    lp = LandingPage(
        url_key="k-sub", first_url="https://www.minha-loja.myshopify.com/products/x",
        domain="myshopify.com", store_platform="Shopify",
    )
    s.add(lp)
    s.flush()
    s.add(Product(product_key="sub/x", domain="myshopify.com", landing_page_id=lp.id,
                  opportunity=60.0))
    s.commit()
    assert store_proof.catalog_domains(s) == ["minha-loja.myshopify.com"]
    # a posição da Shopify na lista não é da loja
    n = store_proof.apply_tranco(s, DIA, {"myshopify.com": 900}, store_proof.tracked_domains(s))
    assert n == 0
    assert store_proof._tranco_key("loja.amazon.com.br") is None
    assert store_proof._tranco_key("shop.marca.com.br") == "marca.com.br"


def test_parse_tranco_sem_csv_falha():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("leia.txt", "nada")
    with pytest.raises(ValueError):
        store_proof.parse_tranco(buf.getvalue(), {"loja.com"})


# --------------------------------------------------------------------------- resumo e rota


def test_resumo_e_rota(db_session, client):
    s = db_session
    mk_loja(s, "loja.com")
    s.commit()
    d0 = date.today() - timedelta(days=3)
    with cliente({1: [prod("a", "100.00")]}) as cli:
        store_proof.sync_catalog(s, "loja.com", d0, client=cli)
    with cliente({1: [prod("a", "80.00"), prod("b")]}) as cli:
        store_proof.sync_catalog(s, "loja.com", d0 + timedelta(days=1), client=cli)
    store_proof.apply_tranco(s, d0, {"loja.com": 9000}, ["loja.com"])
    store_proof.apply_tranco(s, d0 + timedelta(days=1), {"loja.com": 7000}, ["loja.com"])
    s.commit()

    r = client.get("/api/store-proof/www.loja.com")
    assert r.status_code == 200
    body = r.json()
    assert body["platform"] == "Shopify"
    assert body["tranco"]["rank"] == 7000 and body["tranco"]["best_rank"] == 7000
    assert body["tranco"]["trend"] == "subindo"
    cat = body["catalog"]
    assert cat["ok"] is True and cat["days_read"] == 2 and cat["products_count"] == 2
    assert (cat["new_count"], cat["price_changes"]) == (1, 1)
    assert {e["kind"] for e in cat["events"]} == {"novo", "preco"}
    preco = next(e for e in cat["events"] if e["kind"] == "preco")
    assert Decimal(preco["prev_price"]) == Decimal("100.00")


def test_rota_loja_sem_dados_e_dominio_invalido(client):
    r = client.get("/api/store-proof/nada.com")
    assert r.status_code == 200
    body = r.json()
    assert body["tranco"]["rank"] is None and body["catalog"]["ok"] is None
    assert client.get("/api/store-proof/<script>").status_code in (404, 422)
