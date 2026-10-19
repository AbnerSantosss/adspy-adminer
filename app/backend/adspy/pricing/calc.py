"""Conta de precificação de um produto: `compute(sale_price_brl, inputs, defaults)`.

Tudo em reais, por venda. `inputs` são os custos informados pelo usuário para o produto
(`products.pricing_input`); `defaults` é `settings.pricing_defaults` (o que faltar nele cai no
padrão de `SETTINGS_DEFAULTS_STATIC`). Valor que veio de `defaults` sai marcado `estimated: True`.

Custos por venda (`costs`, cada um `{value, estimated, label}`):
- `supplier`: `supplier_cost_brl`; sem ele, `supplier_cost_ratio × preço` (sempre estimado);
- `shipping`: `shipping_brl`;
- `gateway`: `gateway_pct% × preço + gateway_fixed_brl`;
- `tax`, `platform`, `refund`, `chargeback`: `<chave>_pct% × preço`;
- `operation`: `operation_brl`.

Contas (o tráfego fica fora de `total_cost`):
- `break_even_cpa = preço − total_cost` (CPA que zera o lucro);
- `cpa_max = break_even_cpa − min_profit_brl` (quanto dá para pagar por venda e ainda lucrar o
  mínimo). Exemplo do plano: 149,90 − 69,90 − 30 = 50,00;
- `cac_max = cpa_max`: sem recompra na conta (cliente vale uma venda só);
- `profit = preço − total_cost − expected_cpa_brl`; `margin_pct = profit ÷ preço × 100`;
- `min_price = (fixos + expected_cpa + min_profit) ÷ (1 − soma dos %)`: menor preço que paga os
  custos, o CPA esperado e o lucro mínimo. "Fixos" são fornecedor informado, frete, taxa fixa do
  gateway e operação; fornecedor estimado entra como % (`supplier_cost_ratio`);
- `recommended_price`: o maior entre `min_price` e o preço que dá `target_margin_pct` de margem,
  arredondado para cima até o próximo final ,90 (137,12 → 137,90; 137,95 → 138,90; 137,90 fica);
- `price_range = {low: min_price, high: recomendado × 1,25}`; quando o preço de venda não passa de
  `max_price_brl`, `high` fica limitado a `max_price_brl` (sem cair abaixo do recomendado);
- `scenarios`: conservador (CPA × 1,35 e reembolso × 1,5), moderado (CPA esperado) e otimista
  (CPA × 0,7 e reembolso × 0,7); cada um com `cpa`, `profit`, `margin_pct`, `roas` (preço ÷ CPA) e
  `viable` (lucro ≥ lucro mínimo);
- `viable = cpa_max > 0`; `estimated_fields` = chaves de `costs` que vieram do padrão.

Saída serializável em JSON: dinheiro e percentuais como float com 2 casas (Decimal só por dentro,
arredondamento ROUND_HALF_UP). Sem preço (None, zero ou negativo): `viable=False`,
`reason="sem preço"`, números e `costs`/`scenarios` em None e `estimated_fields` vazio.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from typing import Any

from adspy.pricing.fx import to_decimal
from adspy.seeds.data import SETTINGS_DEFAULTS_STATIC

_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_NOVENTA = Decimal("0.90")

DEFAULTS: dict[str, Any] = dict(SETTINGS_DEFAULTS_STATIC["pricing_defaults"])  # type: ignore[arg-type]

COST_LABELS: dict[str, str] = {
    "supplier": "Fornecedor (custo do produto)",
    "shipping": "Frete",
    "gateway": "Gateway de pagamento",
    "tax": "Imposto",
    "platform": "Taxa da plataforma",
    "refund": "Reembolsos",
    "chargeback": "Chargeback",
    "operation": "Operação",
}
# custo percentual sobre o preço: chave do custo -> chave da configuração
PCT_COSTS: dict[str, str] = {
    "tax": "tax_pct",
    "platform": "platform_pct",
    "refund": "refund_pct",
    "chargeback": "chargeback_pct",
}
# cenários: (multiplicador do CPA esperado, multiplicador do reembolso)
SCENARIOS: dict[str, tuple[Decimal, Decimal]] = {
    "conservador": (Decimal("1.35"), Decimal("1.5")),
    "moderado": (Decimal(1), Decimal(1)),
    "otimista": (Decimal("0.7"), Decimal("0.7")),
}
RANGE_HIGH_FACTOR = Decimal("1.25")


def _money(d: Decimal | None) -> float | None:
    return None if d is None else float(d.quantize(_CENT, rounding=ROUND_HALF_UP))


def _cents(d: Decimal) -> Decimal:
    return d.quantize(_CENT, rounding=ROUND_HALF_UP)


def round_up_90(value: Decimal) -> Decimal:
    """Próximo preço com final ,90 que não fica abaixo de `value` (137,12 → 137,90)."""
    inteiro = (value - _NOVENTA).to_integral_value(rounding=ROUND_CEILING)
    return inteiro + _NOVENTA


class _Params:
    """Lê cada parâmetro de `inputs` (informado) ou de `defaults` (estimado)."""

    def __init__(self, inputs: Mapping[str, Any] | None, defaults: Mapping[str, Any] | None):
        self.inputs = inputs or {}
        self.defaults = {**DEFAULTS, **{k: v for k, v in (defaults or {}).items() if v is not None}}

    def get(self, key: str) -> tuple[Decimal, bool]:
        """(valor, estimado). Valor inválido em `inputs` é ignorado e cai no padrão."""
        informado = to_decimal(self.inputs.get(key))
        if informado is not None:
            return informado, False
        padrao = to_decimal(self.defaults.get(key))
        return (padrao if padrao is not None else Decimal(0)), True

    def informed(self, key: str) -> Decimal | None:
        return to_decimal(self.inputs.get(key))


def _empty(reason: str) -> dict:
    return {
        "sale_price": None,
        "costs": None,
        "total_cost": None,
        "min_price": None,
        "recommended_price": None,
        "price_range": None,
        "profit": None,
        "margin_pct": None,
        "cpa_max": None,
        "cac_max": None,
        "break_even_cpa": None,
        "expected_cpa": None,
        "min_profit": None,
        "viable": False,
        "reason": reason,
        "estimated_fields": [],
        "scenarios": None,
    }


def _scenario(
    preco: Decimal, total_sem_reembolso: Decimal, reembolso: Decimal, cpa: Decimal,
    lucro_minimo: Decimal,
) -> dict:
    lucro = preco - total_sem_reembolso - reembolso - cpa
    return {
        "cpa": _money(cpa),
        "profit": _money(lucro),
        "margin_pct": _money(lucro / preco * _HUNDRED),
        "roas": _money(preco / cpa) if cpa > 0 else None,
        "viable": lucro >= lucro_minimo,
    }


def compute(
    sale_price_brl: Any, inputs: Mapping[str, Any] | None, defaults: Mapping[str, Any] | None
) -> dict:
    """Custos, preço mínimo e recomendado, lucro, CPA máximo e cenários. Ver o módulo."""
    preco = to_decimal(sale_price_brl)
    if preco is None or preco <= 0:
        return _empty("sem preço")
    preco = _cents(preco)
    p = _Params(inputs, defaults)

    costs: dict[str, dict] = {}
    # parte de cada custo que é % do preço (para o preço mínimo) e parte fixa em R$
    soma_pct = Decimal(0)
    fixos = Decimal(0)

    def add(key: str, value: Decimal, estimated: bool) -> None:
        costs[key] = {"value": _cents(value), "estimated": estimated, "label": COST_LABELS[key]}

    fornecedor = p.informed("supplier_cost_brl")
    if fornecedor is not None:
        add("supplier", fornecedor, False)
        fixos += fornecedor
    else:
        razao, _ = p.get("supplier_cost_ratio")
        add("supplier", razao * preco, True)
        soma_pct += razao

    frete, est = p.get("shipping_brl")
    add("shipping", frete, est)
    fixos += frete

    gw_pct, est_pct = p.get("gateway_pct")
    gw_fixo, est_fixo = p.get("gateway_fixed_brl")
    add("gateway", gw_pct / _HUNDRED * preco + gw_fixo, est_pct or est_fixo)
    soma_pct += gw_pct / _HUNDRED
    fixos += gw_fixo

    for key, chave in PCT_COSTS.items():
        pct, est = p.get(chave)
        add(key, pct / _HUNDRED * preco, est)
        soma_pct += pct / _HUNDRED

    operacao, est = p.get("operation_brl")
    add("operation", operacao, est)
    fixos += operacao

    total = sum((c["value"] for c in costs.values()), Decimal(0))
    lucro_minimo, _ = p.get("min_profit_brl")
    cpa_esperado, _ = p.get("expected_cpa_brl")
    margem_alvo, _ = p.get("target_margin_pct")
    preco_teto, _ = p.get("max_price_brl")

    break_even = preco - total
    cpa_max = break_even - lucro_minimo
    lucro = break_even - cpa_esperado

    # preço mínimo e preço com a margem alvo (None quando os percentuais comem o preço inteiro)
    resto = Decimal(1) - soma_pct
    min_price = (fixos + cpa_esperado + lucro_minimo) / resto if resto > 0 else None
    resto_alvo = resto - margem_alvo / _HUNDRED
    preco_alvo = (fixos + cpa_esperado) / resto_alvo if resto_alvo > 0 else None
    candidatos = [v for v in (min_price, preco_alvo) if v is not None]
    recomendado = round_up_90(max(candidatos)) if candidatos else None
    faixa = None
    if min_price is not None and recomendado is not None:
        alto = recomendado * RANGE_HIGH_FACTOR
        if preco <= preco_teto:
            alto = max(recomendado, min(alto, preco_teto))
        faixa = {"low": _money(min_price), "high": _money(alto)}

    reembolso = costs["refund"]["value"]
    sem_reembolso = total - reembolso
    cenarios = {
        nome: _scenario(
            preco, sem_reembolso, _cents(reembolso * f_reemb), _cents(cpa_esperado * f_cpa),
            lucro_minimo,
        )
        for nome, (f_cpa, f_reemb) in SCENARIOS.items()
    }

    return {
        "sale_price": _money(preco),
        "costs": {
            k: {"value": _money(c["value"]), "estimated": c["estimated"], "label": c["label"]}
            for k, c in costs.items()
        },
        "total_cost": _money(total),
        "min_price": _money(min_price),
        "recommended_price": _money(recomendado),
        "price_range": faixa,
        "profit": _money(lucro),
        "margin_pct": _money(lucro / preco * _HUNDRED),
        "cpa_max": _money(cpa_max),
        "cac_max": _money(cpa_max),  # sem recompra: o cliente vale uma venda
        "break_even_cpa": _money(break_even),
        "expected_cpa": _money(cpa_esperado),
        "min_profit": _money(lucro_minimo),
        "viable": cpa_max > 0,
        "reason": None if cpa_max > 0 else "CPA máximo zerado: custos e lucro mínimo comem o preço",
        "estimated_fields": [k for k, c in costs.items() if c["estimated"]],
        "scenarios": cenarios,
    }
