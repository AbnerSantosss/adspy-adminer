"""Opportunity Score do produto (plano v4, T1; fórmulas da [[auditoria-filtros-produtos]] §8).

Tudo puro (sem banco): quem chama junta os sinais e grava o resultado.

`compute(signals, weights) -> dict`:
- cada fator vira um número de 0 a 1 (`factor`); dado ausente vale 0,5 e sai `estimated: True`;
- `points = peso × fator`; `score = 100 × Σ points ÷ Σ pesos` (0 a 100; com os pesos padrão,
  que somam 100, é a soma direta dos pontos);
- `delta = peso × (fator − 0,5)` na mesma escala: quanto o fator puxou a nota para cima ou para
  baixo a partir da base 50. A soma dos deltas é `score − 50`;
- `confidence = Σ pesos com dado real ÷ Σ pesos`;
- `ups` / `downs`: os 3 fatores reais que mais subiram / baixaram a nota, com `explain` em
  português simples ("No ar há 42 dias", "Só 1 anunciante: pouca validação");
- `evidence_level`: `comprovada` só com evidência externa (`brazil_match.sold_count` ou
  `brazil_match.source`, ou alcance publicado pela Meta na UE); senão `sinal`.

Sinais (`signals`, todos opcionais; None = ausente):
`longevity_days`, `variations`, `recurrence_days` (dias vistos ativo nos últimos 14),
`growth_pct` (crescimento real em 7 dias, %), `similar` (cópias do criativo: tamanho do maior
grupo de mídia menos 1), `advertisers` (anunciantes distintos), `markets` (países), `br_fit` (0-1),
`cpa_max` (R$), `saturation` (0-1), `reg_risk` (`baixo|medio|alto`), `brazil_match` (dict) e
`eu_reach` (soma do alcance publicado na UE).

Auxiliares puras: `br_fit(...)`, `saturation(...)`, `reg_risk(...)` e `evidence_level(...)`.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any

from adspy.taxonomy import normalize, term_regex

NEUTRAL = 0.5
TOP_N = 3

DEFAULT_WEIGHTS: dict[str, float] = {
    "longevity": 14, "variations": 10, "recurrence": 10, "growth": 8, "similar": 8,
    "advertisers": 12, "markets": 5, "br_fit": 15, "margin": 8, "saturation": 5, "reg_risk": 5,
}
LABELS: dict[str, str] = {
    "longevity": "Tempo no ar",
    "variations": "Variações de anúncio",
    "recurrence": "Recorrência (14 dias)",
    "growth": "Crescimento",
    "similar": "Criativos semelhantes",
    "advertisers": "Vários anunciantes",
    "markets": "Países",
    "br_fit": "Adequação ao Brasil",
    "margin": "Margem viável",
    "saturation": "Saturação no Brasil",
    "reg_risk": "Risco regulatório",
}
# fator -> chave do sinal em `signals`
SIGNAL_OF: dict[str, str] = {
    "longevity": "longevity_days",
    "variations": "variations",
    "recurrence": "recurrence_days",
    "growth": "growth_pct",
    "similar": "similar",
    "advertisers": "advertisers",
    "markets": "markets",
    "br_fit": "br_fit",
    "margin": "cpa_max",
    "saturation": "saturation",
    "reg_risk": "reg_risk",
}
RISK_FACTOR = {"baixo": 1.0, "medio": 0.5, "alto": 0.0}
RISK_LEVELS = ("baixo", "medio", "alto")
MARGIN_REF_BRL = 60.0  # CPA máximo que já vale fator 1
ADVERTISERS_PEAK = 8  # acima disso a concorrência pesa (sino, pico entre 3 e 8 páginas)
MAX_PRICE_BR = 250.0


def _clip(x: float) -> float:
    return max(0.0, min(1.0, x))


def _num(v: Any) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def brl(valor: float) -> str:
    """R$ no formato brasileiro: 1234.5 -> "R$ 1.234,50"."""
    texto = f"{abs(valor):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{'-' if valor < 0 else ''}R$ {texto}"


def _plural(n: float, um: str, varios: str) -> str:
    return um if round(n) == 1 else varios


# ------------------------------------------------------------------ fatores


def advertisers_factor(n: float) -> float:
    """`ln(1+p)/ln(11)` até 8 anunciantes; acima disso cai devagar (concorrência em sino)."""
    base = _clip(math.log1p(max(n, 0)) / math.log(11))
    if n <= ADVERTISERS_PEAK:
        return base
    pico = math.log1p(ADVERTISERS_PEAK) / math.log(11)
    return _clip(pico * max(0.4, 1 - (n - ADVERTISERS_PEAK) / 40))


def factor_of(key: str, value: Any) -> float | None:
    """Fator 0-1 de um sinal; None se o sinal está ausente ou inválido."""
    if key == "reg_risk":
        return RISK_FACTOR.get(value) if isinstance(value, str) else None
    v = _num(value)
    if v is None:
        return None
    if key == "longevity":
        return _clip(math.log1p(max(v, 0)) / math.log(91))
    if key == "variations":
        return _clip(math.log1p(max(v, 0)) / math.log(31))
    if key == "recurrence":
        return _clip(v / 5)
    if key == "growth":
        return _clip((v + 50) / 150)
    if key == "similar":
        return _clip(math.log1p(max(v, 0)) / math.log(11))
    if key == "advertisers":
        return advertisers_factor(v)
    if key == "markets":
        return _clip(v / 4)
    if key == "br_fit":
        return _clip(v)
    if key == "margin":
        return _clip(v / MARGIN_REF_BRL)
    if key == "saturation":
        return _clip(1 - v)
    return None


def explain_of(key: str, value: Any, factor: float | None) -> str:
    """Frase curta em português sobre o fator."""
    if factor is None:
        return {
            "longevity": "Sem data de início: tempo no ar desconhecido",
            "variations": "Sem contagem de variações",
            "recurrence": "Sem histórico dos últimos 14 dias",
            "growth": "Sem histórico para medir crescimento",
            "similar": "Sem grupo de mídia: cópias desconhecidas",
            "advertisers": "Sem contagem de anunciantes",
            "markets": "Países desconhecidos",
            "br_fit": "Adequação ao Brasil não calculada",
            "margin": "Sem preço: margem desconhecida",
            "saturation": "Saturação no Brasil desconhecida",
            "reg_risk": "Risco regulatório não avaliado",
        }.get(key, "Dado ausente")
    v = _num(value)
    if key == "longevity":
        d = round(v or 0)
        return f"No ar há só {d} {_plural(d, 'dia', 'dias')}" if d < 7 else f"No ar há {d} dias"
    if key == "variations":
        n = round(v or 0)
        if n <= 1:
            return "Só 1 variação de anúncio"
        return f"{n} variações de anúncio"
    if key == "recurrence":
        n = round(v or 0)
        return f"Visto ativo em {n} {_plural(n, 'dia', 'dias')} dos últimos 14"
    if key == "growth":
        g = round(v or 0)
        if g > 0:
            return f"Anúncios ativos cresceram {g}% em 7 dias"
        if g < 0:
            return f"Anúncios ativos caíram {abs(g)}% em 7 dias"
        return "Anúncios ativos estáveis em 7 dias"
    if key == "similar":
        n = round(v or 0)
        if n <= 0:
            return "Sem cópias do criativo"
        return f"{n} {_plural(n, 'cópia', 'cópias')} do mesmo criativo"
    if key == "advertisers":
        n = round(v or 0)
        if n <= 1:
            return "Só 1 anunciante: pouca validação"
        if n > ADVERTISERS_PEAK:
            return f"{n} anunciantes: concorrência alta"
        return f"{n} anunciantes vendendo: produto validado"
    if key == "markets":
        n = round(v or 0)
        return f"Anunciado em {n} {_plural(n, 'país', 'países')}"
    if key == "br_fit":
        if factor >= 0.65:
            return "Boa adequação ao Brasil"
        if factor <= 0.4:
            return "Pouca adequação ao Brasil"
        return "Adequação média ao Brasil"
    if key == "margin":
        cpa = v or 0
        if cpa <= 0:
            return f"Preço não paga os custos: CPA máximo de {brl(cpa)}"
        if factor < 0.5:
            return f"Margem apertada: CPA máximo de {brl(cpa)}"
        return f"Margem boa: CPA máximo de {brl(cpa)}"
    if key == "saturation":
        if factor >= 0.65:
            return "Pouco saturado no Brasil"
        if factor <= 0.35:
            return "Mercado saturado no Brasil"
        return "Saturação média no Brasil"
    if key == "reg_risk":
        return {
            "baixo": "Risco regulatório baixo",
            "medio": "Risco regulatório médio: alegação de suplemento",
            "alto": "Risco regulatório alto: princípio ativo de remédio",
        }[value]
    return ""


# ------------------------------------------------------------------ nota


def evidence_level(brazil_match: Mapping[str, Any] | None, eu_reach: Any = None) -> str:
    """`comprovada` com venda no Brasil informada ou alcance publicado na UE; senão `sinal`."""
    if isinstance(brazil_match, Mapping) and (
        brazil_match.get("sold_count") or brazil_match.get("source")
    ):
        return "comprovada"
    alcance = _num(eu_reach)
    if alcance is not None and alcance > 0:
        return "comprovada"
    return "sinal"


def compute(signals: Mapping[str, Any], weights: Mapping[str, Any] | None = None) -> dict:
    """Nota de oportunidade 0-100 com decomposição. Ver o topo do módulo."""
    pesos: dict[str, float] = {}
    for chave, padrao in DEFAULT_WEIGHTS.items():
        bruto = _num((weights or {}).get(chave, padrao))
        pesos[chave] = max(bruto, 0.0) if bruto is not None else float(padrao)
    total = sum(pesos.values())
    escala = 100.0 / total if total > 0 else 0.0

    fatores: list[dict] = []
    real = 0.0
    soma = 0.0
    for chave, peso in pesos.items():
        valor = signals.get(SIGNAL_OF[chave])
        fator = factor_of(chave, valor)
        estimado = fator is None
        usado = NEUTRAL if estimado else fator
        if not estimado:
            real += peso
        soma += peso * usado
        fatores.append({
            "key": chave,
            "label": LABELS[chave],
            "weight": peso,
            "value": valor if not isinstance(valor, float) else round(valor, 3),
            "factor": round(usado, 3),
            "points": round(peso * usado * escala, 2),
            "delta": round(peso * (usado - NEUTRAL) * escala, 2),
            "estimated": estimado,
            "explain": explain_of(chave, valor, fator),
        })

    score = round(soma * escala, 1) if total > 0 else NEUTRAL * 100
    reais = [f for f in fatores if not f["estimated"]]
    ups = sorted((f for f in reais if f["delta"] > 0), key=lambda f: -f["delta"])[:TOP_N]
    downs = sorted((f for f in reais if f["delta"] < 0), key=lambda f: f["delta"])[:TOP_N]

    def resumo(f: dict) -> dict:
        return {k: f[k] for k in ("key", "label", "delta", "explain")}

    return {
        "score": score,
        "confidence": round(real / total, 3) if total > 0 else 0.0,
        "factors": fatores,
        "ups": [resumo(f) for f in ups],
        "downs": [resumo(f) for f in downs],
        "evidence_level": evidence_level(signals.get("brazil_match"), signals.get("eu_reach")),
    }


# ------------------------------------------------------------------ auxiliares


LATAM = frozenset({"BR", "MX", "CO", "CL", "PE", "AR", "EC", "UY", "PY", "BO", "VE", "GT", "PT"})
BR_PLATFORMS = ("shopify", "yampi", "cartpanda")
_TRADEMARK = term_regex([
    "marca registrada", "licenciado oficial", "produto licenciado", "officially licensed",
    "licensed product", "producto licenciado",
])
_SIZE_VOLTAGE = term_regex([
    "110v", "127v", "220v", "voltagem", "voltaje", "voltage", "us plug", "plug americano",
    "tabela de medidas", "guia de tamanhos", "size chart", "size guide", "guia de tallas",
    "tabla de tallas",
])
_SUBSCRIPTION = term_regex([
    "assinatura", "assinante", "subscription", "subscribe", "suscripcion", "suscribete",
    "mensalidade", "monthly plan", "plano mensal",
])
_US_DATES = term_regex([
    "thanksgiving", "4th of july", "fourth of july", "independence day", "memorial day",
    "labor day", "presidents day", "super bowl", "black friday usa",
])


def br_fit(
    *,
    countries: Iterable[str] | None = None,
    languages: Iterable[str] | None = None,
    price_brl: Any = None,
    store_platform: str | None = None,
    category: str | None = None,
    priority_categories: Iterable[str] | None = None,
    text: str | Iterable[str | None] | None = None,
) -> tuple[float, list[str]]:
    """Adequação ao Brasil (0-1) e os motivos, a partir da base 0,5.

    A favor: presença na América Latina ou anúncio em pt/es, preço até R$ 250, loja Shopify,
    Yampi ou Cartpanda, categoria prioritária. Contra: marca registrada (™/®, "licenciado"),
    produto que depende de tamanho ou voltagem, assinatura, datas comemorativas dos EUA.
    """
    valor = 0.5
    motivos: list[str] = []
    paises = {str(c).upper() for c in countries or [] if c}
    idiomas = {str(i).lower()[:2] for i in languages or [] if i}
    if paises & LATAM:
        valor += 0.15
        motivos.append("+ anunciado na América Latina")
    if idiomas & {"pt", "es"}:
        valor += 0.1
        motivos.append("+ anúncio em português ou espanhol")
    preco = _num(price_brl)
    if preco is not None and preco > 0:
        if preco <= MAX_PRICE_BR:
            valor += 0.1
            motivos.append(f"+ preço até {brl(MAX_PRICE_BR)}")
        else:
            valor -= 0.1
            motivos.append(f"- preço acima de {brl(MAX_PRICE_BR)}")
    if store_platform and any(p in store_platform.lower() for p in BR_PLATFORMS):
        valor += 0.05
        motivos.append(f"+ loja {store_platform}")
    if category and category in set(priority_categories or []):
        valor += 0.1
        motivos.append("+ categoria prioritária")

    if isinstance(text, str) or text is None:
        bruto = text or ""
    else:
        bruto = " | ".join(t for t in text if t)
    norm = normalize(bruto)
    if "™" in bruto or "®" in bruto or (_TRADEMARK and _TRADEMARK.search(norm)):
        valor -= 0.15
        motivos.append("- marca registrada")
    if _SIZE_VOLTAGE and _SIZE_VOLTAGE.search(norm):
        valor -= 0.1
        motivos.append("- depende de tamanho ou voltagem")
    if _SUBSCRIPTION and _SUBSCRIPTION.search(norm):
        valor -= 0.1
        motivos.append("- venda por assinatura")
    if _US_DATES and _US_DATES.search(norm):
        valor -= 0.1
        motivos.append("- data comemorativa dos EUA")
    return round(_clip(valor), 3), motivos


def saturation(br_pages: Any, age_days: Any, pause_rate: Any) -> float:
    """Saturação no Brasil (0-1): `0,5·ln(1+páginas_BR)/ln(21) + 0,3·min(1, idade/120) +
    0,2·taxa_de_pausa`. Valor ausente conta 0."""
    paginas = max(_num(br_pages) or 0.0, 0.0)
    idade = max(_num(age_days) or 0.0, 0.0)
    pausa = _clip(_num(pause_rate) or 0.0)
    s = 0.5 * math.log1p(paginas) / math.log(21) + 0.3 * min(1.0, idade / 120) + 0.2 * pausa
    return round(_clip(s), 3)


ACTIVE_INGREDIENTS = (
    "tadalafil*", "sildenafil*", "minoxidil", "finasterid*", "semaglutid*", "tirzepatid*",
    "sibutramin*", "ozempic", "mounjaro", "wegovy", "viagra", "cialis", "liraglutid*",
    "saxenda", "orlistat*",
)
SUPPLEMENT_CLAIMS = (
    "suplement*", "supplement*", "capsula*", "capsule*", "comprimido*", "pastilla*", "gomitas",
    "gummies", "gummy", "formula natural", "100 natural", "fitoterapic*", "cha", "tratamento",
    "tratamiento", "treatment", "cura", "cure", "remedio*", "remedy", "clinicamente",
    "clinically", "anvisa", "fda",
)
_ACTIVE = term_regex(ACTIVE_INGREDIENTS)
_CLAIMS = term_regex(SUPPLEMENT_CLAIMS)
HEALTH_CATEGORIES = frozenset({
    "desempenho_masculino", "calvicie", "emagrecimento", "diabetes_glicemia", "sono_ansiedade",
    "visao_audicao",
})


def reg_risk(
    text: str | Iterable[str | None] | None, category: str | None = None
) -> tuple[str, list[str]]:
    """Risco regulatório (`baixo|medio|alto`) e os termos que pesaram.

    Alto: princípio ativo de remédio (ANVISA RDC 96/2008). Médio: alegação de suplemento ou de
    tratamento (RDC 243/2018 e política de saúde da Meta); categoria de saúde sozinha também é
    médio. Baixo: o resto.
    """
    if isinstance(text, str) or text is None:
        norm = normalize(text or "")
    else:
        norm = normalize(" | ".join(t for t in text if t))
    ativos = sorted({m.group(0) for m in _ACTIVE.finditer(norm)}) if _ACTIVE else []
    if ativos:
        return "alto", ativos
    alegacoes = sorted({m.group(0) for m in _CLAIMS.finditer(norm)}) if _CLAIMS else []
    if alegacoes:
        return "medio", alegacoes
    if category in HEALTH_CATEGORIES:
        return "medio", [f"categoria:{category}"]
    return "baixo", []


def risk_at_most(level: str | None, maximo: str) -> bool:
    """`level` é no máximo `maximo` na ordem baixo < medio < alto (None conta como baixo)."""
    nivel = RISK_LEVELS.index(level) if level in RISK_LEVELS else 0
    return nivel <= RISK_LEVELS.index(maximo)
