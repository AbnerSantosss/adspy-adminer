"""Nota (0 a 100), confiança e selo do criativo: funções puras, sem banco.

Regras em `wiki/plano/criativos-campeoes-e-modelagem.md` §4 e §5:

- quatro sinais (tempo no ar, variações, crescimento em 7 dias, replicação), cada um de 0 a 100;
- sinal ausente sai da conta e o peso dele é redistribuído na proporção entre os presentes;
- confiança: alta (4 sinais), média (3), baixa (2 ou menos);
- selo: campeão > em ascensão > validado > em teste (ex-campeão para pausado que já foi campeão);
- `peak_badge` só sobe; criativo pausado mantém a última nota (congelada).

Pesos e limites chegam como dicts (as chaves `score_weights` e `badge_rules` de `settings`).
`score_breakdown` tem formato fixo, consumido pela interface:

    {"signals": [{"key", "label", "raw", "raw_label", "weight", "points", "available",
                  "base_weight"}], "badge_rule", "confidence_reason", "computed_at", "frozen"}
"""

from __future__ import annotations

import copy
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from adspy.seeds.data import SETTINGS_DEFAULTS_STATIC

SIGNALS = ("longevity", "variations", "growth", "replication")
# Sinal opcional (plano v3, C-03): faixa de impressões que a Meta publica para poucos anúncios.
# Nasce com peso 0 (desligado). Com peso 0 ele não aparece na decomposição nem muda a nota; a
# confiança continua contando só os quatro sinais principais.
OPTIONAL_SIGNALS = ("impressions",)
IMPRESSIONS_FULL_INDEX = 40  # índice de faixa da Meta que já vale 100 pontos
LABELS = {
    "longevity": "Tempo no ar",
    "variations": "Variações",
    "growth": "Crescimento",
    "replication": "Replicação",
    "impressions": "Impressões",
}

BADGES = ("teste", "validado", "ascensao", "campeao", "ex_campeao")
# Ordem para `peak_badge` ("melhor selo que já teve"). Segue a precedência das regras de selo.
BADGE_RANK = {"teste": 0, "validado": 1, "ascensao": 2, "campeao": 3, "ex_campeao": 3}
BADGE_NAMES = {
    "teste": "Em teste",
    "validado": "Validado",
    "ascensao": "Em ascensão",
    "campeao": "Campeão",
    "ex_campeao": "Ex-campeão",
}

GROWTH_WINDOW_DAYS = 7
GROWTH_TOLERANCE_DAYS = 2  # snapshot de hoje-9 a hoje-5

DEFAULT_WEIGHTS: dict[str, float] = dict(SETTINGS_DEFAULTS_STATIC["score_weights"])  # type: ignore[arg-type]
DEFAULT_BADGE_RULES: dict = copy.deepcopy(SETTINGS_DEFAULTS_STATIC["badge_rules"])  # type: ignore[arg-type]

_CENT = Decimal("0.01")


# --------------------------------------------------------------------------- entrada e saída


@dataclass
class ScoreInput:
    """Tudo o que a nota precisa saber de um criativo."""

    today: date
    is_active: bool = True
    days_active: int | None = None  # None: sem data de início (sinal ausente)
    active_ads: int = 1
    peak_active_ads: int = 1
    replicas: int = 1
    replication_available: bool = False  # só há replicação com hash perceptual da mídia
    impressions_index: int | None = None  # faixa de impressões da Meta; None = sem dado
    snapshots: Sequence[tuple[date, int]] = field(default_factory=tuple)  # (dia, active_ads)
    badge: str = "teste"  # selo atual
    peak_badge: str = "teste"
    inactive_since: date | None = None
    # nota anterior: usada quando o criativo está pausado (a nota fica congelada)
    prev_score: Decimal | float | None = None
    prev_confidence: str | None = None
    prev_breakdown: Mapping | None = None


@dataclass
class ScoreResult:
    score: Decimal
    breakdown: dict
    confidence: str
    badge: str
    peak_badge: str
    frozen: bool = False


