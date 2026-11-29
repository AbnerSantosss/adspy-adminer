"""Peças comuns das rotas de oportunidade, precificação e resultados de campanha (plano v4, T1).

- configuração em vigor: limites do veredito, custos padrão e câmbio (banco ou padrão);
- preço de venda usado na conta: o informado pelo usuário (`pricing_input.sale_price_brl`) ou o
  preço da loja em reais;
- leitura da IA (T2): só `ai_results` com `subject_type='product'`, `status='ok'` e a tarefa
  pedida, sempre o mais recente. Sem resultado, None.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from adspy import taxonomy
from adspy.jobs.scheduler import get_setting
from adspy.lexicon.concepts import HOME, cross_market
from adspy.models import AiResult, Product
from adspy.pricing import calc
from adspy.pricing.fx import to_decimal
from adspy.schemas.opportunity import (
    AiVerdict,
    ExecutiveSummary,
    FactorBrief,
    PricingSummary,
    RuleVerdict,
)
from adspy.scoring.opportunity_tasks import convert_price
from adspy.scoring.verdict import DEFAULT_THRESHOLDS, rule_summary, rule_verdict
from adspy.seeds.data import SETTINGS_DEFAULTS_STATIC

AI_VERDICT_TASK = "opportunity_verdict"
AI_SUMMARY_TASK = "executive_summary"
PRICING_KEYS = (
    "sale_price", "recommended_price", "min_price", "cpa_max", "profit", "margin_pct", "viable",
    "reason", "estimated_fields",
)


def _setting(db: Session, key: str) -> Any:
    valor = get_setting(db, key)
    return valor if valor is not None else SETTINGS_DEFAULTS_STATIC.get(key)


def thresholds(db: Session) -> dict:
    """Limites do veredito em vigor (`settings.opportunity_thresholds` sobre os padrões)."""
    salvo = _setting(db, "opportunity_thresholds")
    return {**DEFAULT_THRESHOLDS, **(salvo if isinstance(salvo, dict) else {})}


def pricing_defaults(db: Session) -> dict:
    """Custos padrão em vigor (o que faltar no banco vem de `SETTINGS_DEFAULTS_STATIC`)."""
    salvo = _setting(db, "pricing_defaults")
    padrao = dict(SETTINGS_DEFAULTS_STATIC["pricing_defaults"])  # type: ignore[arg-type]
    if isinstance(salvo, dict):
        padrao.update({k: v for k, v in salvo.items() if v is not None})
    return padrao


def category_label(chave: str | None) -> str | None:
    return taxonomy.LABELS.get(chave, chave) if chave else None


def market_price_brl(db: Session, p: Product) -> float | None:
    """Preço da loja em reais: o gravado pela nota ou, sem nota ainda, convertido agora."""
    if p.price_brl is not None:
        return float(p.price_brl)
    if p.price is None:
        return None
    rates = _setting(db, "fx_rates") or {}
    valor, _, _ = convert_price(p.price, p.currency, list(p.countries or []), rates)
    return valor


def sale_price_brl(
    db: Session, p: Product, inputs: Mapping[str, Any] | None = None
) -> float | None:
    """Preço de venda da conta: o informado pelo usuário vence o preço da loja."""
    informado = to_decimal((inputs if inputs is not None else p.pricing_input or {}).get(
        "sale_price_brl"
    ))
    if informado is not None and informado > 0:
        return float(informado)
    return market_price_brl(db, p)


def live_pricing(db: Session, p: Product) -> dict:
    """Conta de precificação do produto com os custos e padrões de agora."""
    return calc.compute(sale_price_brl(db, p), p.pricing_input or {}, pricing_defaults(db))


def pricing_summary(pricing: Mapping[str, Any] | None) -> PricingSummary | None:
    if not isinstance(pricing, Mapping):
        return None
    return PricingSummary(**{k: pricing.get(k) for k in PRICING_KEYS if pricing.get(k) is not None})


def factor_briefs(itens: Iterable[Any] | None) -> list[FactorBrief]:
    saida: list[FactorBrief] = []
    for item in itens or []:
        if isinstance(item, Mapping):
            try:
                saida.append(FactorBrief(**{k: item.get(k) for k in FactorBrief.model_fields}))
            except ValidationError:
                continue
    return saida


def verdict_of(p: Product, lim: Mapping[str, Any]) -> dict | None:
    """Veredito de regra do produto já calculado (None sem nota)."""
    if p.opportunity is None:
        return None
    return rule_verdict(p.opportunity, p.opp_confidence, p.pricing, lim)


def rule_summary_of(p: Product, lim: Mapping[str, Any]) -> ExecutiveSummary | None:
    veredito = verdict_of(p, lim)
    if veredito is None:
        return None
    return ExecutiveSummary(**rule_summary(p, p.opp_breakdown or {}, p.pricing, veredito, lim))


def rule_verdict_model(p: Product, lim: Mapping[str, Any]) -> RuleVerdict | None:
    veredito = verdict_of(p, lim)
    return RuleVerdict(**veredito) if veredito is not None else None


# ------------------------------------------------------------------ IA (T2)


def latest_ai(db: Session, product_ids: Iterable[int], task: str) -> dict[int, AiResult]:
    """Resultado de IA mais recente que deu certo, por produto."""
    ids = sorted({int(i) for i in product_ids})
    if not ids:
        return {}
    rows = db.execute(
        select(AiResult)
        .where(
            AiResult.subject_type == "product",
            AiResult.subject_id.in_(ids),
            AiResult.task == task,
            AiResult.status == "ok",
            AiResult.output.is_not(None),
        )
        .distinct(AiResult.subject_id)
        .order_by(AiResult.subject_id, AiResult.created_at.desc(), AiResult.id.desc())
    ).scalars()
    return {r.subject_id: r for r in rows}


def _texts(valor: Any) -> list[str]:
    if isinstance(valor, str):
        return [valor] if valor.strip() else []
    if isinstance(valor, list):
        return [str(v) for v in valor if v is not None and str(v).strip()]
    return []


def _num_or_text(valor: Any) -> float | str | None:
    if isinstance(valor, bool) or valor is None:
        return None
    if isinstance(valor, int | float):
        return float(valor)
    return str(valor)


def _num(valor: Any) -> float | None:
    d = to_decimal(valor)
    return round(float(d), 2) if d is not None else None


def ai_verdict_of(row: AiResult | None) -> AiVerdict | None:
    """`opportunity_verdict` da IA no formato do contrato; saída torta vira None."""
    if row is None or not isinstance(row.output, dict):
        return None
    o = row.output
    try:
        return AiVerdict(
            verdict=o.get("verdict"),
            label=o.get("label"),
            reasons=_texts(o.get("reasons")),
            risks=_texts(o.get("risks")),
            br_potential=o.get("br_potential") if isinstance(o.get("br_potential"), str) else None,
            br_adaptation=(
                o.get("br_adaptation") if isinstance(o.get("br_adaptation"), str) else None
            ),
            confidence=_num_or_text(o.get("confidence")),
            result_id=row.id,
            model=row.model,
            created_at=row.created_at,
        )
    except ValidationError:
        return None


def ai_summary_of(row: AiResult | None) -> ExecutiveSummary | None:
    """`executive_summary` da IA no formato do contrato; saída torta vira None."""
    if row is None or not isinstance(row.output, dict):
        return None
    o = row.output
    try:
        return ExecutiveSummary(
            potencial=o.get("potencial") if isinstance(o.get("potencial"), str) else None,
            por_que_funciona=_texts(o.get("por_que_funciona")),
            riscos=_texts(o.get("riscos")),
            preco_recomendado_brl=_num(o.get("preco_recomendado_brl")),
            cpa_maximo_brl=_num(o.get("cpa_maximo_brl")),
            veredito=o.get("veredito") if isinstance(o.get("veredito"), str) else None,
            texto=o.get("texto") if isinstance(o.get("texto"), str) else None,
            fonte="ia",
            result_id=row.id,
            created_at=row.created_at,
        )
    except ValidationError:
        return None


# ------------------------------------------------------------------ lá fora × Brasil (plano v6, E4)

_MARKET_SQL = text("""
SELECT upper(x.pais) AS country,
       sum(CASE WHEN c.is_active THEN greatest(c.active_ads, 1) ELSE 0 END) AS ads_active,
       count(DISTINCT c.id) AS creatives,
       count(DISTINCT c.page_id) AS pages,
       min(least(c.start_date, c.first_seen_at::date)) AS first_seen,
       max(c.last_seen_at::date) AS last_seen
