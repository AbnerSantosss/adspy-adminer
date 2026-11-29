"""API de produtos (aba Quentes): lista, filtros, ordenação, detalhe, PATCH e ações."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from adspy.api.routes.creatives import today
from adspy.models import (
    Creative,
    Job,
    LandingPage,
    MediaAsset,
    Page,
    Product,
    ProductDailyStat,
)

_seq = {"n": 0}


def make_page(db, name="Loja A") -> Page:
    _seq["n"] += 1
    p = Page(page_id=f"qp{_seq['n']}", name=name)
    db.add(p)
    db.flush()
    return p


def make_landing(db, **kw) -> LandingPage:
    _seq["n"] += 1
    dados = {
        "url_key": f"loja{_seq['n']}.com/p",
        "first_url": f"https://loja{_seq['n']}.com/p",
        "domain": f"loja{_seq['n']}.com",
    }
    dados.update(kw)
    lp = LandingPage(**dados)
    db.add(lp)
    db.flush()
    return lp


def make_product(db, qualificado=True, pagina=None, **kw) -> Product:
    """Produto com (por padrão) um criativo qualificado, para entrar na aba Quentes."""
    _seq["n"] += 1
    dados = {
        "product_key": f"loja{_seq['n']}.com/p/{_seq['n']}",
        "domain": f"loja{_seq['n']}.com",
        "title": f"Produto {_seq['n']}",
        "temperature": 50,
    }
    dados.update(kw)
    prod = Product(**dados)
    db.add(prod)
    db.flush()
    if qualificado:
        make_creative(db, pagina, prod)
    return prod


def make_creative(db, pagina, prod, **kw) -> Creative:
    _seq["n"] += 1
    pagina = pagina or make_page(db)
    dados = {
        "creative_key": f"qk{_seq['n']}",
        "page_id": pagina.id,
        "product_id": prod.id,
        "display_format": "video",
        "destination": "site",
        "qualified": True,
        "is_active": True,
        "countries": ["BR"],
        "start_date": today() - timedelta(days=10),
        "score": 50,
        "badge": "validado",
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def ids(resp) -> list[int]:
    assert resp.status_code == 200, resp.text
    return [i["id"] for i in resp.json()["items"]]


# ------------------------------------------------------------------ lista


def test_lista_vazia(client):
    assert client.get("/api/products").json() == {
        "items": [], "total": 0, "page": 1, "page_size": 40,
    }


def test_padrao_ordena_por_temperatura_e_esconde_ocultos_e_sem_criativo(client, db_session):
    frio = make_product(db_session, temperature=20)
    quente = make_product(db_session, temperature=90)
    morno = make_product(db_session, temperature=60)
    make_product(db_session, temperature=99, hidden=True)
    make_product(db_session, temperature=99, qualificado=False)  # sem criativo qualificado
    db_session.commit()
    assert ids(client.get("/api/products")) == [quente.id, morno.id, frio.id]
    assert client.get("/api/products").json()["total"] == 3


def test_campos_do_cartao(client, db_session):
    funil = make_landing(db_session, checkout="Yampi", info_platform="Hotmart",
                         store_platform="Shopify", vsl_player="VTurb", cloaker_suspect=True,
                         status="ok")
    prod = make_product(
        db_session, qualificado=False, landing_page_id=funil.id, title="Óculos", price=99.9,
        currency="BRL", image_path="landing/1.webp", temperature=Decimal("78.5"),
        confidence="media", niche="moda", countries=["BR", "PT"], active_creatives=2,
        active_ads=7, pages_count=1, favorite=True,
        temp_breakdown={"band": "muito_quente", "signals": []},
    )
    pg = make_page(db_session)
    make_creative(db_session, pg, prod, score=80, badge="campeao")
    db_session.commit()

    item = client.get("/api/products").json()["items"][0]
    assert item["id"] == prod.id
    assert item["title"] == "Óculos" and item["price"] == 99.9 and item["currency"] == "BRL"
    assert item["image_url"] == "/media/landing/1.webp"
    assert item["temperature"] == 78.5 and item["band"] == "muito_quente"
    assert item["confidence"] == "media"
    assert item["temp_breakdown"] == {"band": "muito_quente", "signals": []}
    assert (item["active_creatives"], item["active_ads"], item["pages_count"]) == (2, 7, 1)
    assert item["countries"] == ["BR", "PT"] and item["niche"] == "moda"
    assert item["favorite"] is True and item["hidden"] is False
    assert item["funnel"] == {
        "checkout": "Yampi", "info_platform": "Hotmart", "store_platform": "Shopify",
        "vsl_player": "VTurb", "cloaker_suspect": True,
    }
    assert item["landing_status"] == "ok"
    assert item["first_seen_at"]
    assert len(item["top_creatives"]) == 1


def test_produto_sem_landing_tem_funil_nulo(client, db_session):
    make_product(db_session)
    db_session.commit()
    item = client.get("/api/products").json()["items"][0]
    assert item["funnel"] is None and item["landing_status"] is None
    assert item["image_url"] is None


def test_faixa_vem_da_temperatura_quando_nao_ha_breakdown(client, db_session):
    make_product(db_session, temperature=91)
    db_session.commit()
    assert client.get("/api/products").json()["items"][0]["band"] == "fervendo"


def test_top_creatives_max_3_ativos_primeiro_com_miniatura(client, db_session):
    prod = make_product(db_session, qualificado=False)
    pg = make_page(db_session)
    parado = make_creative(db_session, pg, prod, is_active=False, score=99)
    a = make_creative(db_session, pg, prod, score=40, badge="teste")
    b = make_creative(db_session, pg, prod, score=70, badge="campeao")
    c = make_creative(db_session, pg, prod, score=60)
    make_creative(db_session, pg, prod, score=10)
    make_creative(db_session, pg, prod, qualified=False, score=100)  # fora
    db_session.add(MediaAsset(creative_id=b.id, kind="thumb", position=0,
                              path="1/1/thumb-0.webp", status="ok"))
    db_session.add(MediaAsset(creative_id=c.id, kind="thumb", position=0,
                              path="2/2/thumb-0.webp", status="pending"))  # ainda não pronta
    db_session.commit()
    top = client.get("/api/products").json()["items"][0]["top_creatives"]
    assert [t["id"] for t in top] == [b.id, c.id, a.id]
    assert parado.id not in [t["id"] for t in top]
    assert top[0] == {"id": b.id, "thumb_url": "/media/1/1/thumb-0.webp", "score": 70.0,
                      "badge": "campeao"}
    assert top[1]["thumb_url"] is None


# ------------------------------------------------------------------ filtros


def test_filtro_busca_pais_e_temperatura(client, db_session):
    a = make_product(db_session, title="Massageador Cervical", domain="relax.com.br",
                     countries=["BR"], temperature=80)
    b = make_product(db_session, title="Tênis", domain="pe.com", countries=["PT", "ES"],
                     temperature=40)
    db_session.commit()
    assert ids(client.get("/api/products", params={"q": "massag"})) == [a.id]
    assert ids(client.get("/api/products", params={"q": "relax.com"})) == [a.id]
    assert ids(client.get("/api/products", params={"q": "100%"})) == []  # % é texto, não curinga
    assert ids(client.get("/api/products", params={"country": "pt"})) == [b.id]
    assert set(ids(client.get("/api/products?country=BR&country=ES"))) == {a.id, b.id}
    assert set(ids(client.get("/api/products", params={"country": "BR,ES"}))) == {a.id, b.id}
    assert set(ids(client.get("/api/products", params={"country": "ALL"}))) == {a.id, b.id}
    assert ids(client.get("/api/products", params={"min_temp": 50})) == [a.id]
    assert client.get("/api/products", params={"min_temp": 101}).status_code == 422


def test_filtros_de_funil(client, db_session):
    lp1 = make_landing(db_session, checkout="Yampi", info_platform="Hotmart",
                       store_platform="Shopify", vsl_player="VTurb")
    lp2 = make_landing(db_session, checkout="Kiwify", info_platform="Kiwify",
                       store_platform="Nuvemshop", vsl_player="Panda")
    a = make_product(db_session, landing_page_id=lp1.id, temperature=70)
    b = make_product(db_session, landing_page_id=lp2.id, temperature=60)
    make_product(db_session, temperature=50)  # sem landing: nunca casa com filtro de funil
    db_session.commit()
    assert ids(client.get("/api/products", params={"checkout": "yampi"})) == [a.id]
    assert ids(client.get("/api/products", params={"info_platform": "Kiwify"})) == [b.id]
    assert ids(client.get("/api/products", params={"store_platform": "Shopify"})) == [a.id]
    assert ids(client.get("/api/products", params={"vsl_player": "panda"})) == [b.id]
    assert set(ids(client.get("/api/products?checkout=Yampi&checkout=Kiwify"))) == {a.id, b.id}
    cruzado = client.get("/api/products", params={"checkout": "Yampi", "vsl_player": "Panda"})
    assert ids(cruzado) == []


def test_filtros_nicho_preco_favorito_e_oculto(client, db_session):
    a = make_product(db_session, niche="saude", price=50, favorite=True, temperature=70)
    b = make_product(db_session, niche="casa", price=200, temperature=60)
    c = make_product(db_session, niche="casa", price=None, hidden=True, temperature=55)
    db_session.commit()
    assert ids(client.get("/api/products", params={"niche": "Saude"})) == [a.id]
    assert ids(client.get("/api/products", params={"min_price": 100})) == [b.id]
    assert ids(client.get("/api/products", params={"max_price": 100})) == [a.id]
    assert ids(client.get("/api/products", params={"favorite": "true"})) == [a.id]
    assert ids(client.get("/api/products", params={"favorite": "false"})) == [b.id]
    assert ids(client.get("/api/products", params={"hidden": "true"})) == [c.id]


def test_filtro_nicho_por_taxonomia(client, db_session):
    """Chave da taxonomia casa pelo texto do produto, da página ou dos anúncios; valor
    desconhecido continua comparando com o nicho gravado à mão."""
    cinta = make_product(db_session, title="Cinta Modeladora Emagrecedora", temperature=70)
    lp = make_landing(db_session, title="Coleira antipulgas", text_excerpt="ideal para cachorro")
    pet = make_product(db_session, title="Produto X", landing_page_id=lp.id, temperature=60)
    fone = make_product(db_session, title="Produto Y", temperature=50)
    make_creative(db_session, None, fone, body_text="Fone Bluetooth sem fio, som incrível")
    legado = make_product(db_session, niche="saude", temperature=40)
    db_session.commit()
    busca = lambda *n: ids(client.get("/api/products", params={"niche": list(n)}))  # noqa: E731
    assert busca("emagrecimento") == [cinta.id]
    assert busca("intimo_modelador") == [cinta.id]
    assert busca("pet") == [pet.id]
    assert busca("eletronicos_gadgets") == [fone.id]
    assert busca("saude") == [legado.id]
    assert busca("Saude") == [legado.id]
    assert busca("emagrecimento", "pet") == [cinta.id, pet.id]
    assert busca("automotivo") == []


def test_meta_options_lista_nichos_da_taxonomia(client, db_session):
    make_product(db_session, niche="saude")
    make_product(db_session, niche="pet")  # já está na taxonomia: não repete em `niches`
    db_session.commit()
    data = client.get("/api/meta/options").json()
    assert data["niches"] == ["saude"]
    topicos = {t["value"]: t for t in data["niche_topics"]}
    assert topicos["emagrecimento"] == {
        "value": "emagrecimento", "label": "Emagrecimento", "group": "Saúde e bem-estar",
    }
    assert topicos["pet"]["group"] == "Família e pets"
    assert topicos["impotencia"]["group"] == "Nicho adulto"
    assert topicos["black_diabetes"]["group"] == "Saúde e bem-estar (black)"
    assert topicos["emagrecimento"]["group"] == "Saúde e bem-estar"  # não foi sobrescrito


# ------------------------------------------------------------------ semelhante no Brasil


def test_termos_de_busca_no_brasil():
    from adspy.enrich.brazil_terms import brazil_terms, limpar_titulo, traduzir

    assert limpar_titulo("Posture Corrector Pro – 50% OFF Today | Best Store") == (
        "posture corrector pro"
    )
    assert limpar_titulo("🔥 Compre agora: Fone Bluetooth X9 por R$ 99,90 frete grátis") == (
        "fone bluetooth x9"
    )
    assert limpar_titulo(None) == "" and limpar_titulo("Loja") == ""  # "loja" é ruído
    assert limpar_titulo("Joelheira") == "joelheira"
    # a frase mais longa ganha ("wireless earbuds" inteira), palavras soltas depois
    assert traduzir("wireless earbuds for dog") == "fone bluetooth for cachorro"
    assert traduzir("wireless charger") == "sem fio carregador"
    termos = [t["term"] for t in brazil_terms("Posture Corrector Pro – 50% OFF", niche="dor")]
    assert termos == ["corretor postural pro", "corretor postural", "dor"]
    assert brazil_terms(None) == []
    muitos = brazil_terms("Um Dois Tres Quatro Cinco Seis Sete", "Oito Nove Dez Onze")
    assert len(muitos) == 5


def test_semelhante_no_brasil_salvar_ler_e_limpar(client, db_session):
    lp = make_landing(db_session, title="Posture Corrector Pro | Best Store")
    prod = make_product(
        db_session, title="Posture Corrector Pro – 50% OFF Today", landing_page_id=lp.id,
        price=Decimal("29.90"), currency="USD",
    )
    db_session.commit()
    url = f"/api/products/{prod.id}"
    d = client.get(url).json()
    assert [t["term"] for t in d["brazil_terms"]] == ["corretor postural pro", "corretor postural"]
    assert d["brazil_terms"][0] == {
        "term": "corretor postural pro",
        "shopee_url": "https://shopee.com.br/search?keyword=corretor%20postural%20pro",
        "mercado_livre_url": "https://lista.mercadolivre.com.br/corretor-postural-pro",
    }
    assert d["brazil_match"] is None

    r = client.put(f"{url}/brazil-match", json={
        "url": " https://shopee.com.br/corretor-i.1.2 ", "title": " Corretor  Postural ",
        "price_brl": 39.9, "note": "  ",
    })
    assert r.status_code == 200, r.text
    assert r.json()["title"] == "Corretor Postural" and r.json()["note"] is None
    assert r.json()["url"] == "https://shopee.com.br/corretor-i.1.2" and r.json()["saved_at"]
    salvo = client.get(url).json()["brazil_match"]
    assert salvo["price_brl"] == 39.9 and salvo["title"] == "Corretor Postural"

    r = client.put(f"{url}/brazil-match", json={"url": "shopee.com.br/x"})
    assert r.status_code == 422
    assert r.json()["detail"] == "Cole o link completo do produto (começando com http)."
    r = client.put(f"{url}/brazil-match", json={"url": "https://a.b/c", "price_brl": -1})
    assert r.status_code == 422 and "negativo" in r.json()["detail"]
    r = client.put("/api/products/999999/brazil-match", json={"url": "https://a.b"})
    assert r.status_code == 404

    assert client.delete(f"{url}/brazil-match").status_code == 204
    assert client.get(url).json()["brazil_match"] is None
    assert client.delete("/api/products/999999/brazil-match").status_code == 404


# ------------------------------------------------------------------ ordenação e paginação


def test_ordenacoes(client, db_session):
    a = make_product(db_session, temperature=90, active_ads=5, active_creatives=9)
    b = make_product(db_session, temperature=80, active_ads=50, active_creatives=1)
    c = make_product(db_session, temperature=10, active_ads=20, active_creatives=4)
    db_session.commit()
    assert ids(client.get("/api/products", params={"sort": "active_ads"})) == [b.id, c.id, a.id]
    assert ids(client.get("/api/products", params={"sort": "active_creatives"})) == [
        a.id, c.id, b.id,
    ]
    assert ids(client.get("/api/products", params={"sort": "newest"})) == [c.id, b.id, a.id]
    assert client.get("/api/products", params={"sort": "inventado"}).status_code == 422


def test_ordenacao_por_crescimento(client, db_session):
    hoje = today()
    sobe = make_product(db_session, temperature=10, active_ads=20)
    estavel = make_product(db_session, temperature=90, active_ads=10)
    cai = make_product(db_session, temperature=80, active_ads=2)
    sem_base = make_product(db_session, temperature=95, active_ads=40)  # sem histórico
    for prod, antes in ((sobe, 5), (estavel, 10), (cai, 9)):
        db_session.add(ProductDailyStat(product_id=prod.id, day=hoje - timedelta(days=7),
                                        active_creatives=1, active_ads=antes))
    # snapshot fora da janela (hoje-9..hoje-5) não conta como base
    db_session.add(ProductDailyStat(product_id=sem_base.id, day=hoje - timedelta(days=2),
                                    active_creatives=1, active_ads=1))
    db_session.commit()
    assert ids(client.get("/api/products", params={"sort": "growth"})) == [
        sobe.id, estavel.id, cai.id, sem_base.id,
    ]


def test_paginacao(client, db_session):
    feitos = [make_product(db_session, temperature=100 - i) for i in range(5)]
    db_session.commit()
    r = client.get("/api/products", params={"page": 2, "page_size": 2}).json()
    assert r["total"] == 5 and r["page"] == 2 and r["page_size"] == 2
    assert [i["id"] for i in r["items"]] == [feitos[2].id, feitos[3].id]
    assert client.get("/api/products", params={"page_size": 101}).status_code == 422
    assert client.get("/api/products", params={"page": 0}).status_code == 422


# ------------------------------------------------------------------ detalhe


def test_detalhe_do_produto(client, db_session):
    funil = make_landing(db_session, checkout="Yampi", title="Página X", price=99.9,
                         currency="BRL", screenshot_path="landing/9.webp", status="ok",
                         pixels={"meta": "123"})
    prod = make_product(db_session, qualificado=False, landing_page_id=funil.id, title="Óculos")
    p1, p2 = make_page(db_session, "Loja Um"), make_page(db_session, "Loja Dois")
    c1 = make_creative(db_session, p1, prod, score=90)
    c2 = make_creative(db_session, p1, prod, score=70, is_active=False)
    c3 = make_creative(db_session, p2, prod, score=80)
    make_creative(db_session, p2, prod, qualified=False)  # fora
    hoje = today()
    for i in range(3):
        db_session.add(ProductDailyStat(product_id=prod.id, day=hoje - timedelta(days=2 - i),
                                        active_creatives=i + 1, active_ads=i * 2,
                                        new_creatives=i))
    db_session.commit()

    d = client.get(f"/api/products/{prod.id}").json()
    assert d["product"]["id"] == prod.id and d["product"]["title"] == "Óculos"
    lp = d["landing_page"]
    assert lp["id"] == funil.id and lp["checkout"] == "Yampi"
    assert lp["screenshot_url"] == "/media/landing/9.webp" and lp["pixels"] == {"meta": "123"}
    assert [x["day"] for x in d["daily"]] == sorted(x["day"] for x in d["daily"])  # antigo→novo
    assert [(x["active_creatives"], x["active_ads"], x["new_creatives"]) for x in d["daily"]] == [
        (1, 0, 0), (2, 2, 1), (3, 4, 2),
    ]
    assert [c["id"] for c in d["creatives"]] == [c1.id, c3.id, c2.id]  # por nota
    nomes = {p["name"]: p for p in d["pages"]}
    assert set(nomes) == {"Loja Um", "Loja Dois"}
    assert nomes["Loja Um"]["active_creatives"] == 1  # c2 está pausado
    assert nomes["Loja Dois"]["active_creatives"] == 1
    assert set(nomes["Loja Um"]) == {"id", "page_id", "name", "like_count", "active_creatives",
                                     "tracking"}


def test_detalhe_sem_landing_e_inexistente(client, db_session):
    prod = make_product(db_session)
    db_session.commit()
    d = client.get(f"/api/products/{prod.id}").json()
    assert d["landing_page"] is None and d["daily"] == []
    resp = client.get("/api/products/9999")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Produto não encontrado."}
    assert client.get("/api/products/abc").status_code == 422


# ------------------------------------------------------------------ PATCH


def test_patch_favorito_oculto_nicho_e_titulo(client, db_session):
    prod = make_product(db_session, title="Velho")
    db_session.commit()
    r = client.patch(f"/api/products/{prod.id}", json={"favorite": True})
    assert r.status_code == 200 and r.json()["favorite"] is True
    r = client.patch(f"/api/products/{prod.id}", json={"niche": "  pet   shop ",
                                                       "title": "Novo título"})
    assert r.json()["niche"] == "pet shop" and r.json()["title"] == "Novo título"
    r = client.patch(f"/api/products/{prod.id}", json={"niche": "   "})
    assert r.json()["niche"] is None  # texto vazio limpa o campo
    r = client.patch(f"/api/products/{prod.id}", json={"hidden": True})
    assert r.json()["hidden"] is True
    assert ids(client.get("/api/products")) == []
    assert ids(client.get("/api/products", params={"hidden": "true"})) == [prod.id]


def test_patch_validacoes_em_portugues(client, db_session):
    prod = make_product(db_session)
    db_session.commit()
    r = client.patch(f"/api/products/{prod.id}", json={})
    assert r.status_code == 422 and r.json()["detail"] == (
        "Informe favorite, hidden, niche ou title."
    )
    r = client.patch(f"/api/products/{prod.id}", json={"favorite": None})
    assert r.status_code == 422
    assert client.patch("/api/products/9999", json={"favorite": True}).status_code == 404


# ------------------------------------------------------------------ ações


def _jobs(db, kind):
    return list(db.execute(select(Job).where(Job.kind == kind).order_by(Job.id)).scalars())


def test_render_enfileira_na_fila_enrich_sem_duplicar(client, db_session):
    funil = make_landing(db_session)
    prod = make_product(db_session, landing_page_id=funil.id)
    db_session.commit()
    r1 = client.post(f"/api/products/{prod.id}/render").json()
    assert r1["queued"] is True and r1["job_id"]
    r2 = client.post(f"/api/products/{prod.id}/render").json()
    assert r2 == {"queued": False, "job_id": r1["job_id"]}
    jobs = _jobs(db_session, "render_landing")
    assert len(jobs) == 1
    assert jobs[0].queue == "enrich" and jobs[0].payload == {"landing_page_id": funil.id}
    assert jobs[0].priority == 10


def test_enrich_enfileira_com_force(client, db_session):
    funil = make_landing(db_session)
    prod = make_product(db_session, landing_page_id=funil.id)
    db_session.commit()
    r = client.post(f"/api/products/{prod.id}/enrich").json()
    assert r["queued"] is True
    (job,) = _jobs(db_session, "enrich_landing")
    assert job.queue == "enrich"
    assert job.payload == {"landing_page_id": funil.id, "force": True}


@pytest.mark.parametrize("acao", ["render", "enrich"])
def test_acoes_sem_landing_dao_409_e_inexistente_404(client, db_session, acao):
    prod = make_product(db_session)
    db_session.commit()
    r = client.post(f"/api/products/{prod.id}/{acao}")
    assert r.status_code == 409
    assert r.json() == {"detail": "Este produto ainda não tem página de venda."}
    r = client.post(f"/api/products/9999/{acao}")
    assert r.status_code == 404 and r.json() == {"detail": "Produto não encontrado."}


def test_ficha_do_fornecedor(client, db_session):
    """E3: um salvar grava a ficha, leva o custo para a conta, cria o Meu produto e recalcula."""
    from adspy.models import MyProduct

    p = make_product(db_session, title="Corretor Postural Pro", price=149.9, currency="BRL")
    db_session.commit()
    url = f"/api/products/{p.id}"
    corpo = {
        "url": "https://shopee.com.br/corretor-i.1.2", "title": "Corretor Postural",
        "price_brl": 39.9, "sold_count": 1200, "rating": 4.8,
        "image_url": " https://cf.shopee.com.br/file/abc ", "supplier_cost_brl": 39.9,
        "create_my_product": True,
    }
    r = client.put(f"{url}/brazil-match", json=corpo)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["sold_count"] == 1200 and d["rating"] == 4.8 and d["supplier_cost_brl"] == 39.9
    assert d["image_url"] == "https://cf.shopee.com.br/file/abc"
    meu_id = d["my_product_id"]
    assert meu_id

    db_session.refresh(p)
    assert p.pricing_input == {"supplier_cost_brl": 39.9}
    assert p.pricing["costs"]["supplier"]["estimated"] is False
    assert p.pricing["costs"]["supplier"]["value"] == 39.9
    assert p.evidence_level == "comprovada"
    meu = db_session.get(MyProduct, meu_id)
    assert meu.name == "Corretor Postural"
    assert meu.data["image_url"] == "https://cf.shopee.com.br/file/abc"
    assert "shopee.com.br/corretor-i.1.2" in meu.data["notes"] and "R$ 39,90" in meu.data["notes"]

    # salvar de novo atualiza o mesmo Meu produto e mantém os outros custos informados
    client.put(f"{url}/pricing", json={"supplier_cost_brl": 39.9, "sale_price_brl": 129.9})
    novo = {**corpo, "supplier_cost_brl": 35, "title": "Corretor X"}
    r = client.put(f"{url}/brazil-match", json=novo)
    assert r.json()["my_product_id"] == meu_id
    db_session.expire_all()
    assert db_session.query(MyProduct).count() == 1
    meu = db_session.get(MyProduct, meu_id)
    assert meu.name == "Corretor X" and meu.data["price"] == "R$ 129,90"
    p = db_session.get(type(p), p.id)
    assert p.pricing_input == {"supplier_cost_brl": 35, "sale_price_brl": 129.9}

    # sem custo e sem marcar: não mexe na conta nem cria produto; sem vendidos volta a "sinal"
    r = client.put(f"{url}/brazil-match", json={"url": "https://shopee.com.br/x"})
    assert r.status_code == 200 and r.json()["my_product_id"] == meu_id
    db_session.expire_all()
    p = db_session.get(type(p), p.id)
    assert p.pricing_input == {"supplier_cost_brl": 35, "sale_price_brl": 129.9}
    assert p.evidence_level == "sinal"
    assert db_session.query(MyProduct).count() == 1

    for ruim, trecho in (
        ({"sold_count": -1}, "vendidos"), ({"rating": 5.1}, "0 a 5"),
        ({"supplier_cost_brl": -1}, "custo"), ({"image_url": "foto.jpg"}, "foto"),
    ):
        r = client.put(f"{url}/brazil-match", json={"url": "https://a.b/c", **ruim})
        assert r.status_code == 422 and trecho in r.json()["detail"], r.text
