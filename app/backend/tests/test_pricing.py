"""Precificação pura: câmbio e conta de custo, CPA máximo e cenários (plano v4, §2.3)."""

from __future__ import annotations

import json
from decimal import Decimal

from adspy.pricing.calc import DEFAULTS, compute, round_up_90
from adspy.pricing.fx import to_brl
from adspy.seeds.data import SETTINGS_DEFAULTS_STATIC

RATES = SETTINGS_DEFAULTS_STATIC["fx_rates"]

# zera todos os percentuais e custos fixos: só o fornecedor informado conta
SEM_TAXAS = {
    "gateway_pct": 0, "gateway_fixed_brl": 0, "tax_pct": 0, "platform_pct": 0, "refund_pct": 0,
    "chargeback_pct": 0, "operation_brl": 0, "shipping_brl": 0,
}


# ------------------------------------------------------------------ câmbio


def test_usd_para_brl():
    valor, estimado = to_brl(10, "USD", RATES)
    assert valor == Decimal("54.00") and estimado is False


def test_brl_passa_direto_e_aceita_minusculas():
    assert to_brl("149,90", "brl", {}) == (Decimal("149.90"), False)
    assert to_brl(100, "eur", RATES) == (Decimal("590.00"), False)


def test_moeda_desconhecida_ou_vazia_vira_none_estimado():
    assert to_brl(10, "PYG", RATES) == (None, True)
    assert to_brl(10, None, RATES) == (None, True)
    assert to_brl(None, "USD", RATES) == (None, True)
    assert to_brl(10, "updated_at", RATES) == (None, True)


# ------------------------------------------------------------------ conta


def test_exemplo_do_plano_cpa_maximo_50():
    r = compute(
        Decimal("149.90"), {**SEM_TAXAS, "supplier_cost_brl": "69.90"}, {"min_profit_brl": 30}
    )
    assert r["total_cost"] == 69.90
    assert Decimal(str(r["cpa_max"])) == Decimal("50.00")
    assert r["break_even_cpa"] == 80.00
    assert r["cac_max"] == r["cpa_max"]
    assert r["viable"] is True
    assert r["costs"]["supplier"] == {
        "value": 69.90, "estimated": False, "label": "Fornecedor (custo do produto)",
    }
    assert r["estimated_fields"] == []


def test_custo_ausente_sai_estimado_pelo_padrao():
    r = compute(100, {}, DEFAULTS)
    forn = r["costs"]["supplier"]
    assert forn["estimated"] is True and forn["value"] == 35.00  # 0,35 × 100
    assert "supplier" in r["estimated_fields"]
    assert set(r["estimated_fields"]) == set(r["costs"])  # nada foi informado
    # gateway = 4,99% de 100 + 0,49
    assert r["costs"]["gateway"]["value"] == 5.48
    soma = sum(c["value"] for c in r["costs"].values())
    assert round(soma, 2) == r["total_cost"]
    assert r["profit"] == round(100 - r["total_cost"] - 45, 2)
    assert r["margin_pct"] == r["profit"]  # preço 100: margem em % = lucro em R$


def test_informado_tira_a_marca_de_estimado_so_daquele_custo():
    r = compute(100, {"shipping_brl": 10}, {})
    assert r["costs"]["shipping"] == {"value": 10.0, "estimated": False, "label": "Frete"}
    assert "shipping" not in r["estimated_fields"] and "supplier" in r["estimated_fields"]


def test_sem_preco_nao_quebra():
    for preco in (None, 0, -5, "abc"):
        r = compute(preco, {}, DEFAULTS)
        assert r["viable"] is False and r["reason"] == "sem preço"
        assert r["cpa_max"] is None and r["costs"] is None and r["scenarios"] is None


def test_cenarios_em_ordem_de_lucro():
    r = compute(149.90, {"supplier_cost_brl": 40}, DEFAULTS)
    c, m, o = (r["scenarios"][k] for k in ("conservador", "moderado", "otimista"))
    assert c["profit"] < m["profit"] < o["profit"]
    assert m["cpa"] == 45.0 and c["cpa"] == 60.75 and o["cpa"] == 31.5
    assert m["profit"] == r["profit"]
    assert m["roas"] == round(149.90 / 45, 2)
    assert m["viable"] is (m["profit"] >= 30)


def test_cpa_maximo_negativo_nao_e_viavel():
    r = compute(30, {"supplier_cost_brl": 25}, DEFAULTS)
    assert r["cpa_max"] < 0 and r["viable"] is False and r["reason"]


def test_preco_minimo_paga_custos_cpa_e_lucro():
    r = compute(149.90, {"supplier_cost_brl": 40}, DEFAULTS)
    # no preço mínimo, lucro com o CPA esperado = lucro mínimo
    no_minimo = compute(r["min_price"], {"supplier_cost_brl": 40}, DEFAULTS)
    assert abs(no_minimo["profit"] - 30) <= 0.02
    assert r["recommended_price"] >= r["min_price"]
    assert round(r["recommended_price"] % 1, 2) == 0.90
    assert r["price_range"]["low"] == r["min_price"]
    assert r["recommended_price"] <= r["price_range"]["high"] <= 250


def test_faixa_sem_teto_quando_o_produto_ja_e_mais_caro():
    r = compute(400, {"supplier_cost_brl": 150}, DEFAULTS)
    assert r["price_range"]["high"] == round(r["recommended_price"] * 1.25, 2)


def test_arredonda_para_cima_no_final_90():
    assert round_up_90(Decimal("137.12")) == Decimal("137.90")
    assert round_up_90(Decimal("137.90")) == Decimal("137.90")
    assert round_up_90(Decimal("137.95")) == Decimal("138.90")
    assert round_up_90(Decimal("0.50")) == Decimal("0.90")


def test_saida_e_json():
    json.dumps(compute(149.90, {}, DEFAULTS))
    json.dumps(compute(None, {}, DEFAULTS))