# --------------------------------------------------------------------------- textos


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _dias(n: int) -> str:
    return _plural(n, "dia", "dias")


def _ha(n: int) -> str:
    return "desde hoje" if n <= 0 else f"há {_dias(n)}"


def _variacoes(n: int) -> str:
    return _plural(n, "variação ativa", "variações ativas")


def _num(x: float) -> str:
    return f"{x:.0f}" if abs(x - round(x)) < 0.05 else f"{x:.1f}".replace(".", ",")


# --------------------------------------------------------------------------- sinais (0 a 100)


def longevity_points(days: int) -> float:
    """dias 0–2: 5 · 3–6: 20 · 7–13: 45 · 14–29: 70 · 30–59: 90 · 60+: 100."""
    if days >= 60:
        return 100.0
    if days >= 30:
        return 90.0
    if days >= 14:
        return 70.0
    if days >= 7:
        return 45.0
    if days >= 3:
        return 20.0
    return 5.0


def variations_points(active_ads: int) -> float:
    """`min(100, 100 × ln(1 + C) / ln(31))`."""
    c = max(0, active_ads)
    return min(100.0, 100.0 * math.log(1 + c) / math.log(31))


def replication_points(replicas: int) -> float:
    """Páginas distintas com a mesma mídia: 1 → 0 · 2 → 50 · 3 → 75 · 4+ → 100."""
    if replicas >= 4:
        return 100.0
    if replicas == 3:
        return 75.0
    if replicas == 2:
        return 50.0
    return 0.0


def growth_baseline(
    snapshots: Sequence[tuple[date, int]], today: date
) -> tuple[date, int] | None:
    """Snapshot mais próximo de `hoje − 7`, entre `hoje − 9` e `hoje − 5`. None se não houver."""
    alvo = today - timedelta(days=GROWTH_WINDOW_DAYS)
    candidatos = [
        (dia, n)
        for dia, n in snapshots
        if abs((dia - alvo).days) <= GROWTH_TOLERANCE_DAYS
    ]
    if not candidatos:
        return None
    return min(candidatos, key=lambda s: (abs((s[0] - alvo).days), s[0]))


def growth_pct(active_now: int, active_before: int) -> float:
    """`(C_hoje − C_7d) / max(C_7d, 1) × 100` (sem limitar; quem usa para nota limita a 0–100)."""
    return (active_now - active_before) / max(active_before, 1) * 100.0


def growth_points(pct: float) -> float:
    return max(0.0, min(100.0, pct))


def impressions_points(index: int) -> float:
    """Faixa de impressões da Meta (índice crescente) em pontos de 0 a 100."""
    return max(0.0, min(100.0, index / IMPRESSIONS_FULL_INDEX * 100.0))


@dataclass
class _Metrics:
    days: int | None
    variations: int
    replicas: int
    growth_delta: int | None
    growth_pct: float | None


def _metrics(inp: ScoreInput) -> _Metrics:
    base = growth_baseline(inp.snapshots, inp.today)
    delta = pct = None
    if base is not None:
        delta = inp.active_ads - base[1]
        pct = growth_pct(inp.active_ads, base[1])
    return _Metrics(
        days=None if inp.days_active is None else max(0, inp.days_active),
        variations=max(0, inp.active_ads),
        replicas=max(1, inp.replicas),
        growth_delta=delta,
        growth_pct=pct,
    )


# --------------------------------------------------------------------------- pesos


