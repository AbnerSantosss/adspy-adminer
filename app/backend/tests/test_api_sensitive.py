"""API dos nichos sensíveis (plano v5, N5a): grade, facetas, ofertas, anunciantes, ângulos,
"lá fora × Brasil", cobertura, correção manual, dossiê e bloqueio na IA. Dados inseridos direto."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from adspy.api.routes._sensitive_query import clear_facets_cache
from adspy.api.routes.creatives import today
from adspy.jobs.scheduler import set_setting
from adspy.lexicon import store
from adspy.modeling import opportunity_ai as oai
from adspy.models import (
    AiResult,
    CollectRun,
    ConceptMarket,
    Creative,
    CreativeSensitive,
    Keyword,
    LandingPage,
    LexiconTerm,
    Page,
    Product,
)

GRADE = "/api/sensitive/creatives"
FACETAS = "/api/sensitive/facets"

_seq = {"n": 0}


@pytest.fixture(autouse=True)
def _caches_limpos():
    """Facetas e léxico em memória não passam de um teste para outro."""
    clear_facets_cache()
    store.clear_cache()
    yield
    clear_facets_cache()
    store.clear_cache()


def make_page(db, name="Loja A", **kw) -> Page:
    _seq["n"] += 1
    page = Page(page_id=f"sp{_seq['n']}", name=name, **kw)
    db.add(page)
    db.flush()
    return page


def make_creative(db, page=None, **kw) -> Creative:
    _seq["n"] += 1
    page = page or make_page(db)
    dados = {
        "creative_key": f"skey{_seq['n']}",
        "page_id": page.id,
        "display_format": "video",
        "destination": "site",
        "qualified": True,
        "countries": ["BR"],
        "start_date": today() - timedelta(days=10),
        "body_text": "Texto do anúncio",
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def classificar(db, creative, **kw) -> CreativeSensitive:
    dados = {
        "creative_id": creative.id,
        "niches": ["desempenho_masculino"],
        "subniches": [],
        "score": 0.9,
        "status": "sensivel",
        "lexicon_version": 1,
    }
    dados.update(kw)
    dados.setdefault("primary_niche", (dados["niches"] or [None])[0])
    cs = CreativeSensitive(**dados)
    db.add(cs)
    db.flush()
    return cs


def sens(db, page=None, cs=None, **kw) -> Creative:
    """Criativo já classificado (`cs` = campos de `creative_sensitive`)."""
    c = make_creative(db, page, **kw)
    classificar(db, c, **(cs or {}))
    return c


def termo(db, **kw) -> LexiconTerm:
    dados = {
        "dimension": "nicho",
        "niche": "emagrecimento",
        "key": "truques_receitas",
        "lang": "pt",
        "term": "truque",
        "display": "Truque",
        "kind": "truque",
        "weight": 0.6,
    }
    dados.update(kw)
    t = LexiconTerm(**dados)
    db.add(t)
    db.flush()
    return t


def ids(resp) -> list[int]:
    assert resp.status_code == 200, resp.text
    return [i["id"] for i in resp.json()["items"]]


def contagem(valores: list[dict]) -> dict[str, int]:
    return {v["value"]: v["count"] for v in valores}


# ------------------------------------------------------------------ grade


def test_grade_vazia(client):
    resp = client.get(GRADE)
    assert resp.status_code == 200
    assert resp.json() == {"items": [], "total": 0, "page": 1, "page_size": 40}


def test_padrao_so_sensivel_ativo_e_qualificado_ou_acompanhado(client, db_session):
    ok = sens(db_session)
    seguido = sens(db_session, qualified=False, destination="whatsapp", sens_tracked=True)
    sens(db_session, qualified=False, destination="whatsapp")
    sens(db_session, is_active=False)
    sens(db_session, cs={"status": "duvidoso", "score": 0.4})
    sens(db_session, cs={"status": "fora", "niches": [], "score": 0})
    make_creative(db_session)  # sem classificação
    db_session.commit()
    resp = client.get(GRADE)
    assert sorted(ids(resp)) == sorted([ok.id, seguido.id])
    assert resp.json()["total"] == 2


def test_status_atividade_e_valores_invalidos(client, db_session):
    s = sens(db_session)
    d = sens(db_session, cs={"status": "duvidoso", "score": 0.4})
    parado = sens(db_session, is_active=False)
    db_session.commit()
    assert ids(client.get(GRADE + "?status=duvidoso")) == [d.id]
    assert sorted(ids(client.get(GRADE + "?status=sensivel&status=duvidoso"))) == sorted(
        [s.id, d.id]
    )
    assert sorted(ids(client.get(GRADE + "?status=sensivel,duvidoso"))) == sorted([s.id, d.id])
    assert ids(client.get(GRADE + "?activity=inactive")) == [parado.id]
    assert sorted(ids(client.get(GRADE + "?activity=all"))) == sorted([s.id, parado.id])

    fora = client.get(GRADE + "?status=fora")
    assert fora.status_code == 422 and "status" in fora.json()["detail"]
    midia = client.get(GRADE + "?media_type=gif")
    assert midia.status_code == 422 and "media_type" in midia.json()["detail"]
    for ruim in ("sort=xyz", "tab=xyz", "market=xyz", "page_size=101", "min_score=2",
                 "max_reg_risk=xyz", "new_since=xyz"):
        assert client.get(f"{GRADE}?{ruim}").status_code == 422, ruim


def test_abas_e_mercado(client, db_session):
    dm = sens(db_session, cs={"niches": ["desempenho_masculino"]})
    calv = sens(db_session, countries=["US"], cs={"niches": ["calvicie"]})
    dor = sens(db_session, countries=["BR", "MX"], cs={"niches": ["dor_articulacoes"]})
    misto = sens(db_session, countries=["MX"], cs={"niches": ["emagrecimento", "pele"]})
    db_session.commit()

    def q(params: str) -> list[int]:
        return sorted(ids(client.get(f"{GRADE}?{params}")))

    assert q("tab=calvicie") == [calv.id]
    assert q("tab=emagrecimento") == [misto.id]
    assert q("tab=outros") == sorted([dor.id, misto.id])  # tem nicho fora dos 3 prioritários
    assert q("tab=todos") == sorted([dm.id, calv.id, dor.id, misto.id])
    assert q("market=br") == sorted([dm.id, dor.id])
    assert q("market=exterior") == sorted([calv.id, dor.id, misto.id])
    assert q("market=br&countries=MX") == [dor.id]


def test_filtros_das_dimensoes_e_nao_modelar(client, db_session):
    a = sens(db_session, cs={
        "niches": ["calvicie"], "subniches": ["barba"], "concepts": ["minoxidil"],
        "funnel_type": "vsl", "reg_risk": "baixo", "hooks": ["noticia"], "formats": ["ugc"],
        "ingredients": ["cafeina"], "offer_flags": ["frete_gratis"], "audience": ["homens_40"],
    })
    b = sens(db_session, cs={
        "niches": ["calvicie"], "subniches": ["calvicie_masculina"],
        "risk_flags": ["promessa_cura"], "reg_risk": "alto", "do_not_model": True,
        "funnel_type": "loja",
    })
    c = sens(db_session, cs={
        "niches": ["emagrecimento"], "risk_flags": ["antes_depois"], "reg_risk": "medio",
        "obfuscated": True,
    })
    db_session.commit()

    def q(params: str = "") -> list[int]:
        return sorted(ids(client.get(f"{GRADE}?{params}")))

    assert q("niche=calvicie") == sorted([a.id, b.id])
    assert q("subniche=barba") == [a.id]
    assert q("concept=minoxidil") == [a.id]
    assert q("risk=promessa_cura&risk=antes_depois") == sorted([b.id, c.id])
    assert q("funnel=vsl") == [a.id]
    assert q("max_reg_risk=medio") == sorted([a.id, c.id])
    assert q("max_reg_risk=baixo") == [a.id]
    assert q("obfuscated=true") == [c.id]
    assert q("hook=noticia&format=ugc&ingredient=cafeina&offer=frete_gratis&audience=homens_40") \
        == [a.id]
    assert q("min_score=0.95") == []
    assert q("hide_do_not_model=true") == sorted([a.id, c.id])

    # a configuração esconde por padrão; o parâmetro explícito manda
    set_setting(db_session, "sensitive_classify", {"hide_do_not_model": True})
    db_session.commit()
    assert q() == sorted([a.id, c.id])
    assert q("hide_do_not_model=false") == sorted([a.id, b.id, c.id])


def test_idioma_busca_e_tipo_de_midia(client, db_session):
    v = sens(db_session, language="pt", display_format="VIDEO", body_text="Pílula azul natural")
    i = sens(db_session, language="es", display_format="IMAGE", body_text="Pastilla para el pelo")
    car = sens(db_session, language="en", display_format="CAROUSEL", body_text="Hair pills")
    db_session.commit()

    def q(params: str) -> list[int]:
        return sorted(ids(client.get(f"{GRADE}?{params}")))

    assert q("lang=PT") == [v.id]
    assert q("media_type=imagem") == [i.id]
    assert q("media_type=video&media_type=carrossel") == sorted([v.id, car.id])
    assert q("q=pastilla") == [i.id]


def test_ordem_e_paginacao(client, db_session):
    baixo = sens(db_session, score=10, active_ads=5)
    alto = sens(db_session, score=90, active_ads=1)
    medio = sens(db_session, score=50, active_ads=3)
    db_session.commit()
    assert ids(client.get(GRADE)) == [alto.id, medio.id, baixo.id]
    assert ids(client.get(GRADE + "?sort=variacoes")) == [baixo.id, medio.id, alto.id]
    resp = client.get(GRADE + "?page_size=1&page=2")
    assert ids(resp) == [medio.id]
    assert resp.json()["total"] == 3 and resp.json()["page_size"] == 1


def test_bloco_sensitive_no_cartao(client, db_session):
    pagina = make_page(db_session, sens_ads=7, tracking="auto")
    sens(db_session, pagina, cs={
        "niches": ["desempenho_masculino"], "subniches": ["disfuncao_eretil"],
        "primary_subniche": "disfuncao_eretil", "scores": {"desempenho_masculino": 0.9},
        "risk_flags": ["antes_depois", "promessa_cura"], "reg_risk": "alto",
        "do_not_model": True, "ocr_text": "texto da imagem",
        "matched": [
            {"term": "cura definitiva", "field": "ad", "weight": 1, "dimension": "risco",
             "key": "promessa_cura", "kind": "forte"},
            {"term": "impotencia", "field": "ad", "weight": 1.0, "dimension": "nicho",
             "niche": "desempenho_masculino", "key": "disfuncao_eretil", "kind": "forte"},
        ],
    })
    db_session.commit()
    item = client.get(GRADE).json()["items"][0]
    assert item["page_sens_ads"] == 7 and item["page_tracking"] == "auto"
    s = item["sensitive"]
    assert s["status"] == "sensivel" and s["primary_subniche"] == "disfuncao_eretil"
    assert s["scores"] == {"desempenho_masculino": pytest.approx(0.9)}
    # ordem das bandeiras: a do FLAG_ORDER (a mais grave primeiro)
    assert [f["flag"] for f in s["risk_flags"]] == ["promessa_cura", "antes_depois"]
    cura, antes = s["risk_flags"]
    assert cura["level"] == "alto" and cura["blocks"] is True
    assert cura["terms"] == ["cura definitiva"] and cura["label"] == "promessa de cura"
    assert antes["level"] == "medio" and antes["blocks"] is False and antes["terms"] == []
    assert s["do_not_model"] is True and s["do_not_model_reasons"] == ["promessa de cura"]
    assert s["has_ocr"] is True and s["method"] == "regra"
    assert [m["term"] for m in s["matched"]] == ["cura definitiva", "impotencia"]


# ------------------------------------------------------------------ facetas


def test_facetas_contam_e_ignoram_o_proprio_grupo(client, db_session):
    sens(db_session, language="pt", cs={
        "niches": ["calvicie"], "risk_flags": ["promessa_cura"], "do_not_model": True,
    })
    sens(db_session, countries=["US", "MX"], language="en",
         cs={"niches": ["emagrecimento"], "obfuscated": True})
    sens(db_session, language="pt", cs={"niches": ["dor_articulacoes"]})
    sens(db_session, cs={"status": "duvidoso", "niches": ["calvicie"], "score": 0.4})
    sens(db_session, first_seen_at=datetime.now(UTC) - timedelta(days=20),
         cs={"niches": ["calvicie"]})
    db_session.commit()

    f = client.get(FACETAS).json()
    assert f["total"] == 4  # o duvidoso fica de fora do padrão
    assert f["cached"] is False and f["generated_at"]
    assert f["market"] == {"br": 3, "exterior": 1, "tudo": 4}
    assert f["tabs"] == {
        "desempenho_masculino": 0, "calvicie": 2, "emagrecimento": 1, "outros": 1, "todos": 4,
    }
    g = f["groups"]
    assert contagem(g["status"]) == {"sensivel": 4, "duvidoso": 1}
    assert contagem(g["niche"]) == {"calvicie": 2, "emagrecimento": 1, "dor_articulacoes": 1}
    assert contagem(g["country"]) == {"BR": 3, "US": 1, "MX": 1}
    assert contagem(g["lang"]) == {"pt": 2, "en": 1}
    assert contagem(g["risk"]) == {"promessa_cura": 1}
    assert contagem(g["reg_risk"]) == {"baixo": 4}
    assert g["new_since"] == [
        {"value": "hoje", "count": 3}, {"value": "7d", "count": 3}, {"value": "30d", "count": 4},
    ]
    assert f["toggles"]["do_not_model"] == 1 and f["toggles"]["obfuscated"] == 1
    assert set(f["toggles"]) == {"do_not_model", "obfuscated", "cloaker", "has_vsl", "growing"}

    # com nicho escolhido: a faceta de nicho continua mostrando os outros; a de país se filtra
    f = client.get(FACETAS + "?niche=calvicie").json()
    assert f["total"] == 2
    assert contagem(f["groups"]["niche"])["emagrecimento"] == 1
    assert contagem(f["groups"]["country"]) == {"BR": 2}
    assert f["tabs"]["todos"] == 4  # as abas ignoram o filtro de nicho

    # com mercado escolhido: o mercado continua inteiro, o total cai
    f = client.get(FACETAS + "?market=br").json()
    assert f["total"] == 3 and f["market"] == {"br": 3, "exterior": 1, "tudo": 4}
    assert client.get(FACETAS + "?status=fora").status_code == 422


def test_facetas_em_cache_e_limpas_pela_correcao(client, db_session):
    c = sens(db_session)
    db_session.commit()
    assert client.get(FACETAS).json()["cached"] is False
    segunda = client.get(FACETAS).json()
    assert segunda["cached"] is True and segunda["total"] == 1
    resp = client.post(
        f"/api/sensitive/creatives/{c.id}/feedback", json={"verdict": "nao_sensivel"}
    )
    assert resp.status_code == 200, resp.text
    depois = client.get(FACETAS).json()
    assert depois["cached"] is False and depois["total"] == 0


# ------------------------------------------------------------------ ofertas e anunciantes


def test_ofertas_agrupam_por_produto_ou_pagina_de_venda(client, db_session):
    lp = LandingPage(url_key="lp1", first_url="https://loja.com/p", domain="loja.com",
                     checkout="hotmart")
    lp2 = LandingPage(url_key="lp2", first_url="https://outra.com/x", domain="outra.com",
                      store_platform="shopify")
    db_session.add_all([lp, lp2])
    db_session.flush()
    prod = Product(product_key="pk1", domain="loja.com", landing_page_id=lp.id,
                   price_brl=Decimal("197"), title="Cápsula X")
    db_session.add(prod)
    db_session.flush()
    p1, p2 = make_page(db_session), make_page(db_session, "Loja B")
    sens(db_session, p1, product_id=prod.id, landing_page_id=lp.id, score=30,
         cs={"niches": ["calvicie"], "funnel_type": "vsl"})
    top = sens(db_session, p2, product_id=prod.id, landing_page_id=lp.id, score=80,
               countries=["US"], active_ads=4,
               cs={"niches": ["calvicie"], "funnel_type": "vsl", "do_not_model": True})
    so_lp = sens(db_session, p1, landing_page_id=lp2.id, cs={"niches": ["emagrecimento"]})
    sens(db_session, p1)  # sem produto e sem página de venda: fica de fora
    db_session.commit()

    body = client.get("/api/sensitive/offers").json()
    assert body["total"] == 2
    primeira, segunda = body["items"]
    assert primeira["key"] == f"p:{prod.id}"
    assert primeira["creatives"] == 2 and primeira["advertisers"] == 2
    assert primeira["active_ads"] == 5 and primeira["top_creative_id"] == top.id
    assert primeira["price_brl"] == 197 and primeira["checkout"] == "hotmart"
    assert primeira["product"]["id"] == prod.id and primeira["landing"]["id"] == lp.id
    assert sorted(primeira["countries"]) == ["BR", "US"]
    assert primeira["niches"] == ["calvicie"] and primeira["funnel_types"] == ["vsl"]
    assert primeira["do_not_model"] is True
    assert segunda["key"] == f"l:{lp2.id}" and segunda["product"] is None
    assert segunda["checkout"] == "shopify" and segunda["top_creative_id"] == so_lp.id
    assert segunda["do_not_model"] is False

    filtrado = client.get("/api/sensitive/offers?niche=emagrecimento").json()
    assert [i["key"] for i in filtrado["items"]] == [f"l:{lp2.id}"]
    assert client.get("/api/sensitive/offers?sort=xyz").status_code == 422


def test_anunciantes(client, db_session):
    forte = make_page(db_session, "Forte", sens_ads=10, sens_niches=["calvicie"], tracking="auto")
    fraco = make_page(db_session, "Fraco", sens_ads=1)
    sens(db_session, forte, score=10, countries=["BR", "US"])
    top = sens(db_session, forte, score=60, countries=["US"])
    sens(db_session, fraco, active_ads=9)
    db_session.commit()

    body = client.get("/api/sensitive/advertisers").json()
    assert body["total"] == 2
    assert [i["page"]["id"] for i in body["items"]] == [forte.id, fraco.id]
    um = body["items"][0]
    assert um["creatives"] == 2 and um["sens_ads"] == 10 and um["countries"] == ["US", "BR"]
    assert um["top_creative_id"] == top.id and um["tracking"] == "auto"
    assert um["sens_niches"] == ["calvicie"] and um["page"]["name"] == "Forte"
    ativos = client.get("/api/sensitive/advertisers?sort=ativos").json()
    assert [i["page"]["id"] for i in ativos["items"]] == [fraco.id, forte.id]
    assert client.get("/api/sensitive/advertisers?sort=xyz").status_code == 422


# ------------------------------------------------------------------ ângulos


def test_angulos(client, db_session):
    termo(db_session, concept="gelatina", term="truque da gelatina", display="Truque da gelatina")
    termo(db_session, concept="gelatina", term="gelatin trick", display="Gelatin trick", lang="en")
    termo(db_session, concept="sal_azul", term="sal azul", display="Sal azul", kind="produto",
          niche="desempenho_masculino", key="disfuncao_eretil", weight=1.0)
    termo(db_session, concept="tadalafila", term="tadalafila", display="Tadalafila",
          kind="remedio", niche="desempenho_masculino", key="disfuncao_eretil", weight=1.0)
    termo(db_session, concept="desligado", term="velho", display="Velho", active=False)
    sens(db_session, countries=["US", "MX"], active_ads=3,
         cs={"concepts": ["gelatina", "tadalafila"]})
    sens(db_session, countries=["US"], cs={"concepts": ["gelatina"]})
    sens(db_session, cs={"concepts": ["sal_azul", "desligado"]})
    db_session.commit()

    body = client.get("/api/sensitive/angles").json()
    assert body["total"] == 2
    gel, sal = body["items"]
    assert gel["concept"] == "gelatina" and gel["label"] == "Truque da gelatina"
    assert gel["kind"] == "truque" and gel["niche"] == "emagrecimento"
    assert gel["creatives"] == 2 and gel["active_ads"] == 4 and gel["pages"] == 2
    assert gel["new_7d"] == 2 and gel["prev_7d"] == 0 and gel["growth_7d_pct"] is None
    assert gel["countries"] == [
        {"country": "US", "creatives": 2}, {"country": "MX", "creatives": 1},
    ]
    assert sal["concept"] == "sal_azul" and sal["label"] == "Sal azul" and sal["kind"] == "produto"

    remedios = client.get("/api/sensitive/angles?kinds=remedio").json()
    assert [i["concept"] for i in remedios["items"]] == ["tadalafila"]
    assert client.get("/api/sensitive/angles?niche=calvicie").json() == {"items": [], "total": 0}
    ruim = client.get("/api/sensitive/angles?kinds=xyz")
    assert ruim.status_code == 422 and "kinds" in ruim.json()["detail"]


# ------------------------------------------------------------------ lá fora x Brasil


def test_gaps_vazio_e_status_invalido(client):
    assert client.get("/api/sensitive/gaps").json() == {
        "items": [], "total": 0, "updated_at": None,
    }
    ruim = client.get("/api/sensitive/gaps?status=xyz")
    assert ruim.status_code == 422 and "status" in ruim.json()["detail"]


def test_gaps_com_exemplos(client, db_session):
    hoje = today()
    termo(db_session, concept="gelatina", term="truque da gelatina", display="Truque da gelatina")
    db_session.add_all([
        ConceptMarket(concept="gelatina", niche="emagrecimento", country="US", ads_active=8,
                      creatives=8, pages=3, first_seen=hoje - timedelta(days=90), last_seen=hoje),
        ConceptMarket(concept="gelatina", niche="emagrecimento", country="MX", ads_active=5,
                      creatives=5, pages=2, first_seen=hoje - timedelta(days=80), last_seen=hoje),
        ConceptMarket(concept="sal_azul", niche="desempenho_masculino", country="BR",
                      ads_active=3, creatives=3, pages=1, first_seen=hoje - timedelta(days=100),
                      last_seen=hoje),
        ConceptMarket(concept="sal_azul", niche="desempenho_masculino", country="US",
                      ads_active=2, creatives=2, pages=1, first_seen=hoje - timedelta(days=100),
                      last_seen=hoje),
    ])
    fora = sens(db_session, countries=["US"], title="Gelatin trick",
                cs={"concepts": ["gelatina"], "niches": ["emagrecimento"]})
    sens(db_session, cs={"concepts": ["gelatina"]})  # do Brasil: não serve de exemplo de "só fora"
    db_session.commit()

    body = client.get("/api/sensitive/gaps").json()
    assert body["total"] == 2 and body["updated_at"] is not None
    por = {i["concept"]: i for i in body["items"]}
    gel = por["gelatina"]
    assert gel["status"] == "so_fora" and gel["label"] == "Truque da gelatina"
    assert gel["abroad_ads_active"] == 13 and gel["abroad_countries"] == ["US", "MX"]
    assert gel["examples"] == [fora.id]
    cartao = gel["example_cards"][0]
    assert cartao["id"] == fora.id and cartao["countries"] == ["US"]
    assert cartao["title"] == "Gelatin trick" and cartao["page_name"] == "Loja A"
    sal = por["sal_azul"]
    assert sal["status"] == "presente" and sal["label"] == "sal azul"  # sem termo no léxico

    so = client.get("/api/sensitive/gaps?status=so_fora").json()
    assert [i["concept"] for i in so["items"]] == ["gelatina"] and so["total"] == 1
    assert client.get("/api/sensitive/gaps?niche=desempenho_masculino").json()["total"] == 1
    sem = client.get("/api/sensitive/gaps?examples=0").json()
    assert all(i["examples"] == [] and i["example_cards"] == [] for i in sem["items"])


# ------------------------------------------------------------------ cobertura


def test_cobertura(client, db_session):
    kw = Keyword(term="calvicie", country="BR", language="pt", sens_niche="calvicie")
    kw_us = Keyword(term="hair loss", country="US", language="en", sens_niche="calvicie",
                    active=False)
    kw_dm = Keyword(term="impotencia", country="BR", language="pt",
                    sens_niche="desempenho_masculino")
    db_session.add_all([kw, kw_us, kw_dm])
    db_session.flush()
    db_session.add_all([
        CollectRun(kind="keyword", keyword_id=kw.id, country="BR", status="ok", ads_seen=40),
        CollectRun(kind="keyword", keyword_id=kw.id, country="BR", status="ok", ads_seen=10,
                   started_at=datetime.now(UTC) - timedelta(hours=48)),
    ])
    db_session.commit()

    body = client.get("/api/sensitive/coverage").json()
    assert body["niches"] == ["desempenho_masculino", "calvicie"]  # ordem dos prioritários
    assert body["countries"] == ["BR", "US"]  # Brasil primeiro
    cel = {(c["niche"], c["country"]): c for c in body["cells"]}
    assert cel[("calvicie", "BR")]["keywords_active"] == 1
    assert cel[("calvicie", "BR")]["runs"] == 1 and cel[("calvicie", "BR")]["ads_seen"] == 40
    assert cel[("calvicie", "US")]["keywords_paused"] == 1
    tres_dias = client.get("/api/sensitive/coverage?hours=72").json()
    cel = {(c["niche"], c["country"]): c for c in tres_dias["cells"]}
    assert cel[("calvicie", "BR")]["runs"] == 2 and cel[("calvicie", "BR")]["ads_seen"] == 50
    assert client.get("/api/sensitive/coverage?hours=0").status_code == 422


# ------------------------------------------------------------------ correção manual


def test_correcao_certo_confirma(client, db_session):
    pagina = make_page(db_session)
    c = sens(db_session, pagina, cs={"score": 0.5, "status": "duvidoso", "niches": ["calvicie"]})
    db_session.commit()
    resp = client.post(f"/api/sensitive/creatives/{c.id}/feedback", json={"verdict": "certo"})
    assert resp.status_code == 200, resp.text
    card = resp.json()
    s = card["sensitive"]
    assert card["id"] == c.id
    assert s["status"] == "sensivel" and s["score"] == 1.0 and s["niches"] == ["calvicie"]
    assert s["method"] == "manual" and s["user_verdict"] == "certo"
    assert card["page_sens_ads"] == 1  # a contagem do anunciante foi refeita
    assert db_session.get(Page, pagina.id).sens_niches == ["calvicie"]
    assert ids(client.get(GRADE)) == [c.id]


def test_correcao_nicho_errado_troca_o_nicho(client, db_session):
    c = sens(db_session, cs={"niches": ["calvicie"], "subniches": ["barba"]})
    termo(db_session, niche="nicho_novo", key="sub_novo", term="coisa nova", kind="forte",
          weight=1.0)
    db_session.commit()
    url = f"/api/sensitive/creatives/{c.id}/feedback"

    sem_nicho = client.post(url, json={"verdict": "nicho_errado"})
    assert sem_nicho.status_code == 422 and sem_nicho.json()["detail"] == "Informe o nicho."
    resp = client.post(url, json={
        "verdict": "nicho_errado", "niche": "emagrecimento", "subniche": "glp1_canetas",
    })
    assert resp.status_code == 200, resp.text
    s = resp.json()["sensitive"]
    assert s["niches"] == ["emagrecimento"] and s["subniches"] == ["glp1_canetas"]
    assert s["primary_niche"] == "emagrecimento" and s["primary_subniche"] == "glp1_canetas"
    assert s["scores"] == {"emagrecimento": 1.0} and s["user_verdict"] == "nicho_errado"

    # nicho que só existe no léxico também vale
    novo = client.post(url, json={
        "verdict": "nicho_errado", "niche": "nicho_novo", "subniche": "sub_novo",
    })
    assert novo.status_code == 200 and novo.json()["sensitive"]["niches"] == ["nicho_novo"]

    erros = [
        ({"verdict": "nicho_errado", "niche": "inexistente"}, "Nicho desconhecido"),
        ({"verdict": "certo", "subniche": "barba"}, "Informe o nicho do subnicho"),
        ({"verdict": "nicho_errado", "niche": "calvicie", "subniche": "glp1_canetas"},
         "não é do nicho"),
    ]
    for corpo, texto in erros:
        r = client.post(url, json=corpo)
        assert r.status_code == 422 and texto in r.json()["detail"], corpo
    assert client.post(url, json={"verdict": "talvez"}).status_code == 422
    nao_achou = client.post("/api/sensitive/creatives/999999/feedback", json={"verdict": "certo"})
    assert nao_achou.status_code == 404 and nao_achou.json()["detail"] == "Criativo não encontrado."


def test_correcao_nao_sensivel_tira_da_grade(client, db_session):
    pagina = make_page(db_session, sens_ads=1, sens_niches=["desempenho_masculino"])
    c = sens(db_session, pagina)
    db_session.commit()
    resp = client.post(f"/api/sensitive/creatives/{c.id}/feedback",
                       json={"verdict": "nao_sensivel"})
    assert resp.status_code == 200, resp.text
    s = resp.json()["sensitive"]
    assert s["status"] == "fora" and s["niches"] == [] and s["score"] == 0
    assert s["primary_niche"] is None and s["user_verdict"] == "nao_sensivel"
    assert resp.json()["page_sens_ads"] == 0
    assert ids(client.get(GRADE)) == []


def test_correcao_de_criativo_sem_classificacao(client, db_session):
    c = make_creative(db_session)
    db_session.commit()
    url = f"/api/sensitive/creatives/{c.id}/feedback"
    sem_nicho = client.post(url, json={"verdict": "certo"})
    assert sem_nicho.status_code == 422 and sem_nicho.json()["detail"] == "Informe o nicho."
    assert db_session.scalar(select(func.count()).select_from(CreativeSensitive)) == 0
    resp = client.post(url, json={"verdict": "certo", "niche": "calvicie"})
    assert resp.status_code == 200, resp.text
    s = resp.json()["sensitive"]
    assert s["status"] == "sensivel" and s["niches"] == ["calvicie"] and s["method"] == "manual"
    assert ids(client.get(GRADE)) == [c.id]


# ------------------------------------------------------------------ dossiê e IA


def test_dossie_traz_o_bloco_sensitive(client, db_session):
    livre = make_creative(db_session)
    c = sens(db_session, cs={"niches": ["calvicie"], "risk_flags": ["celebridade"],
                             "do_not_model": True})
    db_session.commit()
    assert client.get(f"/api/creatives/{livre.id}").json()["sensitive"] is None
    s = client.get(f"/api/creatives/{c.id}").json()["sensitive"]
    assert s["niches"] == ["calvicie"] and s["status"] == "sensivel"
    assert s["do_not_model_reasons"] == ["uso de pessoa pública"]


def test_resultados_da_ia_escondem_a_traducao_do_nao_modelar(client, db_session):
    bloqueado = sens(db_session, cs={"risk_flags": ["promessa_cura"], "do_not_model": True})
    livre = make_creative(db_session)
    for alvo in (bloqueado, livre):
        db_session.add(AiResult(
            subject_type="creative", subject_id=alvo.id, task=oai.TASK_TRANSLATE,
            prompt_version="v", input_hash="h", output={"texto": "cópia"}, cost_usd=Decimal("0"),
        ))
    db_session.commit()

    r = client.get(f"/api/ai/results?subject_type=creative&subject_id={bloqueado.id}").json()
    assert r["blocked"]["blocked"] == "do_not_model"
    assert r["blocked"]["reasons"] == ["promessa de cura"]
    assert "não pode ser copiado" in r["blocked"]["detail"]
    traducao = next(i for i in r["items"] if i["task"] == oai.TASK_TRANSLATE)
    assert traducao["hidden"] is True and traducao["output"] is None

    r = client.get(f"/api/ai/results?subject_type=creative&subject_id={livre.id}").json()
    assert r["blocked"] is None
    traducao = next(i for i in r["items"] if i["task"] == oai.TASK_TRANSLATE)
    assert traducao["hidden"] is False and traducao["output"] == {"texto": "cópia"}
