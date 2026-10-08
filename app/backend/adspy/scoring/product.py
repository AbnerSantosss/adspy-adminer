"""Temperatura (0 a 100 °C), confiança e faixa do produto: funções puras, sem banco.

Regras em `wiki/plano/criativos-campeoes-e-modelagem.md` §6:

- quatro sinais (anúncios ativos, criativos ativos, crescimento em 7 dias, velocidade em 72 h),
  cada um de 0 a 100, com pesos padrão 35/20/25/20 (`settings.temperature_weights`);
- sinal ausente sai da conta e o peso dele é redistribuído entre os presentes (soma sempre 100);
- crescimento só existe depois de 7 dias de sistema E com um snapshot do produto em `hoje − 9`
  a `hoje − 5`; antes disso a aba mostra um aviso e usa só volume;
- trava: produto com menos de 3 anúncios ativos não passa de 74 °C;
- faixas: 0–49 em teste · 50–74 aquecendo · 75–89 muito quente · 90–100 fervendo;
- confiança (dias de histórico): baixa (< 7), média (7 a 13), alta (14 ou mais).

`temp_breakdown` tem formato fixo, consumido pela interface:

    {"signals": [{"key", "label", "raw", "raw_label", "weight", "points", "available",
                  "base_weight"}], "band", "band_label", "cap_applied", "growth_note",
     "computed_at"}
"""

from __future__ import annotations

import copy
import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from adspy.seeds.data import SETTINGS_DEFAULTS_STATIC

SIGNALS = ("active_ads", "active_creatives", "growth", "velocity")
LABELS = {
    "active_ads": "Anúncios ativos",
    "active_creatives": "Criativos ativos",
    "growth": "Crescimento em 7 dias",
    "velocity": "Velocidade (72 h)",
}

BANDS = ("teste", "aquecendo", "muito_quente", "fervendo")
BAND_LABELS = {
    "teste": "Em teste",
    "aquecendo": "Aquecendo",
    "muito_quente": "Muito quente",
    "fervendo": "Fervendo",
}

GROWTH_MIN_SYSTEM_DAYS = 7
CAP_MIN_ADS = 3
CAP_VALUE = Decimal(74)
CONFIDENCE_MEDIUM_DAYS = 7
CONFIDENCE_HIGH_DAYS = 14

DEFAULT_WEIGHTS: dict[str, float] = dict(
    SETTINGS_DEFAULTS_STATIC["temperature_weights"]  # type: ignore[arg-type]
)

_CENT = Decimal("0.01")


# --------------------------------------------------------------------------- entrada e saída


@dataclass
class TempInput:
    """Tudo o que a temperatura precisa saber de um produto."""

    active_ads: int  # anúncios ativos (soma dos criativos ativos)
    active_creatives: int  # criativos ativos
    growth_pct: float | None  # variação % de anúncios ativos em 7 dias; None se indisponível
    new_creatives_72h: int  # criativos vistos pela primeira vez nas últimas 72 h
    system_days: int  # dias desde a primeira coleta do sistema
    today: date
    growth_delta: int | None = None  # variação absoluta em 7 dias (só para o texto)
    history_days: int | None = None  # dias de histórico do produto; None usa `system_days`


@dataclass
class TempResult:
    temperature: Decimal
    breakdown: dict
    confidence: str
    band: str


# --------------------------------------------------------------------------- sinais (0 a 100)


def active_ads_points(active_ads: int) -> float:
    """`min(100, 100 × ln(1 + A) / ln(101))`."""
    return min(100.0, 100.0 * math.log(1 + max(0, active_ads)) / math.log(101))


def active_creatives_points(active_creatives: int) -> float:
    """`min(100, 100 × ln(1 + K) / ln(21))`."""
    return min(100.0, 100.0 * math.log(1 + max(0, active_creatives)) / math.log(21))


def growth_points(pct: float) -> float:
    """Variação % de anúncios ativos, limitada a 0–100."""
    return max(0.0, min(100.0, pct))


def velocity_points(new_creatives_72h: int) -> float:
    """`min(100, criativos_novos_72h × 20)`."""
    return min(100.0, max(0, new_creatives_72h) * 20.0)


def band_of(temperature: Decimal | float) -> str:
    """Faixa pela temperatura arredondada para inteiro (o que a tela mostra)."""
    t = int(Decimal(str(temperature)).quantize(Decimal(1), ROUND_HALF_UP))
    if t >= 90:
        return "fervendo"
    if t >= 75:
        return "muito_quente"
    if t >= 50:
        return "aquecendo"
    return "teste"


def confidence_of(history_days: int) -> str:
    if history_days >= CONFIDENCE_HIGH_DAYS:
        return "alta"
    if history_days >= CONFIDENCE_MEDIUM_DAYS:
        return "media"
    return "baixa"