def normalize_weights(
    weights: Mapping[str, float],
    available: Mapping[str, bool],
    keys: Sequence[str] = SIGNALS,
) -> dict[str, Decimal]:
    """Pesos efetivos (somam exatamente 100) entre os sinais disponíveis; ausentes ficam em 0."""
    presentes = [k for k in keys if available.get(k)]
    saida = {k: Decimal(0) for k in keys}
    if not presentes:
        return saida
    bases = {k: max(0.0, float(weights.get(k, 0) or 0)) for k in presentes}
    total = sum(bases.values())
    if total <= 0:  # todos os pesos presentes zerados: divide por igual em vez de zerar a nota
        bases = {k: 1.0 for k in presentes}
        total = float(len(presentes))
    for k in presentes:
        saida[k] = (Decimal(str(bases[k])) * 100 / Decimal(str(total))).quantize(
            _CENT, ROUND_HALF_UP
        )
    resto = Decimal(100) - sum(saida.values())
    if resto:  # sobra de arredondamento vai para o maior peso
        maior = max(presentes, key=lambda k: saida[k])
        saida[maior] += resto
    return saida


# --------------------------------------------------------------------------- selo


def _cond_ok(cond: Mapping, m: _Metrics) -> bool:
    """Uma condição é um dict de limites (todos precisam valer). Dado ausente nunca satisfaz."""
    for chave, limite in cond.items():
        if chave == "min_days":
            if m.days is None or m.days < limite:
                return False
        elif chave == "max_days":
            if m.days is None or m.days > limite:
                return False
        elif chave == "min_variations":
            if m.variations < limite:
                return False
        elif chave == "min_replicas":
            if m.replicas < limite:
                return False
        elif chave == "min_growth_pct":
            if m.growth_pct is None or m.growth_pct < limite:
                return False
        else:  # limite desconhecido: regra não satisfeita (melhor errar para baixo)
            return False
    return True


def _rule_match(rule: Mapping | None, m: _Metrics) -> Mapping | None:
    """Regra = limites diretos (todos valem) + lista `any` (pelo menos um grupo vale).

    Devolve a condição que explica o selo (o grupo de `any` que casou, somado aos limites
    diretos) ou None.
    """
    if not rule:
        return None
    diretos = {k: v for k, v in rule.items() if k != "any"}
    if not _cond_ok(diretos, m):
        return None
    grupos = rule.get("any")
    if grupos is None:
        return diretos
    for g in grupos:
        if _cond_ok(g, m):
            return {**diretos, **g}
    return None


def _explain(badge: str, cond: Mapping, m: _Metrics) -> str:
    nome = BADGE_NAMES[badge]
    if badge == "campeao":
        itens: list[str] = []
        if "min_variations" in cond:
            itens.append(_variacoes(m.variations))
        if "min_replicas" in cond:
            itens.append(f"copiado por {m.replicas} páginas")
        if "min_growth_pct" in cond and m.growth_pct is not None:
            itens.append(f"crescimento de {m.growth_pct:+.0f}% em 7 dias")
        texto = " e ".join(itens)
        if m.days is not None and "min_days" in cond:
            texto += f" {_ha(m.days)}" if "min_variations" in cond else f", no ar {_ha(m.days)}"
        return f"{nome}: {texto.strip(' ,')}"
    if badge == "ascensao":
        motivos = []
        if "min_variations" in cond:
            motivos.append(_variacoes(m.variations))
        if "min_growth_pct" in cond and m.growth_pct is not None:
            motivos.append(f"crescimento de {m.growth_pct:+.0f}% em 7 dias")
        no_ar = f"no ar {_ha(m.days)}" if m.days is not None else "recém-lançado"
        return f"{nome}: {no_ar} com {' e '.join(motivos)}"
    if badge == "validado":
        return f"{nome}: {_variacoes(m.variations)} {_ha(m.days or 0)}"
    return nome


def _explain_teste(rules: Mapping, m: _Metrics) -> str:
    val = rules.get("validado") or {}
    d = "sem data de início" if m.days is None else f"no ar {_ha(m.days)}"
    falta = (
        f"para virar Validado precisa de pelo menos {_dias(int(val['min_days']))} no ar e "
        f"{_variacoes(int(val['min_variations']))}"
        if "min_days" in val and "min_variations" in val
        else "ainda não atingiu os limites do selo Validado"
    )
    return f"{BADGE_NAMES['teste']}: {d} com {_variacoes(m.variations)}; {falta}"


