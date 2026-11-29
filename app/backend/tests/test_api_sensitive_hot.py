"""API "Escalando agora" (plano v7): `/sensitive/hot/overview` e `/sensitive/hot/offers`.

País é filtro: cada chamada olha um país só e os números contam só os criativos daquele país.
Dados inseridos direto no banco de testes.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from adspy.api.routes.creatives import today
from adspy.api.routes.sensitive_hot import clear_hot_cache
from adspy.models import Creative, CreativeSensitive, LandingPage, Page, Product

VISAO = "/api/sensitive/hot/overview"
OFERTAS = "/api/sensitive/hot/offers"

_seq = {"n": 0}


@pytest.fixture(autouse=True)
def _cache_limpo():
    """A lista guardada em memória não passa de um teste para outro."""
    clear_hot_cache()
    yield
    clear_hot_cache()


def make_page(db, name="Loja A") -> Page:
    _seq["n"] += 1
    page = Page(page_id=f"hp{_seq['n']}", name=name)
    db.add(page)
    db.flush()
    return page


def make_product(db, title="Gotas X", **kw) -> Product:
    _seq["n"] += 1
    dados = {"product_key": f"hprod{_seq['n']}", "domain": "gotas.com", "title": title}
    dados.update(kw)
    p = Product(**dados)
    db.add(p)
    db.flush()
    return p


def make_landing(db, **kw) -> LandingPage:
    _seq["n"] += 1
    dados = {
        "url_key": f"https://lp{_seq['n']}.com/",
        "first_url": f"https://lp{_seq['n']}.com/",
        "domain": f"lp{_seq['n']}.com",
        "title": "Página de venda",
    }
    dados.update(kw)
    lp = LandingPage(**dados)
    db.add(lp)
    db.flush()
    return lp


def sens(db, page=None, cs=None, **kw) -> Creative:
    """Criativo sensível ativo (`cs` = campos de `creative_sensitive`)."""
    _seq["n"] += 1
    page = page or make_page(db)
    dados = {
        "creative_key": f"hkey{_seq['n']}",
        "page_id": page.id,
        "display_format": "video",
        "destination": "site",
        "qualified": True,
        "countries": ["US"],
        "start_date": today() - timedelta(days=20),
        "body_text": "Texto do anúncio",
        "active_ads": 5,
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    classe = {
        "creative_id": c.id,
        "niches": ["desempenho_masculino"],
        "subniches": [],
        "score": 0.9,
        "status": "sensivel",
        "lexicon_version": 1,
        "funnel_type": "advertorial",
    }
    classe.update(cs or {})
    classe.setdefault("primary_niche", (classe["niches"] or [None])[0])
    db.add(CreativeSensitive(**classe))
    db.flush()
    return c


def itens(resp) -> list[dict]:
    assert resp.status_code == 200, resp.text
    return resp.json()["items"]


def por_chave(resp) -> dict[str, dict]:
    return {o["key"]: o for o in itens(resp)}


# ------------------------------------------------------------------ país é filtro


@pytest.mark.parametrize("pais", ["", "USA", "US,FR", "1A", "GLOBAL"])
def test_pais_vazio_ou_invalido_da_422(client, pais):
    assert client.get(OFERTAS, params={"country": pais}).status_code == 422
    assert client.get(VISAO, params={"country": pais}).status_code == 422


def test_dois_paises_na_mesma_chamada_da_422(client):
    assert client.get(OFERTAS + "?country=US&country=FR").status_code == 422
    assert client.get(VISAO + "?country=US&country=FR").status_code == 422
    assert client.get(OFERTAS, params={"country": "US FR"}).status_code == 422


def test_padrao_e_eua_e_pais_minusculo_vira_maiusculo(client, db_session):
    sens(db_session)
    db_session.commit()
    resp = client.get(OFERTAS)
    assert resp.json()["country"] == "US"
    assert len(itens(resp)) == 1
    assert client.get(OFERTAS, params={"country": "us"}).json()["country"] == "US"


def test_lista_vazia(client):
    resp = client.get(OFERTAS, params={"country": "FR"})
    assert resp.json() == {"country": "FR", "items": [], "total": 0, "page": 1, "page_size": 24}


# ------------------------------------------------------------------ visão geral


def test_visao_geral_paises_do_maior_para_o_menor(client, db_session):
    for _ in range(3):
        sens(db_session, countries=["US"])
    sens(db_session, countries=["FR", "US"])
    sens(db_session, countries=["FR"], active_ads=7)
    sens(db_session, countries=["DE"], is_active=False)  # inativo não conta
    sens(db_session, countries=["DE"], cs={"status": "duvidoso"})  # duvidoso não conta
    sens(db_session, countries=["IT"], qualified=False)  # nem qualificado nem acompanhado
    sens(db_session, countries=["GLOBAL"])  # marcador, não é país
    db_session.commit()
    resp = client.get(VISAO, params={"country": "FR"})
    assert resp.status_code == 200, resp.text
    dados = resp.json()
    assert dados["country"] == "FR"
    paises = [
        (p["country"], p["creatives"], p["offers"], p["active_ads"]) for p in dados["countries"]
    ]
    assert paises == [("US", 4, 4, 20), ("FR", 2, 2, 12)]
    assert "generated_at" in dados


def test_visao_geral_nichos_so_do_pais_e_pelo_calor(client, db_session):
    antigo = datetime.now(UTC) - timedelta(days=30)
    loja = make_page(db_session)
    for _ in range(3):
        sens(db_session, page=loja, cs={"niches": ["calvicie"]}, first_seen_at=antigo)
    sens(db_session, cs={"niches": ["emagrecimento"]}, growth_7d_pct=Decimal("80"))
    sens(db_session, countries=["FR"], cs={"niches": ["prostata"]})
    db_session.commit()
    nichos = client.get(VISAO, params={"country": "US"}).json()["niches"]
    assert [n["niche"] for n in nichos] == ["emagrecimento", "calvicie"]
    emag, calv = nichos
    assert emag["new_creatives_7d"] == 1 and emag["growth_7d_pct"] == 80.0
    assert calv == {
        "niche": "calvicie", "offers": 1, "creatives": 3, "advertisers": 1, "active_ads": 15,
        "new_creatives_7d": 0, "growth_7d_pct": None, "heat": calv["heat"],
    }
    assert 0 <= calv["heat"] < emag["heat"] <= 100


# ------------------------------------------------------------------ ofertas


def test_criativo_so_da_franca_nao_aparece_nos_eua(client, db_session):
    eua = sens(db_session, countries=["US"])
    sens(db_session, countries=["FR"])
    db_session.commit()
    resp = client.get(OFERTAS, params={"country": "US"})
    assert resp.json()["total"] == 1
    assert [o["top_creative_id"] for o in itens(resp)] == [eua.id]
    assert [o["key"] for o in itens(resp)] == [f"g:{eua.page_id}"]
    assert all(o["countries"] == ["US"] for o in itens(resp))


def test_numeros_da_oferta_contam_so_o_pais_pedido(client, db_session):
    produto = make_product(db_session, price_brl=Decimal("197.00"))
    a, b = make_page(db_session, "Loja A"), make_page(db_session, "Loja B")
    us1 = sens(db_session, page=a, product_id=produto.id, countries=["US"], active_ads=10,
               growth_72h_delta=4)
    sens(db_session, page=a, product_id=produto.id, countries=["US", "FR"], active_ads=3)
    sens(db_session, page=b, product_id=produto.id, countries=["FR"], active_ads=50,
         growth_72h_delta=30)
    sens(db_session, page=b, product_id=produto.id, countries=["FR"], active_ads=50)
    db_session.commit()

    eua = por_chave(client.get(OFERTAS, params={"country": "US"}))[f"p:{produto.id}"]
    assert eua["creatives"] == 2
    assert eua["advertisers"] == 1
    assert eua["active_ads"] == 13
    assert eua["growth_72h_delta"] == 4
    assert eua["top_creative_id"] == us1.id
    assert eua["page"]["name"] == "Loja A"
    assert eua["countries"] == ["FR", "US"]  # onde mais roda: 3 na França, 2 nos EUA
    assert eua["title"] == "Gotas X" and eua["domain"] == "gotas.com"
    assert eua["price_brl"] == 197.0
    assert "13 anúncios ativos" in eua["reasons"]

    franca = por_chave(client.get(OFERTAS, params={"country": "FR"}))[f"p:{produto.id}"]
    assert franca["creatives"] == 3
    assert franca["advertisers"] == 2
    assert franca["active_ads"] == 103
    assert franca["page"]["name"] == "Loja B"


def test_agrupa_por_produto_senao_pagina_de_venda_senao_anunciante(client, db_session):
    produto = make_product(db_session)
    lp = make_landing(db_session, checkout="hotmart", vsl_player="vturb")
    loja = make_page(db_session, "Só anunciante")
    sens(db_session, product_id=produto.id, landing_page_id=lp.id)
    sens(db_session, product_id=produto.id)
    sens(db_session, landing_page_id=lp.id)
    sens(db_session, landing_page_id=lp.id)
    sens(db_session, page=loja)
    db_session.commit()
    ofertas = por_chave(client.get(OFERTAS))
    assert set(ofertas) == {f"p:{produto.id}", f"l:{lp.id}", f"g:{loja.id}"}
    assert ofertas[f"p:{produto.id}"]["creatives"] == 2
    venda = ofertas[f"l:{lp.id}"]
    assert venda["creatives"] == 2
    assert venda["landing"]["id"] == lp.id
    assert venda["checkout"] == "hotmart"
    assert venda["has_vsl"] is True
    assert venda["title"] == "Página de venda"
    assert "Tem VSL: dá para modelar, mas dá mais trabalho" in venda["warnings"]
    anunciante = ofertas[f"g:{loja.id}"]
    assert anunciante["product"] is None and anunciante["landing"] is None
    assert anunciante["page"]["id"] == loja.id
    assert anunciante["title"] == "Só anunciante"


def test_nao_modelar_some_por_padrao_e_derruba_a_nota(client, db_session):
    proibido = sens(db_session, cs={"do_not_model": True}, active_ads=80)
    db_session.commit()
    assert itens(client.get(OFERTAS)) == []
    oferta = itens(client.get(OFERTAS, params={"hide_do_not_model": "false"}))[0]
    assert oferta["top_creative_id"] == proibido.id
    assert oferta["do_not_model"] is True
    assert oferta["model_score"] <= 25
    assert oferta["speed"] == "dificil"
    assert oferta["warnings"][0] == "Marcado como não modelar"


def test_campos_da_nota_e_listas(client, db_session):
    sens(
        db_session,
        active_ads=40,
        growth_7d_pct=Decimal("60"),
        cs={"niches": ["calvicie", "emagrecimento"], "concepts": ["calvicie:x:biotina"],
            "hooks": ["natural", "prova_social"], "funnel_type": "quiz"},
    )
    db_session.commit()
    o = itens(client.get(OFERTAS))[0]
    assert o["niche"] == "calvicie"
    assert o["niches"] == ["calvicie", "emagrecimento"]
    assert o["concepts"] == ["calvicie:x:biotina"]
    assert o["hooks"] == ["natural", "prova_social"]
    assert o["funnel_types"] == ["quiz"]
    assert o["days_active"] == 20
    assert o["new_creatives_7d"] == 1
    assert o["growth_7d_pct"] == 60.0
    assert 0 <= o["model_score"] <= 100
    assert o["speed"] in ("rapido", "medio", "dificil")
    assert "Funil simples: quiz" in o["reasons"]
    assert "No ar há 20 dias" in o["reasons"]


# ------------------------------------------------------------------ filtros, ordem e página


def test_filtros_de_nicho_funil_ativos_dias_e_busca(client, db_session):
    calv = sens(db_session, cs={"niches": ["calvicie"], "funnel_type": "quiz"}, active_ads=30,
                body_text="Óleo de alecrim para queda")
    emag = sens(db_session, cs={"niches": ["emagrecimento"], "funnel_type": "vsl"}, active_ads=2,
                start_date=today() - timedelta(days=200))
    db_session.commit()

    def tops(**params):
        return [o["top_creative_id"] for o in itens(client.get(OFERTAS, params=params))]

    assert tops(niche="calvicie") == [calv.id]
    assert sorted(tops(niche="calvicie,emagrecimento")) == sorted([calv.id, emag.id])
    assert tops(funnel="vsl") == [emag.id]
    assert tops(min_active_ads=10) == [calv.id]
    assert tops(max_days=60) == [calv.id]
    assert tops(q="alecrim") == [calv.id]
    assert tops(q="nada disso") == []


def test_filtro_de_velocidade(client, db_session):
    loja = make_page(db_session)
    produto = make_product(db_session, price_brl=Decimal("99"))
    lp = make_landing(db_session, checkout="shopify")
    for _ in range(12):
        sens(db_session, page=loja, product_id=produto.id, landing_page_id=lp.id, active_ads=12,
             growth_7d_pct=Decimal("90"), growth_72h_delta=2,
             cs={"concepts": ["c:x:y"], "hooks": ["natural"]})
    sens(db_session, active_ads=1, start_date=today() - timedelta(days=1),
         cs={"funnel_type": "telemedicina"})
    db_session.commit()
    rapidas = itens(client.get(OFERTAS, params={"speed": "rapido"}))
    assert [o["key"] for o in rapidas] == [f"p:{produto.id}"]
    assert rapidas[0]["model_score"] >= 70
    dificeis = itens(client.get(OFERTAS, params={"speed": "dificil"}))
    assert len(dificeis) == 1 and dificeis[0]["model_score"] < 45
    assert client.get(OFERTAS, params={"speed": "voando"}).status_code == 422


def test_ordens(client, db_session):
    muito = sens(db_session, active_ads=90, first_seen_at=datetime.now(UTC) - timedelta(days=20))
    cresce = sens(db_session, active_ads=3, growth_7d_pct=Decimal("300"))
    novo = sens(db_session, active_ads=1)
    db_session.commit()

    def ordem(sort):
        return [o["top_creative_id"] for o in itens(client.get(OFERTAS, params={"sort": sort}))]

    assert ordem("ativos")[0] == muito.id
    assert ordem("crescimento")[0] == cresce.id
    assert ordem("recentes")[-1] == muito.id
    assert ordem("novos")[-1] == muito.id
    notas = [o["model_score"] for o in itens(client.get(OFERTAS))]
    assert notas == sorted(notas, reverse=True)
    assert novo.id in ordem("nota")
    assert client.get(OFERTAS, params={"sort": "outro"}).status_code == 422


def test_paginacao(client, db_session):
    for n in range(5):
        sens(db_session, active_ads=n + 1)
    db_session.commit()
    resp = client.get(OFERTAS, params={"page": 2, "page_size": 2})
    dados = resp.json()
    assert dados["total"] == 5 and dados["page"] == 2 and dados["page_size"] == 2
    assert len(dados["items"]) == 2
    assert client.get(OFERTAS, params={"page": 4, "page_size": 2}).json()["items"] == []
    assert client.get(OFERTAS, params={"page_size": 61}).status_code == 422
    assert client.get(OFERTAS, params={"page_size": 60}).status_code == 200


def test_cache_por_pais_nao_mistura(client, db_session):
    sens(db_session, countries=["US"])
    db_session.commit()
    assert client.get(OFERTAS, params={"country": "US"}).json()["total"] == 1
    assert client.get(OFERTAS, params={"country": "FR"}).json()["total"] == 0
    sens(db_session, countries=["US"])
    db_session.commit()
    assert client.get(OFERTAS, params={"country": "US"}).json()["total"] == 1  # 5 min em memória
    clear_hot_cache()
    assert client.get(OFERTAS, params={"country": "US"}).json()["total"] == 2
