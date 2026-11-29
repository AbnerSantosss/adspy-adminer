"""Rotas de oportunidade, precificação e resultados de campanha (plano v4, T1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from adspy.api.routes.creatives import today
from adspy.models import AiResult, CampaignResult, Creative, Page, Product
from adspy.pricing import calc

_seq = {"n": 0}

UPS = [{"key": "longevity", "label": "Longevidade", "delta": 8.0,
        "explain": "No ar há 40 dias"}]
DOWNS = [{"key": "saturation", "label": "Saturação", "delta": -4.0,
          "explain": "Muitas páginas no Brasil"}]


def _page(db) -> Page:
    _seq["n"] += 1
    p = Page(page_id=f"ap{_seq['n']}", name="Loja")
    db.add(p)
    db.flush()
    return p


def _creative(db, prod, **kw) -> Creative:
    _seq["n"] += 1
    dados = {
        "creative_key": f"ak{_seq['n']}",
        "page_id": _page(db).id,
        "product_id": prod.id if prod is not None else None,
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


def scored(db, opportunity: float | None = 72.0, price_brl: float | None = 149.9, **kw):
    """Produto com criativo qualificado e nota de oportunidade já gravada."""
    _seq["n"] += 1
    pricing = calc.compute(price_brl, kw.pop("pricing_input", {}), None)
    dados = {
        "product_key": f"op{_seq['n']}.com/p",
        "domain": f"op{_seq['n']}.com",
        "title": f"Produto {_seq['n']}",
        "category": "calvicie",
        "countries": ["BR"],
        "price": Decimal(str(price_brl)) if price_brl is not None else None,
        "currency": "BRL" if price_brl is not None else None,
        "price_brl": Decimal(str(price_brl)) if price_brl is not None else None,
        "pricing": pricing,
        "opportunity": opportunity,
        "opp_confidence": 0.7,
        "evidence_level": "sinal",
        "br_fit": 0.8,
        "saturation": 0.3,
        "reg_risk": "baixo",
        "pages_count": 3,
        "opp_breakdown": {
            "score": opportunity, "confidence": 0.7, "evidence_level": "sinal",
            "factors": [{"key": "longevity", "label": "Longevidade", "weight": 15,
                         "value": 40, "factor": 0.9, "points": 13.5, "delta": 8.0,
                         "estimated": False, "explain": "No ar há 40 dias"}],
            "ups": UPS, "downs": DOWNS,
            "inputs": {"pages": 4, "price_estimated": False,
                       "br_fit_reasons": ["+ público no Brasil"], "reg_risk_terms": []},
        },
        "opp_scored_at": datetime(2026, 10, 15, tzinfo=UTC),
    }
    dados.update(kw)
    p = Product(**dados)
    db.add(p)
    db.flush()
    _creative(db, p)
    return p


def _ai(db, prod, task, output, *, status="ok", minutos=0):
    r = AiResult(
        subject_type="product", subject_id=prod.id, task=task, prompt_version="v1",
        input_hash=f"h{_seq['n']}{minutos}{status}", status=status, output=output,
        model="modelo-x", created_at=datetime(2026, 10, 15, 12, minutos, tzinfo=UTC),
    )
    db.add(r)
    db.flush()
    return r


def ids(r):
    assert r.status_code == 200, r.text
    return [i["id"] for i in r.json()["items"]]


# ------------------------------------------------------------------ recomendados


def test_recommended_nao_cai_no_detalhe_do_produto(client, db_session):
    p = scored(db_session)
    r = client.get("/api/products/recommended")
    assert ids(r) == [p.id]
    item = r.json()["items"][0]
    assert item["category"] == "calvicie" and item["category_label"]
    assert item["main_creative"]["id"] > 0
    assert item["opportunity"] == 72.0 and item["confidence"] == 0.7
    assert item["ups"][0]["key"] == "longevity" and item["downs"][0]["delta"] == -4.0
    assert item["competition"] == 4
    assert item["price_brl"] == 149.9 and item["currency"] == "BRL"
    assert item["pricing"]["cpa_max"] == p.pricing["cpa_max"]
    assert item["pricing"]["viable"] is True
    assert item["verdict"]["verdict"] == "modelar"
    assert item["ai_verdict"] is None
    # o detalhe do produto continua validando o id
    assert client.get("/api/products/abc").status_code == 422
    assert client.get(f"/api/products/{p.id}").status_code == 200


def test_recommended_piso_padrao_e_min_opportunity(client, db_session):
    alto = scored(db_session, 80)
    medio = scored(db_session, 56)
    baixo = scored(db_session, 40)
    scored(db_session, None)  # sem nota nunca entra
    assert ids(client.get("/api/products/recommended")) == [alto.id, medio.id]
    r = client.get("/api/products/recommended", params={"min_opportunity": 0})
    assert ids(r) == [alto.id, medio.id, baixo.id]
    assert r.json()["total"] == 3
    r = client.get("/api/products/recommended", params={"min_opportunity": 0, "page_size": 1,
                                                        "page": 2})
    assert ids(r) == [medio.id]


def test_recommended_filtros(client, db_session):
    a = scored(db_session, 80, category="calvicie", evidence_level="comprovada")
    b = scored(db_session, 75, category="pet", reg_risk="medio", br_fit=0.3, saturation=0.9)
    c = scored(db_session, 70, category="beleza", price_brl=None, reg_risk="alto",
               countries=["MX"])
    d = scored(db_session, 65, category="beleza", is_noise=True, noise_reason="Catálogo")
    base = "/api/products/recommended"
    assert ids(client.get(base, params={"category": "calvicie,pet"})) == [a.id, b.id]
    assert ids(client.get(base, params={"evidence": "comprovada"})) == [a.id]
    # o risco regulatório não filtra mais: o parâmetro antigo é ignorado
    assert ids(client.get(base, params={"max_risk": "baixo"})) == ids(client.get(base))
    assert {b.id, c.id} <= set(ids(client.get(base)))
    assert ids(client.get(base, params={"min_br_fit": 0.5})) == [a.id, c.id]
    assert ids(client.get(base, params={"max_saturation": 0.5})) == [a.id, c.id]
    assert ids(client.get(base, params={"has_price": False})) == [c.id]
    assert ids(client.get(base, params={"min_price_brl": 100, "max_price_brl": 200})) == [
        a.id, b.id,
    ]
    assert ids(client.get(base, params={"min_cpa_max": 1})) == [a.id, b.id]
    assert ids(client.get(base, params={"country": "MX"})) == [c.id]
    # ruído sai por padrão
    assert d.id not in ids(client.get(base))
    assert d.id in ids(client.get(base, params={"exclude_noise": False}))
    r = client.get(base, params={"category": "inventada"})
    assert r.status_code == 422 and "Categoria desconhecida" in r.json()["detail"]
    assert client.get(base, params={"evidence": "talvez"}).status_code == 422
    assert client.get(base, params={"sort": "inventado"}).status_code == 422


def test_recommended_ordenacao(client, db_session):
    a = scored(db_session, 80, saturation=0.8, price_brl=199.9)
    b = scored(db_session, 60, saturation=0.1, price_brl=99.9)
    base = "/api/products/recommended"
    assert ids(client.get(base, params={"sort": "saturation"})) == [b.id, a.id]
    assert ids(client.get(base, params={"sort": "price_brl"})) == [b.id, a.id]
    assert ids(client.get(base, params={"sort": "cpa_max"})) == [a.id, b.id]
    assert ids(client.get(base)) == [a.id, b.id]


def test_recommended_veredito_da_ia(client, db_session):
    p = scored(db_session)
    _ai(db_session, p, "opportunity_verdict", {"verdict": "validar", "label": "Velho"}, minutos=1)
    _ai(db_session, p, "opportunity_verdict", {
        "verdict": "modelar", "label": "Modelar já", "reasons": ["Escala"], "risks": ["Frete"],
        "br_potential": "alto", "br_adaptation": "Trocar a oferta", "confidence": 0.8,
    }, minutos=5)
    _ai(db_session, p, "opportunity_verdict", {"verdict": "descartar"}, status="erro", minutos=9)
    v = client.get("/api/products/recommended").json()["items"][0]["ai_verdict"]
    assert v["verdict"] == "modelar" and v["label"] == "Modelar já"
    assert v["reasons"] == ["Escala"] and v["risks"] == ["Frete"]
    assert v["confidence"] == 0.8 and v["model"] == "modelo-x"


# ------------------------------------------------------------------ detalhe da oportunidade


def test_opportunity_detail(client, db_session):
    p = scored(db_session, 61, reg_risk="medio")
    r = client.get(f"/api/products/{p.id}/opportunity")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["opportunity"] == 61 and d["factors"][0]["points"] == 13.5
    assert d["br_fit_reasons"] == ["+ público no Brasil"]
    assert d["pricing"]["scenarios"]["moderado"]["cpa"] == 45.0
    assert d["verdict"]["verdict"] == "validar"
    assert d["rule_summary"]["fonte"] == "regra" and "nota 61" in d["rule_summary"]["texto"]
    assert d["ai_verdict"] is None and d["ai_summary"] is None
    _ai(db_session, p, "executive_summary", {
        "potencial": "medio", "por_que_funciona": ["Bom gancho"], "riscos": "Frete caro",
        "preco_recomendado_brl": "149,90", "cpa_maximo_brl": 50, "veredito": "validar",
        "texto": "Resumo da IA",
    })
    s = client.get(f"/api/products/{p.id}/opportunity").json()["ai_summary"]
    assert s["fonte"] == "ia" and s["riscos"] == ["Frete caro"]
    assert s["preco_recomendado_brl"] == 149.9 and s["texto"] == "Resumo da IA"


def test_opportunity_detail_sem_nota_e_404(client, db_session):
    p = scored(db_session, None, pricing=None)
    d = client.get(f"/api/products/{p.id}/opportunity").json()
    assert d["opportunity"] is None and d["verdict"] is None and d["rule_summary"] is None
    assert d["pricing"]["sale_price"] == 149.9  # conta de agora
    r = client.get("/api/products/999999/opportunity")
    assert r.status_code == 404 and r.json()["detail"] == "Produto não encontrado."


# ------------------------------------------------------------------ precificação


def test_pricing_get_put_recalcula(client, db_session):
    p = scored(db_session)
    r = client.get(f"/api/products/{p.id}/pricing")
    assert r.status_code == 200
    d = r.json()
    assert d["price_brl"] == 149.9 and d["inputs"] == {}
    assert d["defaults"]["expected_cpa_brl"] == 45
    assert d["pricing"]["costs"]["supplier"]["estimated"] is True
    r = client.put(
        f"/api/products/{p.id}/pricing",
        json={"supplier_cost_brl": 20, "sale_price_brl": 179.9},
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["inputs"] == {"supplier_cost_brl": 20.0, "sale_price_brl": 179.9}
    assert d["pricing"]["sale_price"] == 179.9
    assert d["pricing"]["costs"]["supplier"] == {
        "value": 20.0, "estimated": False, "label": "Fornecedor (custo do produto)",
    }
    db_session.refresh(p)
    assert p.pricing_input == {"supplier_cost_brl": 20.0, "sale_price_brl": 179.9}
    assert p.pricing["sale_price"] == 179.9
    assert p.opp_scored_at > datetime(2026, 10, 15, tzinfo=UTC)  # nota recalculada
    # {} volta tudo para o padrão
    d = client.put(f"/api/products/{p.id}/pricing", json={}).json()
    assert d["inputs"] == {} and d["pricing"]["costs"]["supplier"]["estimated"] is True


def test_pricing_put_valida(client, db_session):
    p = scored(db_session)
    assert client.put(f"/api/products/{p.id}/pricing", json={"tax_pct": 120}).status_code == 422
    assert client.put(f"/api/products/{p.id}/pricing", json={"shipping_brl": -1}).status_code == 422
    assert client.put(f"/api/products/{p.id}/pricing", json={"inventado": 1}).status_code == 422
    assert client.put("/api/products/999999/pricing", json={}).status_code == 404


def test_pricing_put_produto_oculto(client, db_session):
    p = scored(db_session, hidden=True)
    d = client.put(f"/api/products/{p.id}/pricing", json={"supplier_cost_brl": 10}).json()
    assert d["pricing"]["costs"]["supplier"]["value"] == 10.0


def test_simulate(client, db_session):
    r = client.post("/api/pricing/simulate", json={"sale_price_brl": 149.9,
                                                   "supplier_cost_brl": 30})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["sale_price_brl"] == 149.9 and d["pricing"]["costs"]["supplier"]["value"] == 30.0
    assert d["pricing"]["viable"] in (True, False)
    assert client.post("/api/pricing/simulate", json={}).json()["pricing"]["reason"] == "sem preço"
    p = scored(db_session, pricing_input={"shipping_brl": 10})
    p.pricing_input = {"shipping_brl": 10}
    db_session.flush()
    d = client.post("/api/pricing/simulate", json={"product_id": p.id, "tax_pct": 0}).json()
    assert d["sale_price_brl"] == 149.9
    assert d["inputs"] == {"shipping_brl": 10, "tax_pct": 0.0}
    assert d["pricing"]["costs"]["shipping"]["value"] == 10.0
    assert client.post("/api/pricing/simulate", json={"product_id": 999999}).status_code == 404


# ------------------------------------------------------------------ resultados de campanha


def test_campaign_result_crud_e_metricas(client, db_session):
    p = scored(db_session)
    corpo = {
        "name": "  Teste   calvície ", "product_id": p.id, "started_on": "2026-10-01",
        "ended_on": "2026-10-07", "spend_brl": 400, "impressions": 20000, "clicks": 400,
        "conversions": 10, "revenue_brl": 1499, "refunds": 1,
    }
    r = client.post("/api/campaign-results", json=corpo)
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["name"] == "Teste calvície" and d["product_title"] == p.title
    prev = d["predicted"]
    assert prev["opportunity"] == 72.0 and prev["verdict"] == "modelar"
    assert prev["cpa_max"] == p.pricing["cpa_max"]
    assert prev["scenario"]["cpa"] == 45.0
    m = d["metrics"]
    assert m["ctr_pct"] == 2.0 and m["cpc"] == 1.0 and m["cpm"] == 20.0
    assert m["cpa"] == 40.0 and m["conversion_pct"] == 2.5 and m["ticket"] == 149.9
    assert m["roas"] == 3.75 and m["refund_brl"] == 149.9
    assert m["ad_profit"] == round(1499 - 149.9 - 400, 2)
    assert m["product_costs"] == round(10 * prev["unit_cost"], 2)
    assert m["profit"] == round(m["ad_profit"] - m["product_costs"], 2)
    c = d["comparison"]
    assert c["cpa_within_max"] is (40.0 <= prev["cpa_max"])
    assert c["outcome"] in ("melhor", "dentro", "pior") and "CPA real" in c["summary"]

    rid = d["id"]
    lista = client.get("/api/campaign-results", params={"product_id": p.id}).json()
    assert lista["total"] == 1 and lista["items"][0]["id"] == rid
    r = client.patch(f"/api/campaign-results/{rid}", json={"spend_brl": 2000})
    assert r.status_code == 200
    assert r.json()["comparison"]["outcome"] == "pior"
    assert r.json()["predicted"] == prev  # o previsto não muda
    assert client.get(f"/api/campaign-results/{rid}").json()["spend_brl"] == 2000.0
    assert client.delete(f"/api/campaign-results/{rid}").status_code == 204
    assert client.get(f"/api/campaign-results/{rid}").status_code == 404


def test_campaign_result_validacoes(client, db_session):
    base = "/api/campaign-results"
    r = client.post(base, json={"name": "  "})
    assert r.status_code == 422 and r.json()["detail"] == "Dê um nome para a campanha."
    r = client.post(base, json={"name": "x", "started_on": "2026-10-05", "ended_on": "2026-10-01"})
    assert r.status_code == 422 and "data de fim" in r.json()["detail"]
    assert client.post(base, json={"name": "x", "product_id": 999999}).status_code == 422
    assert client.post(base, json={"name": "x", "creative_id": 999999}).status_code == 422
    assert client.post(base, json={"name": "x", "clicks": -1}).status_code == 422
    # sem produto: sem previsto, comparação sem dados
    d = client.post(base, json={"name": "Solta", "spend_brl": 100}).json()
    assert d["predicted"] is None and d["comparison"]["outcome"] == "sem_dados"
    assert d["metrics"]["cpa"] is None and d["metrics"]["ad_profit"] == -100.0
    assert client.patch(f"{base}/{d['id']}", json={}).status_code == 422
    assert client.patch(f"{base}/{d['id']}", json={"name": None}).status_code == 422


def test_campaign_result_produto_pelo_criativo_e_sem_venda(client, db_session):
    p = scored(db_session)
    c = db_session.query(Creative).filter(Creative.product_id == p.id).first()
    d = client.post("/api/campaign-results", json={
        "name": "Só gasto", "creative_id": c.id, "spend_brl": 500,
    }).json()
    assert d["product_id"] == p.id and d["predicted"] is not None
    assert d["comparison"]["outcome"] == "pior"
    assert "sem nenhuma venda" in d["comparison"]["summary"]
    assert db_session.query(CampaignResult).count() == 1


# ------------------------------------------------------------------ filtros novos


def test_filtros_v4_em_products(client, db_session):
    a = scored(db_session, 80, category="calvicie", price_brl=149.9)
    b = scored(db_session, 40, category="pet", price_brl=59.9, is_noise=True)
    c = scored(db_session, None, category=None, price_brl=None)
    base = "/api/products"
    assert ids(client.get(base, params={"category": "pet"})) == [b.id]
    assert set(ids(client.get(base, params={"exclude_noise": True}))) == {a.id, c.id}
    assert set(ids(client.get(base))) == {a.id, b.id, c.id}  # padrão: não tira ruído
    assert ids(client.get(base, params={"min_price_brl": 100})) == [a.id]
    assert ids(client.get(base, params={"max_price_brl": 100})) == [b.id]
    assert ids(client.get(base, params={"min_opportunity": 50})) == [a.id]
    assert ids(client.get(base, params={"sort": "opportunity"})) == [a.id, b.id, c.id]
    card = client.get(base, params={"category": "calvicie"}).json()["items"][0]
    assert card["category"] == "calvicie" and card["opportunity"] == 80.0
    assert card["price_brl"] == 149.9 and card["evidence_level"] == "sinal"
    assert card["is_noise"] is False


def test_filtros_v4_em_creatives(client, db_session):
    a = scored(db_session, 80, price_brl=149.9)
    b = scored(db_session, 40, price_brl=59.9)
    ca = db_session.query(Creative).filter(Creative.product_id == a.id).one()
    cb = db_session.query(Creative).filter(Creative.product_id == b.id).one()
    ca.category = "calvicie"
    cb.category, cb.is_noise = "pet", True
    solto = _creative(db_session, None, category="pet")
    db_session.flush()
    base = "/api/creatives"
    assert set(ids(client.get(base, params={"category": "pet"}))) == {cb.id, solto.id}
    assert set(ids(client.get(base, params={"exclude_noise": True}))) == {ca.id, solto.id}
    r = client.get(base, params={"min_price_brl": 100})
    assert ids(r) == [ca.id] and r.json()["total"] == 1
    assert ids(client.get(base, params={"max_price_brl": 100})) == [cb.id]
    card = client.get(base, params={"min_price_brl": 100}).json()["items"][0]
    assert card["category"] == "calvicie" and card["opportunity"] == 80.0
    assert card["price_brl"] == 149.9 and card["evidence_level"] == "sinal"
    contagem = client.get("/api/creatives/counts", params={"category": "pet"}).json()["counts"]
    assert contagem["todos"] == 2



# ------------------------------------------------------------------ Brasil (plano v6, E4)

BARREIRA = {"key": "anatel", "body": "Anatel", "label": "Precisa de homologação da Anatel",
            "reason": "Resolução 715/2019", "terms": ["bluetooth"]}


def _com(p, db, *, fatores=None, **inputs):
    b = dict(p.opp_breakdown)
    if fatores is not None:
        b["factors"] = fatores
    b["inputs"] = {**b["inputs"], **inputs}
    p.opp_breakdown = b
    db.flush()
    return p


def test_recommended_pronto_para_o_brasil(client, db_session):
    fora = ["US", "BR"]
    a = scored(db_session, 80, countries=fora)
    scored(db_session, 79, countries=["BR"])  # só no Brasil
    scored(db_session, 78, countries=["US"], saturation=0.8)  # saturado
    scored(db_session, 77, countries=["MX"], price_brl=10)  # margem não fecha
    r = scored(db_session, 76, countries=["US"], reg_risk="alto")  # risco alto não trava
    # barreira é só aviso: não tira o produto do filtro
    f = _com(scored(db_session, 75, countries=fora), db_session, br_barriers=[BARREIRA])
    _com(scored(db_session, 74, countries=fora), db_session, pages_br=5)  # muito anunciado aqui
    _com(scored(db_session, 73, countries=fora), db_session, fatores=[
        {"key": "advertisers", "value": 1}, {"key": "longevity", "value": 10},
    ])  # sem sinal de campeão
    b = _com(scored(db_session, 72, countries=fora), db_session, fatores=[
        {"key": "advertisers", "value": 3}, {"key": "longevity", "value": 5},
    ])
    scored(db_session, 50, countries=fora)  # nota baixa
    base = "/api/products/recommended"
    assert ids(client.get(base, params={"ready_br": True})) == [a.id, r.id, f.id, b.id]
    pronto = {"ready_br": True, "min_opportunity": 40}
    assert ids(client.get(base, params=pronto)) == [a.id, r.id, f.id, b.id]
    assert f.id in ids(client.get(base))
    item = next(i for i in client.get(base).json()["items"] if i["id"] == f.id)
    assert item["br_barriers"][0]["key"] == "anatel"
    assert item["br_barriers"][0]["terms"] == ["bluetooth"]


def test_opportunity_detail_la_fora_e_barreiras(client, db_session):
    p = _com(scored(db_session, 61), db_session, br_barriers=[BARREIRA])
    d = client.get(f"/api/products/{p.id}/opportunity").json()
    assert d["br_barriers"][0]["label"] == "Precisa de homologação da Anatel"
    g = d["market_gap"]
    assert g["status"] is None and g["home_creatives"] == 1 and g["abroad_creatives"] == 0

    _creative(db_session, p, countries=["US"], start_date=today() - timedelta(days=100))
    _creative(db_session, p, countries=["GB", "US"], start_date=today() - timedelta(days=90),
              active_ads=5)
    g = client.get(f"/api/products/{p.id}/opportunity").json()["market_gap"]
    assert g["status"] == "chegando" and g["gap_days"] == 90
    assert g["home_creatives"] == 1 and g["abroad_creatives"] == 3
    assert g["abroad_ads_active"] == 11 and g["abroad_countries"] == ["US", "GB"]
    assert [c["country"] for c in g["countries"]] == ["BR", "US", "GB"]

    sem = Product(product_key="semcriativo.com/p", domain="semcriativo.com", opportunity=60.0)
    db_session.add(sem)
    db_session.flush()
    assert client.get(f"/api/products/{sem.id}/opportunity").json()["market_gap"] is None

    # um produto num país só, sem Brasil, já é "só lá fora" (o nicho exige 2 países)
    _creative(db_session, sem, countries=["US"], active_ads=12)
    g = client.get(f"/api/products/{sem.id}/opportunity").json()["market_gap"]
    assert g["status"] == "so_fora" and g["home_creatives"] == 0
    assert g["abroad_countries"] == ["US"]