def evaluate_badge(m_or_inp: ScoreInput | _Metrics, rules: Mapping) -> tuple[str, str]:
    """(selo pelas regras, frase que explica). Não olha se está ativo nem o selo anterior."""
    m = _metrics(m_or_inp) if isinstance(m_or_inp, ScoreInput) else m_or_inp
    for badge in ("campeao", "ascensao", "validado"):
        cond = _rule_match(rules.get(badge), m)
        if cond is not None:
            return badge, _explain(badge, cond, m)
    return "teste", _explain_teste(rules, m)


def best_badge(a: str, b: str) -> str:
    """Maior dos dois selos na ordem de `BADGE_RANK` (ex-campeão conta como campeão)."""
    maior = a if BADGE_RANK.get(a, 0) >= BADGE_RANK.get(b, 0) else b
    return "campeao" if maior == "ex_campeao" else maior


# --------------------------------------------------------------------------- nota


def merge_config(
    weights: Mapping | None, rules: Mapping | None
) -> tuple[dict[str, float], dict]:
    """Completa pesos e regras vindos do banco com os padrões (chaves que faltarem)."""
    w = dict(DEFAULT_WEIGHTS)
    if isinstance(weights, Mapping):
        w.update({k: v for k, v in weights.items() if k in SIGNALS + OPTIONAL_SIGNALS})
    r = copy.deepcopy(DEFAULT_BADGE_RULES)
    if isinstance(rules, Mapping):
        for k, v in rules.items():
            if isinstance(v, Mapping):
                r[k] = copy.deepcopy(dict(v))
    return w, r


def _raw_info(m: _Metrics, inp: ScoreInput) -> dict[str, tuple]:
    """Por sinal: (disponível, valor bruto, texto do valor bruto, pontos de 0 a 100)."""
    out: dict[str, tuple] = {}
    if m.days is None:
        out["longevity"] = (False, None, "sem data de início", 0.0)
    else:
        out["longevity"] = (True, m.days, _dias(m.days), longevity_points(m.days))
    out["variations"] = (
        True, m.variations, _plural(m.variations, "variação", "variações"),
        variations_points(m.variations),
    )
    if m.growth_pct is None or m.growth_delta is None:
        out["growth"] = (False, None, "sem coleta de cerca de 7 dias atrás", 0.0)
    else:
        out["growth"] = (
            True, round(m.growth_pct, 1),
            f"{m.growth_delta:+d} em 7 dias ({m.growth_pct:+.0f}%)",
            growth_points(m.growth_pct),
        )
    if not inp.replication_available:
        out["replication"] = (False, None, "mídia ainda sem hash para comparar", 0.0)
    else:
        rotulo = "sem réplicas" if m.replicas <= 1 else f"{m.replicas} réplicas"
        out["replication"] = (True, m.replicas, rotulo, replication_points(m.replicas))
    if inp.impressions_index is None:
        out["impressions"] = (False, None, "a Meta não publicou a faixa de impressões", 0.0)
    else:
        out["impressions"] = (
            True, inp.impressions_index, f"faixa {inp.impressions_index} da Meta",
            impressions_points(inp.impressions_index),
        )
    return out


_FALTA = {
    "longevity": "tempo no ar (sem data de início)",
    "growth": "crescimento (sem coleta de cerca de 7 dias atrás)",
    "replication": "replicação (mídia ainda sem hash)",
    "variations": "variações",
}


def _confidence(available: Mapping[str, bool]) -> tuple[str, str]:
    n = sum(1 for k in SIGNALS if available.get(k))
    nivel = "alta" if n >= 4 else "media" if n == 3 else "baixa"
    nome = {"alta": "Alta", "media": "Média", "baixa": "Baixa"}[nivel]
    if n >= 4:
        return nivel, f"{nome}: os 4 sinais estão disponíveis."
    faltam = ", ".join(_FALTA[k] for k in SIGNALS if not available.get(k))
    quantos = "só 1 de 4 sinais" if n == 1 else f"{n} de 4 sinais"
    return nivel, f"{nome}: {quantos} disponíveis. Falta: {faltam}."


