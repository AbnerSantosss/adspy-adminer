"""Tarefas `classify_categories` e `score_opportunities` (plano v4, T1)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from adspy.jobs.handlers import HANDLERS, load_all
from adspy.models import Creative, CreativeSnapshot, Job, LandingPage, Page, Product
from adspy.scoring import opportunity_tasks as ot
from adspy.stats.rollup import score_products

AGORA = datetime(2026, 10, 15, 15, 0, tzinfo=UTC)
HOJE = date(2026, 10, 15)

_seq = {"n": 0}


def _page(db, **kw) -> Page:
    _seq["n"] += 1
    p = Page(page_id=f"op{_seq['n']}", name="Loja", **kw)
    db.add(p)
    db.flush()
    return p


def _product(db, **kw) -> Product:
    _seq["n"] += 1
    dados = {"product_key": f"loja.com/p/{_seq['n']}", "domain": "loja.com"}
    dados.update(kw)
    p = Product(**dados)
    db.add(p)
    db.flush()
    return p


def _creative(db, page, product, **kw) -> Creative:
    _seq["n"] += 1
    dados = {
        "creative_key": f"ok{_seq['n']}",
        "page_id": page.id,
        "product_id": product.id if product is not None else None,
        "display_format": "video",
        "destination": "site",
        "qualified": True,
        "is_active": True,
        "active_ads": 1,
        "countries": ["BR"],
        "link_url": "https://loja.com/products/item",
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def _jobs(db, kind):
    return db.execute(select(Job).where(Job.kind == kind)).scalars().all()


# ------------------------------------------------------------------ registro


def test_handlers_registrados():
    load_all()
    assert ot.CLASSIFY_KIND in HANDLERS
    assert ot.OPPORTUNITY_KIND in HANDLERS


# ------------------------------------------------------------------ classificação


def test_classifica_criativo_e_produto(db_session):
    pg = _page(db_session)
    prod = _product(db_session, title="Tônico capilar")
    c1 = _creative(db_session, pg, prod, body_text="Acabe com a calvície e a queda de cabelo")
    c2 = _creative(db_session, pg, prod, body_text="Minoxidil para barba falhada e entradas")
    c3 = _creative(db_session, pg, prod, body_text="{{product.brand}} {{product.name}}")
    ot.classify_categories(db_session, {"creative_ids": [c1.id, c2.id, c3.id]})
    for c in (c1, c2, c3):
        db_session.refresh(c)
    assert c1.category == "calvicie" and c1.category_source == "regra"
    assert c1.category_score > 0.5 and not c1.is_noise
    assert c3.is_noise and c3.noise_reason.startswith("Catálogo")
    db_session.refresh(prod)
    assert prod.category == "calvicie"
    assert "calvicie" in prod.niche_tags
    assert prod.is_noise is False
    # pediu a oportunidade dos produtos tocados
    job = _jobs(db_session, ot.OPPORTUNITY_KIND)[0]
    assert job.payload == {"product_ids": [prod.id]}


def test_categoria_manual_nao_e_sobrescrita(db_session):
    pg = _page(db_session)
    c = _creative(
        db_session, pg, None, body_text="Calvície nunca mais", category="pet",
        category_source="manual", category_score=1.0,
    )
    ot.classify_categories(db_session, {"page_id": pg.id})
    db_session.refresh(c)
    assert (c.category, c.category_source) == ("pet", "manual")
    assert c.is_noise is False


def test_produto_de_ruido(db_session):
    pg = _page(db_session)
    prod = _product(db_session)
    for _ in range(2):
        _creative(db_session, pg, prod, body_text="{{product.name}} por {{product.price}}")
    _creative(db_session, pg, prod, body_text="Coleira para cachorro com GPS")
    ot.classify_all(db_session, commit=False)
    db_session.refresh(prod)
    assert prod.is_noise is True
    assert prod.noise_reason.startswith("Catálogo")
    assert prod.category == "pet"  # a categoria vem dos criativos que não são ruído


def test_maioria_ponderada():
    prod = Product(product_key="x", domain="x")
    ot.aggregate_product(prod, [
        ("beleza_skincare", 0.9, "regra", False, None),
        ("beleza_skincare", 0.7, "regra", False, None),
        ("casa_utilidades", 0.6, "regra", False, None),
        ("outros", 0.0, "regra", False, None),
        ("infoproduto", 0.8, "regra", True, "infoproduto"),
    ])
    assert prod.category == "beleza_skincare"
    assert prod.niche_tags == ["beleza_skincare", "casa_utilidades"]
    assert prod.is_noise is False
    vazio = Product(product_key="y", domain="y")
    ot.aggregate_product(vazio, [])
    assert vazio.category is None and vazio.niche_tags == []


def test_classify_all_enfileira_oportunidade_de_todos(db_session):
    pg = _page(db_session)
    _creative(db_session, pg, _product(db_session), body_text="Fone bluetooth sem fio")
    ot.classify_categories(db_session, {"all": True})
    jobs = _jobs(db_session, ot.OPPORTUNITY_KIND)
    assert [j.payload for j in jobs] == [{"all": True}]


def test_enqueue_classify_dedupe(db_session):
    a = ot.enqueue_classify(db_session, creative_ids=[3, 1, 2])
    b = ot.enqueue_classify(db_session, creative_ids=[1, 2, 3])
    assert a is not None and b is None
    assert a.payload == {"creative_ids": [1, 2, 3]}
    assert ot.enqueue_classify(db_session, creative_ids=[]) is None
    assert ot.enqueue_classify(db_session, page_id=7).dedupe_key == "classify:page:7"
    assert ot.enqueue_classify(db_session, all_=True).dedupe_key == "classify:all"


# ------------------------------------------------------------------ moeda


@pytest.mark.parametrize(
    "amount,currency,countries,esperado,estimado,fix",
    [
        (149.9, "BRL", ["BR"], 149.9, False, None),
        (29.99, "USD", ["US"], 161.95, False, None),
        (89900, "USD", ["CO"], 116.87, True, {"from": "USD", "to": "COP"}),
        (199000, "PYG", ["PY"], 143.28, True, None),
        (499, None, ["MX"], 144.71, True, {"from": None, "to": "MXN"}),
        (None, "USD", ["US"], None, True, None),
        (0, "USD", ["US"], None, True, None),
        (10, "XYZ", [], None, True, None),
    ],
)
def test_convert_price(amount, currency, countries, esperado, estimado, fix):
    rates = {"USD": 5.40, "MXN": 0.29, "COP": 0.0013, "BRL": 1, "updated_at": None}
    valor, est, correcao = ot.convert_price(amount, currency, countries, rates)
    assert valor == (pytest.approx(esperado, abs=0.01) if esperado is not None else None)
    assert est is estimado
    assert correcao == fix


def test_convert_price_suspeito_sem_alternativa():
    valor, est, fix = ot.convert_price(2_000_000, "USD", ["US"], {"USD": 5.4})
    assert valor == 10_800_000.0 and est is True and fix is None


# ------------------------------------------------------------------ oportunidade


def _cenario(db):
    lp = LandingPage(
        url_key="loja.com/products/escova", first_url="https://loja.com/products/escova",
        domain="loja.com", title="Escova secadora 3 em 1", store_platform="Shopify",
        price=Decimal("29.90"), currency="USD",
    )
    db.add(lp)
    db.flush()
    prod = _product(
        db, title="Escova secadora", landing_page_id=lp.id, price=Decimal("29.90"),
        currency="USD", countries=["BR", "MX"], category="beleza_skincare", active_ads=4,
    )
    paginas = [_page(db) for _ in range(4)]
    criativos = []
    for i, pg in enumerate(paginas):
        criativos.append(_creative(
            db, pg, prod, body_text="Escova secadora alisa o cabelo em minutos",
            start_date=HOJE - timedelta(days=40 + i), language="pt", landing_page_id=lp.id,
            countries=["BR", "MX"], is_active=i < 3,
            inactive_since=None if i < 3 else HOJE - timedelta(days=2),
        ))
    for d in range(6):
        db.add(CreativeSnapshot(
            creative_id=criativos[0].id, day=HOJE - timedelta(days=d), is_active=True,
            active_ads=2,
        ))
    db.flush()
    return prod, criativos


def test_score_opportunities_grava_tudo(db_session):
    prod, _ = _cenario(db_session)
    oculto = _product(db_session, hidden=True)
    n = ot.score_product_ids(db_session, [prod.id, oculto.id], now=AGORA)
    assert n == 1
    db_session.refresh(prod)
    db_session.refresh(oculto)
    assert oculto.opportunity is None
    assert prod.price_brl == Decimal("161.46")
    assert prod.pricing["sale_price"] == 161.46
    assert 0 <= prod.opportunity <= 100
    assert 0 < prod.opp_confidence <= 1
    assert prod.evidence_level == "sinal"
    assert prod.reg_risk == "baixo"
    assert prod.br_fit > 0.5
    assert 0 <= prod.saturation <= 1
    assert prod.opp_scored_at is not None
    b = prod.opp_breakdown
    assert {"score", "confidence", "factors", "ups", "downs", "evidence_level", "inputs"} <= set(b)
    fatores = {f["key"]: f for f in b["factors"]}
    assert fatores["advertisers"]["value"] == 4
    assert fatores["variations"]["value"] == 4
    assert fatores["longevity"]["value"] == 42
    assert "recurrence" not in fatores and "reg_risk" not in fatores  # fora da nota
    assert b["inputs"]["recurrence_days"] == 6  # o dado continua guardado
    assert fatores["markets"]["value"] == 2
    assert fatores["similar"]["estimated"] is True  # sem phash
    assert b["inputs"]["store_platform"] == "Shopify"
    assert b["inputs"]["pause_rate"] == 0.25
    assert "+ loja Shopify" in b["inputs"]["br_fit_reasons"]


def test_score_opportunities_brazil_match_comprova(db_session):
    prod, _ = _cenario(db_session)
    prod.brazil_match = {"url": "https://ml.com/x", "sold_count": 500}
    db_session.flush()
    ot.score_opportunities(db_session, {"product_ids": [prod.id]})
    db_session.refresh(prod)
    assert prod.evidence_level == "comprovada"


def test_score_opportunities_risco_alto(db_session):
    pg = _page(db_session)
    prod = _product(db_session, title="Gel de tadalafila")
    _creative(db_session, pg, prod, body_text="Desempenho a noite toda")
    ot.score_opportunities(db_session, {"all": True})
    db_session.refresh(prod)
    assert prod.reg_risk == "alto"
    assert prod.price_brl is None and prod.pricing["reason"] == "sem preço"


def test_score_opportunities_payload_vazio_nao_faz_nada(db_session):
    prod, _ = _cenario(db_session)
    ot.score_opportunities(db_session, {"product_ids": []})
    db_session.refresh(prod)
    assert prod.opportunity is None


def test_pricing_input_do_usuario_entra_na_conta(db_session):
    prod, _ = _cenario(db_session)
    prod.pricing_input = {"supplier_cost_brl": 20}
    db_session.flush()
    ot.score_product_ids(db_session, [prod.id], now=AGORA)
    db_session.refresh(prod)
    assert prod.pricing["costs"]["supplier"]["estimated"] is False
    assert prod.pricing["costs"]["supplier"]["value"] == 20.0


def test_score_products_encadeia_oportunidade(db_session):
    pg = _page(db_session)
    _creative(db_session, pg, _product(db_session))
    score_products(db_session, AGORA)
    score_products(db_session, AGORA)
    jobs = _jobs(db_session, ot.OPPORTUNITY_KIND)
    assert len(jobs) == 1 and jobs[0].payload == {"all": True}


def test_rescore_enfileira_classificacao(client, db_session):
    r = client.post("/api/settings/rescore")
    assert r.status_code == 200
    assert [j.payload for j in _jobs(db_session, ot.CLASSIFY_KIND)] == [{"all": True}]
    client.post("/api/settings/rescore")
    assert len(_jobs(db_session, ot.CLASSIFY_KIND)) == 1



def test_score_opportunities_grava_barreiras_sem_mexer_no_risco(db_session):
    """E4: barreira vem dos títulos (o texto do anúncio não conta) e fica em `inputs`."""
    pg = _page(db_session)
    prod = _product(db_session, title="Fone Bluetooth sem fio")
    _creative(db_session, pg, prod, title="Squishy anti-stress",
              body_text="Bata no liquidificador e sirva")
    ot.score_opportunities(db_session, {"product_ids": [prod.id]})
    db_session.refresh(prod)
    barreiras = prod.opp_breakdown["inputs"]["br_barriers"]
    assert [b["key"] for b in barreiras] == ["anatel", "inmetro_brinquedo"]
    assert barreiras[0]["terms"] == ["bluetooth"]
    assert "reg_risk_terms" not in prod.opp_breakdown["inputs"]
