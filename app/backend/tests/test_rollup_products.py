"""Rollup por produto, contadores e temperatura (`rollup_product_day`, `score_products`)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from adspy.jobs.handlers import HANDLERS, load_all
from adspy.models import (
    Creative,
    CreativeSnapshot,
    Page,
    Product,
    ProductDailyStat,
    Setting,
)
from adspy.stats.rollup import (
    refresh_product_counters,
    rollup_product_day,
    score_products,
)

DIA = date(2026, 10, 5)
MEIO_DIA = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)  # dia 5 em São Paulo

_seq = {"n": 0}


def _page(db) -> Page:
    _seq["n"] += 1
    p = Page(page_id=f"pp{_seq['n']}", name="Loja")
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
        "creative_key": f"pk{_seq['n']}",
        "page_id": page.id,
        "product_id": product.id if product is not None else None,
        "display_format": "video",
        "destination": "site",
        "qualified": True,
        "is_active": True,
        "active_ads": 1,
        "countries": ["BR"],
        "first_seen_at": MEIO_DIA - timedelta(days=10),
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def _snap(db, creative, ads, active=True, day=DIA):
    db.add(CreativeSnapshot(creative_id=creative.id, day=day, is_active=active, active_ads=ads))
    db.flush()


def _linha(db, produto, day=DIA):
    return db.get(ProductDailyStat, (produto.id, day), populate_existing=True)


# ------------------------------------------------------------------ rollup por dia


def test_rollup_produto_conta_ativos_e_novos(db_session):
    pg = _page(db_session)
    prod = _product(db_session)
    a = _creative(db_session, pg, prod)
    b = _creative(db_session, pg, prod)
    novo = _creative(db_session, pg, prod, first_seen_at=MEIO_DIA - timedelta(hours=2))
    parado = _creative(db_session, pg, prod, is_active=False)
    _snap(db_session, a, 3)
    _snap(db_session, b, 2)
    _snap(db_session, novo, 1)
    _snap(db_session, parado, 5, active=False)  # inativo não conta nos ativos
    _snap(db_session, a, 99, day=DIA - timedelta(days=1))  # outro dia: ignorado
    db_session.commit()

    assert rollup_product_day(db_session, DIA) == 1
    db_session.commit()
    s = _linha(db_session, prod)
    assert (s.active_creatives, s.active_ads, s.new_creatives) == (3, 6, 1)


def test_rollup_produto_ignora_nao_qualificado_e_sem_produto(db_session):
    pg = _page(db_session)
    prod = _product(db_session)
    ruim = _creative(db_session, pg, prod, qualified=False)
    solto = _creative(db_session, pg, None)
    _snap(db_session, ruim, 4)
    _snap(db_session, solto, 4)
    db_session.commit()
    assert rollup_product_day(db_session, DIA) == 0
    assert db_session.scalar(select(func.count()).select_from(ProductDailyStat)) == 0


def test_rollup_produto_e_idempotente_e_atualiza(db_session):
    pg = _page(db_session)
    prod = _product(db_session)
    a = _creative(db_session, pg, prod)
    _snap(db_session, a, 3)
    db_session.commit()
    rollup_product_day(db_session, DIA)
    db_session.commit()
    rollup_product_day(db_session, DIA)
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(ProductDailyStat)) == 1

    snap = db_session.get(CreativeSnapshot, (a.id, DIA))
    snap.active_ads = 8
    db_session.commit()
    rollup_product_day(db_session, DIA)
    db_session.commit()
    assert _linha(db_session, prod).active_ads == 8


def test_rollup_produto_so_com_inativos_grava_zeros(db_session):
    pg = _page(db_session)
    prod = _product(db_session)
    c = _creative(db_session, pg, prod, is_active=False)
    _snap(db_session, c, 2, active=False)
    db_session.commit()
    assert rollup_product_day(db_session, DIA) == 1
    s = _linha(db_session, prod)
    assert (s.active_creatives, s.active_ads, s.new_creatives) == (0, 0, 0)


# ------------------------------------------------------------------ contadores


def test_contadores_do_produto(db_session):
    pg1, pg2 = _page(db_session), _page(db_session)
    prod = _product(db_session)
    _creative(db_session, pg1, prod, active_ads=3, countries=["BR", "PT"])
    _creative(db_session, pg2, prod, active_ads=2, countries=["BR"])
    _creative(db_session, pg2, prod, is_active=False, active_ads=9, countries=["US"])
    _creative(db_session, pg2, prod, qualified=False, active_ads=9, countries=["MX"])
    db_session.commit()

    assert refresh_product_counters(db_session) == 1
    db_session.commit()
    db_session.refresh(prod)
    assert (prod.active_creatives, prod.active_ads, prod.pages_count) == (2, 5, 2)
    assert prod.countries == ["BR", "PT"]  # só criativos ativos
    assert refresh_product_counters(db_session) == 0  # nada mudou


def test_contadores_sem_ativo_usam_paises_dos_qualificados_e_zeram(db_session):
    pg = _page(db_session)
    prod = _product(db_session, active_creatives=4, active_ads=4, pages_count=1)
    _creative(db_session, pg, prod, is_active=False, countries=["AR"])
    db_session.commit()
    refresh_product_counters(db_session)
    db_session.commit()
    db_session.refresh(prod)
    assert (prod.active_creatives, prod.active_ads, prod.pages_count) == (0, 0, 0)
    assert prod.countries == ["AR"]


# ------------------------------------------------------------------ temperatura


def _pronto(db, n_ads=5, n_creatives=2, dias_sistema=20):
    """Produto com criativos ativos e um snapshot de `dias_sistema` dias atrás."""
    pg = _page(db)
    prod = _product(db)
    antigo = []
    for _ in range(n_creatives):
        antigo.append(_creative(db, pg, prod, active_ads=n_ads // n_creatives or 1))
    db.flush()
    hoje = datetime.now(UTC).date()
    for c in antigo:
        _snap(db, c, 1, day=hoje - timedelta(days=dias_sistema))
    db.commit()
    return prod, antigo


def test_score_calcula_temperatura_e_breakdown(db_session):
    prod, _ = _pronto(db_session, n_ads=6, n_creatives=2, dias_sistema=20)
    refresh_product_counters(db_session)
    assert score_products(db_session) == 1
    db_session.commit()
    db_session.refresh(prod)
    assert prod.temperature > Decimal(0)
    bd = prod.temp_breakdown
    assert [s["key"] for s in bd["signals"]] == [
        "active_ads", "active_creatives", "growth", "velocity",
    ]
    assert bd["band"] in ("teste", "aquecendo", "muito_quente", "fervendo")
    # histórico de 20 dias → confiança alta; sem snapshot de ~7 dias atrás → sem crescimento
    assert prod.confidence == "alta"
    assert bd["signals"][2]["available"] is False


def test_score_sem_crescimento_nos_primeiros_7_dias(db_session):
    prod, _ = _pronto(db_session, dias_sistema=2)
    refresh_product_counters(db_session)
    score_products(db_session)
    db_session.commit()
    db_session.refresh(prod)
    assert prod.confidence == "baixa"
    assert prod.temp_breakdown["signals"][2]["available"] is False
    assert prod.temp_breakdown["growth_note"].startswith("Crescimento entra em")


def test_score_usa_crescimento_com_snapshot_de_7_dias(db_session):
    prod, _ = _pronto(db_session, n_ads=6, n_creatives=2, dias_sistema=20)
    hoje = datetime.now(UTC).date()
    db_session.add(
        ProductDailyStat(
            product_id=prod.id, day=hoje - timedelta(days=7), active_creatives=1, active_ads=2
        )
    )
    db_session.commit()
    refresh_product_counters(db_session)
    score_products(db_session)
    db_session.commit()
    db_session.refresh(prod)
    crescimento = prod.temp_breakdown["signals"][2]
    assert crescimento["available"] is True
    assert crescimento["raw"] == 200.0  # de 2 para 6 anúncios
    assert crescimento["points"] > 0


def test_score_ignora_produto_sem_criativo_qualificado(db_session):
    pg = _page(db_session)
    vazio = _product(db_session)
    _creative(db_session, pg, vazio, qualified=False)
    db_session.commit()
    assert score_products(db_session) == 0
    db_session.refresh(vazio)
    assert vazio.temperature == Decimal(0)


def test_score_respeita_pesos_das_configuracoes(db_session):
    prod, _ = _pronto(db_session, n_ads=6, n_creatives=2, dias_sistema=20)
    refresh_product_counters(db_session)
    score_products(db_session)
    db_session.commit()
    db_session.refresh(prod)
    padrao = prod.temperature

    db_session.merge(
        Setting(
            key="temperature_weights",
            value={"active_ads": 0, "active_creatives": 100, "growth": 0, "velocity": 0},
        )
    )
    db_session.commit()
    score_products(db_session)
    db_session.commit()
    db_session.refresh(prod)
    assert prod.temperature != padrao
    pesos = {s["key"]: s["weight"] for s in prod.temp_breakdown["signals"]}
    assert pesos["active_creatives"] > 0


# ------------------------------------------------------------------ tarefa rollup_day


def test_tarefa_rollup_day_faz_paginas_produtos_contadores_e_temperatura(db_session):
    load_all()
    pg = _page(db_session)
    prod = _product(db_session)
    c = _creative(db_session, pg, prod, active_ads=4)
    _snap(db_session, c, 4)
    db_session.commit()

    HANDLERS["rollup_day"](db_session, {"day": DIA.isoformat()})
    db_session.commit()
    db_session.refresh(prod)
    assert _linha(db_session, prod).active_ads == 4
    assert (prod.active_creatives, prod.active_ads) == (1, 4)
    assert prod.temp_breakdown.get("signals")
    assert prod.temperature > Decimal(0)