FROM creatives c
CROSS JOIN LATERAL unnest(c.countries) AS x(pais)
WHERE c.product_id = :pid
  AND coalesce(x.pais, '') <> ''
  AND upper(x.pais) <> 'GLOBAL'
GROUP BY 1
""")


def product_market_gap(db: Session, product_id: int, hoje) -> dict[str, Any] | None:
    """O produto lá fora × no Brasil, contado pelos criativos dele (um país por linha).

    A situação (`so_fora`, `chegando`, `presente`, `saturado_br`) vem de `cross_market`, a mesma
    regra da tela de nichos sensíveis. Quando nenhuma cabe, os números vêm sem situação.
    None: o produto não tem criativo com país.
    """
    linhas = [dict(r._mapping) for r in db.execute(_MARKET_SQL, {"pid": product_id})]
    if not linhas:
        return None
    for r in linhas:
        for k in ("ads_active", "creatives", "pages"):
            r[k] = int(r[k] or 0)
    linhas.sort(key=lambda x: (x["country"] != HOME, -x["ads_active"], -x["creatives"],
                               x["country"]))
    casa = next((x for x in linhas if x["country"] == HOME), None)
    fora = [x for x in linhas if x["country"] != HOME]
    primeiras = [x["first_seen"] for x in fora if x["first_seen"]]
    ultimas = [x["last_seen"] for x in fora if x["last_seen"]]
    out: dict[str, Any] = {
        "status": None,
        "gap_days": None,
        "home": HOME,
        "home_ads_active": casa["ads_active"] if casa else 0,
        "home_creatives": casa["creatives"] if casa else 0,
        "home_pages": casa["pages"] if casa else 0,
        "home_first_seen": casa["first_seen"] if casa else None,
        "home_last_seen": casa["last_seen"] if casa else None,
        "abroad_ads_active": sum(x["ads_active"] for x in fora),
        "abroad_creatives": sum(x["creatives"] for x in fora),
        "abroad_pages": sum(x["pages"] for x in fora),
        "abroad_first_seen": min(primeiras) if primeiras else None,
        "abroad_last_seen": max(ultimas) if ultimas else None,
        "abroad_countries": [x["country"] for x in fora if x["ads_active"] > 0],
        "countries": linhas,
    }
    gaps = cross_market(
        [{**x, "concept": "produto"} for x in linhas], hoje, merge_translations=False,
        min_abroad_countries=1,  # um produto num país só já é "só lá fora"
    )
    if gaps:
        out["status"] = gaps[0].status
        out["gap_days"] = gaps[0].gap_days
    return out
