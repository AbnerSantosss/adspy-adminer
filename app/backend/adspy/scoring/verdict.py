"""Veredito de regra do produto (plano v4, T1; [[auditoria-filtros-produtos]] §8).

Puro, sem banco. A IA (T2) pode dar o próprio veredito em `ai_results`; este aqui sai sempre,
só com números, para o produto nunca ficar sem resposta.

- `descartar`: risco regulatório alto; ou preço conhecido e a conta não fecha; ou nota abaixo
  de `validate_min`.
- `modelar`: nota ≥ `model_min`, confiança ≥ `min_confidence`, risco não alto e a conta fecha.
- `validar`: o resto (inclusive produto bom sem preço, que ainda precisa da conta).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from adspy.scoring.opportunity import brl

DEFAULT_THRESHOLDS: dict[str, float] = {
    "model_min": 70, "validate_min": 50, "min_confidence": 0.45, "recommended_min": 55,
}
VERDICT_LABELS: dict[str, str] = {
    "modelar": "Recomendado para modelar",
    "validar": "Interessante, mas exige validação",
    "descartar": "Não recomendado",
}


def _limites(thresholds: Mapping[str, Any] | None) -> dict[str, float]:
    saida = dict(DEFAULT_THRESHOLDS)
    for chave, valor in (thresholds or {}).items():
        if chave in saida and isinstance(valor, int | float) and not isinstance(valor, bool):
            saida[chave] = float(valor)
    return saida


def _preco_conhecido(pricing: Mapping[str, Any] | None) -> bool:
    return bool(pricing) and pricing.get("sale_price") is not None


def rule_verdict(
    score: float | None,
    confidence: float | None,
    reg_risk: str | None,
    pricing: Mapping[str, Any] | None,
    thresholds: Mapping[str, Any] | None = None,
) -> dict:
    """`{verdict, label, reasons[]}` a partir da nota, da confiança, do risco e da conta."""
    lim = _limites(thresholds)
    nota = float(score or 0)
    conf = float(confidence or 0)
    viavel = bool(pricing and pricing.get("viable"))
    conhecido = _preco_conhecido(pricing)

    descarte: list[str] = []
    if reg_risk == "alto":
        descarte.append("Risco regulatório alto: princípio ativo de remédio (ANVISA)")
    if conhecido and not viavel:
        motivo = (pricing or {}).get("reason") or "a conta não fecha"
        descarte.append(f"Preço não sustenta o anúncio: {motivo}")
    if nota < lim["validate_min"]:
        descarte.append(f"Nota {nota:.0f} abaixo do mínimo de {lim['validate_min']:.0f}")
    if descarte:
        return {"verdict": "descartar", "label": VERDICT_LABELS["descartar"], "reasons": descarte}

    if nota >= lim["model_min"] and conf >= lim["min_confidence"] and viavel:
        motivos = [f"Nota {nota:.0f} (mínimo {lim['model_min']:.0f})",
                   f"Confiança de {conf:.0%} nos dados"]
        cpa = (pricing or {}).get("cpa_max")
        if cpa is not None:
            motivos.append(f"Conta fecha: CPA máximo de {brl(float(cpa))}")
        if reg_risk == "medio":
            motivos.append("Atenção: risco regulatório médio, cuidado com as alegações")
        return {"verdict": "modelar", "label": VERDICT_LABELS["modelar"], "reasons": motivos}

    motivos = []
    if nota < lim["model_min"]:
        motivos.append(
            f"Nota {nota:.0f}: boa, mas abaixo de {lim['model_min']:.0f} para modelar direto"
        )
    if conf < lim["min_confidence"]:
        motivos.append(f"Confiança baixa ({conf:.0%}): faltam dados reais")
    if not conhecido:
        motivos.append("Sem preço: falta fazer a conta de margem")
    if reg_risk == "medio":
        motivos.append("Risco regulatório médio: revisar as alegações")
    if not motivos:
        motivos.append("Precisa de teste antes de modelar")
    return {"verdict": "validar", "label": VERDICT_LABELS["validar"], "reasons": motivos}


def _potencial(score: float, thresholds: Mapping[str, Any] | None) -> str:
    lim = _limites(thresholds)
    if score >= lim["model_min"]:
        return "alto"
    if score >= lim["recommended_min"]:
        return "medio"
    return "baixo"


def rule_summary(
    product: Mapping[str, Any] | Any,
    opp: Mapping[str, Any],
    pricing: Mapping[str, Any] | None,
    verdict: Mapping[str, Any],
    thresholds: Mapping[str, Any] | None = None,
) -> dict:
    """Resumo no mesmo formato do `executive_summary` da IA, feito só com regra.

    `{potencial, por_que_funciona[], riscos[], preco_recomendado_brl, cpa_maximo_brl, veredito,
    texto, fonte: "regra"}`.
    """
    nome = product.get("title") if isinstance(product, Mapping) else getattr(product, "title", None)
    nome = nome or "Produto"
    nota = float(opp.get("score") or 0)
    potencial = _potencial(nota, thresholds)
    ups = [u["explain"] for u in opp.get("ups") or [] if u.get("explain")]
    riscos = [d["explain"] for d in opp.get("downs") or [] if d.get("explain")]
    if verdict.get("verdict") == "descartar":
        riscos += [r for r in verdict.get("reasons") or [] if r not in riscos]
    preco = (pricing or {}).get("recommended_price")
    cpa = (pricing or {}).get("cpa_max")

    partes = [f"{nome}: nota {nota:.0f} de 100, potencial {potencial}."]
    if ups:
        partes.append("A favor: " + "; ".join(ups[:3]) + ".")
    if riscos:
        partes.append("Contra: " + "; ".join(riscos[:3]) + ".")
    if preco is not None and cpa is not None:
        partes.append(
            f"Preço sugerido {brl(float(preco))}, CPA máximo {brl(float(cpa))}."
        )
    partes.append(f"Veredito: {verdict.get('label') or verdict.get('verdict')}.")
    return {
        "potencial": potencial,
        "por_que_funciona": ups,
        "riscos": riscos,
        "preco_recomendado_brl": round(float(preco), 2) if preco is not None else None,
        "cpa_maximo_brl": round(float(cpa), 2) if cpa is not None else None,
        "veredito": verdict.get("verdict"),
        "texto": " ".join(partes),
        "fonte": "regra",
    }