# --------------------------------------------------------------------------- textos


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


# --------------------------------------------------------------------------- pesos


def merge_weights(weights: Mapping | None) -> dict[str, float]:
    """Completa os pesos vindos do banco com os padrões (chaves que faltarem ou inválidas)."""
    w = dict(DEFAULT_WEIGHTS)
    if isinstance(weights, Mapping):
        for k, v in weights.items():
            if k in SIGNALS and isinstance(v, int | float) and not isinstance(v, bool):
                w[k] = float(v)
    return w


def normalize_weights(
    weights: Mapping[str, float], available: Mapping[str, bool]
) -> dict[str, Decimal]:
    """Pesos efetivos (somam exatamente 100) entre os sinais disponíveis; ausentes ficam em 0."""
    presentes = [k for k in SIGNALS if available.get(k)]
    saida = {k: Decimal(0) for k in SIGNALS}
    if not presentes:
        return saida
    bases = {k: max(0.0, float(weights.get(k, 0) or 0)) for k in presentes}
    total = sum(bases.values())
    if total <= 0:  # todos os pesos presentes zerados: divide por igual em vez de zerar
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


# --------------------------------------------------------------------------- temperatura


def growth_available(inp: TempInput) -> bool:
    return inp.growth_pct is not None and inp.system_days >= GROWTH_MIN_SYSTEM_DAYS


def _growth_note(inp: TempInput) -> str | None:
    if growth_available(inp):
        return None
    if inp.system_days < GROWTH_MIN_SYSTEM_DAYS:
        entra = inp.today + timedelta(days=GROWTH_MIN_SYSTEM_DAYS - max(0, inp.system_days))
        return f"Crescimento entra em {entra:%d/%m}"
    return "Sem coleta deste produto de cerca de 7 dias atrás: crescimento fora da conta"


def _raw_info(inp: TempInput) -> dict[str, tuple]:
    """Por sinal: (disponível, valor bruto, texto do valor bruto, pontos de 0 a 100)."""
    a = max(0, inp.active_ads)
    k = max(0, inp.active_creatives)
    v = max(0, inp.new_creatives_72h)
    out: dict[str, tuple] = {
        "active_ads": (True, a, _plural(a, "anúncio", "anúncios"), active_ads_points(a)),
        "active_creatives": (
            True, k, _plural(k, "criativo", "criativos"), active_creatives_points(k),
        ),
        "velocity": (
            True, v,
            "nenhum criativo novo em 72 h" if v == 0
            else f"{_plural(v, 'criativo novo', 'criativos novos')} em 72 h",
            velocity_points(v),
        ),
    }
    if growth_available(inp):
        pct = float(inp.growth_pct)  # type: ignore[arg-type]
        delta = (
            f"{inp.growth_delta:+d} anúncios em 7 dias ({pct:+.0f}%)"
            if inp.growth_delta is not None
            else f"{pct:+.0f}% em 7 dias"
        )
        out["growth"] = (True, round(pct, 1), delta, growth_points(pct))
    else:
        out["growth"] = (False, None, "indisponível", 0.0)
    return out


def _iso(now: datetime) -> str:
    return now.astimezone(UTC).isoformat(timespec="seconds")


def temperature(
    inp: TempInput, weights: Mapping | None = None, now: datetime | None = None
) -> TempResult:
    """Calcula temperatura, decomposição, confiança e faixa de um produto."""
    agora = now or datetime.now(UTC)
    w = merge_weights(weights)
    info = _raw_info(inp)
    disponiveis = {k: info[k][0] for k in SIGNALS}
    efetivos = normalize_weights(w, disponiveis)

    sinais = []
    total = Decimal(0)
    for k in SIGNALS:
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
    temp = max(Decimal(0), min(Decimal(100), total))
    cap = False
    if inp.active_ads < CAP_MIN_ADS and temp > CAP_VALUE:
        temp, cap = CAP_VALUE, True
    temp = temp.quantize(_CENT, ROUND_HALF_UP)

    banda = band_of(temp)
    historico = inp.system_days if inp.history_days is None else inp.history_days
    breakdown = {
        "signals": sinais,
        "band": banda,
        "band_label": BAND_LABELS[banda],
        "cap_applied": cap,
        "growth_note": _growth_note(inp),
        "computed_at": _iso(agora),
    }
    return TempResult(
        temperature=temp,
        breakdown=breakdown,
        confidence=confidence_of(max(0, historico)),
        band=banda,
    )


def default_weights() -> dict[str, float]:
    """Cópia dos pesos padrão (para testes e para a tela de configurações)."""
    return copy.deepcopy(DEFAULT_WEIGHTS)