def _iso(now: datetime) -> str:
    return now.astimezone(UTC).isoformat(timespec="seconds")


def score_creative(
    inp: ScoreInput,
    weights: Mapping | None = None,
    rules: Mapping | None = None,
    now: datetime | None = None,
) -> ScoreResult:
    """Calcula nota, decomposição, confiança, selo e `peak_badge` de um criativo."""
    agora = now or datetime.now(UTC)
    w, r = merge_config(weights, rules)
    peak_prev = inp.peak_badge if inp.peak_badge in BADGE_RANK else "teste"
    if peak_prev == "ex_campeao":
        peak_prev = "campeao"

    # ---- pausado com nota anterior: congela nota e confiança; só o selo pode virar ex-campeão
    if (
        not inp.is_active
        and inp.prev_score is not None
        and isinstance(inp.prev_breakdown, Mapping)
        and inp.prev_breakdown.get("signals")
    ):
        era_campeao = inp.badge in ("campeao", "ex_campeao") or peak_prev == "campeao"
        breakdown = dict(inp.prev_breakdown)
        breakdown["frozen"] = True
        if era_campeao:
            badge = "ex_campeao"
            quando = f" em {inp.inactive_since:%d/%m}" if inp.inactive_since else ""
            breakdown["badge_rule"] = f"{BADGE_NAMES[badge]}: pausado{quando}; já foi Campeão."
            peak = "campeao"
        else:
            badge = inp.badge if inp.badge in BADGE_RANK else "teste"
            peak = best_badge(peak_prev, badge)
        return ScoreResult(
            score=Decimal(str(inp.prev_score)).quantize(_CENT, ROUND_HALF_UP),
            breakdown=breakdown,
            confidence=inp.prev_confidence or "baixa",
            badge=badge,
            peak_badge=peak,
            frozen=True,
        )

    # ---- cálculo normal
    m = _metrics(inp)
    info = _raw_info(m, inp)
    # sinal opcional só entra na conta quando o usuário deu peso a ele
    chaves = SIGNALS + tuple(
        k for k in OPTIONAL_SIGNALS if float(w.get(k, 0) or 0) > 0
    )
    disponiveis = {k: info[k][0] for k in chaves}
    efetivos = normalize_weights(w, disponiveis, chaves)

    sinais = []
    total = Decimal(0)
    for k in chaves:
        ok, raw, rotulo, valor = info[k]
        pontos = (Decimal(str(valor)) * efetivos[k] / 100).quantize(_CENT, ROUND_HALF_UP)
        total += pontos
        sinais.append(
            {
                "key": k,
                "label": LABELS[k],
                "raw": raw,
                "raw_label": rotulo,
                "weight": float(efetivos[k]),
                "points": float(pontos),
                "available": ok,
                "base_weight": float(max(0.0, float(w.get(k, 0) or 0))),
            }
        )
    score = max(Decimal(0), min(Decimal(100), total))
    confianca, motivo_conf = _confidence(disponiveis)

    badge, frase = evaluate_badge(m, r)
    if not inp.is_active:
        # pausado sem nota anterior: calcula uma vez com o estado final do criativo
        if badge == "campeao" or peak_prev == "campeao" or inp.badge == "ex_campeao":
            badge = "ex_campeao"
            quando = f" em {inp.inactive_since:%d/%m}" if inp.inactive_since else ""
            frase = f"{BADGE_NAMES[badge]}: pausado{quando}; já foi Campeão."
    peak = best_badge(peak_prev, badge)

    breakdown = {
        "signals": sinais,
        "badge_rule": frase,
        "confidence_reason": motivo_conf,
        "computed_at": _iso(agora),
        "frozen": False,
    }
    return ScoreResult(
        score=score.quantize(_CENT, ROUND_HALF_UP),
        breakdown=breakdown,
        confidence=confianca,
        badge=badge,
        peak_badge=peak,
    )
