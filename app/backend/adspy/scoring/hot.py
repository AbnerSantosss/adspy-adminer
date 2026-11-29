"""Nota "modelar e vender rápido" de uma oferta sensível num país (plano v7, Escalando agora).

Função pura: recebe os agregados da oferta (só os criativos do país pedido) e devolve a nota de
0 a 100, a velocidade (`rapido` | `medio` | `dificil`) e as frases do "por quê". Sem banco.
Usada por `GET /sensitive/hot/offers`. Ver [[plano-v7-escalando-e-digitais]].

Três blocos somam 100 pontos:
- Tração agora (50): anúncios ativos (escala log), criativos novos em 7 dias, crescimento em 7 dias
  e saldo de anúncios em 72 h.
- Prova sem saturação (25): de 7 a 60 dias no ar é o ideal; de 1 a 5 anunciantes é o melhor.
- Facilidade de copiar (25): funil simples, sem VSL, preço e checkout conhecidos, conceito e gancho
  identificados (dá para modelar o ângulo).

`do_not_model` põe um teto baixo na nota e entra nos avisos.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Literal

Speed = Literal["rapido", "medio", "dificil"]

# pesos de cada parte (somam 100)
W_ADS = 20.0
W_NEW = 12.0
W_GROWTH = 12.0
W_DELTA = 6.0
W_DAYS = 15.0
W_ADVERTISERS = 10.0
W_FUNNEL = 12.0
W_PRICE = 4.0
W_CHECKOUT = 4.0
W_CONCEPT = 3.0
W_HOOK = 2.0

ADS_FULL = 100  # anúncios ativos que já valem a nota cheia
NEW_FULL = 15  # criativos novos em 7 dias que valem a nota cheia
GROWTH_FULL = 100.0  # % de crescimento em 7 dias que vale a nota cheia
DELTA_FULL = 20  # anúncios a mais em 72 h que valem a nota cheia

DNM_CAP = 25.0  # teto da nota de oferta marcada como "não modelar"
FAST = 70.0
MEDIUM = 45.0

# funil -> (facilidade de copiar 0-1, nome em português)
FUNNELS: dict[str, tuple[float, str]] = {
    "loja": (1.0, "loja"),
    "cod_form": (1.0, "pagamento na entrega"),
    "advertorial": (1.0, "advertorial"),
    "quiz": (1.0, "quiz"),
    "presell": (1.0, "pré-venda"),
    "lead_form": (0.85, "formulário"),
    "vsl": (0.6, "VSL"),
    "infoproduto": (0.6, "infoproduto"),
    "whatsapp": (0.4, "WhatsApp"),
    "telemedicina": (0.15, "consulta"),
}
UNKNOWN_FUNNEL = 0.5  # funil desconhecido: meio-termo
VSL_CAP = 0.6  # página com player de VSL: modelável, mas dá mais trabalho
HARD_FUNNEL = 0.45  # abaixo disso o funil entra nos avisos


@dataclass(frozen=True)
class HotScore:
    score: float
    speed: Speed
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def speed_of(score: float) -> Speed:
    if score >= FAST:
        return "rapido"
    if score >= MEDIUM:
        return "medio"
    return "dificil"


def _log_part(valor: float, cheio: float) -> float:
    """0 a 1 em escala log: `cheio` (ou mais) vale 1."""
    if valor <= 0:
        return 0.0
    return min(1.0, math.log1p(valor) / math.log1p(cheio))


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def _pct(valor: float) -> str:
    return f"{abs(valor):.0f}%"


def _days_part(dias: int) -> float:
    """Prova sem saturação: 7 a 60 dias no ar é o ideal."""
    if dias < 4:
        return 0.1
    if dias < 7:
        return 0.6
    if dias <= 60:
        return 1.0
    if dias <= 120:
        return 1.0 - 0.4 * (dias - 60) / 60
    return 0.3


def _advertisers_part(n: int) -> float:
    """Poucos anunciantes = já provado e pouco disputado; muitos = disputado."""
    if n <= 0:
        return 0.0
    if n <= 5:
        return 1.0
    if n <= 10:
        return 0.6
    if n <= 20:
        return 0.35
    return 0.15


def funnel_ease(funnel_types: Iterable[str]) -> tuple[float, str | None]:
    """Facilidade do funil mais comum (o primeiro conhecido da lista) e o nome dele."""
    for funil in funnel_types:
        if funil in FUNNELS:
            return FUNNELS[funil]
    return UNKNOWN_FUNNEL, None


def hot_score(
    *,
    active_ads: int,
    new_creatives_7d: int = 0,
    growth_7d_pct: float | None = None,
    growth_72h_delta: int = 0,
    days_active: int = 0,
    advertisers: int = 1,
    funnel_types: Iterable[str] = (),
    has_vsl: bool = False,
    has_price: bool = False,
    has_checkout: bool = False,
    concepts: int = 0,
    hooks: int = 0,
    do_not_model: bool = False,
) -> HotScore:
    """Nota de 0 a 100 de "modelar e vender rápido", com velocidade, motivos e avisos."""
    motivos: list[str] = []
    avisos: list[str] = []
    ativos = max(0, int(active_ads))
    novos = max(0, int(new_creatives_7d))
    delta = int(growth_72h_delta or 0)
    dias = max(0, int(days_active))
    anunciantes = max(0, int(advertisers))

    # tração agora
    nota = W_ADS * _log_part(ativos, ADS_FULL)
    if ativos >= 10:
        motivos.append(_plural(ativos, "anúncio ativo", "anúncios ativos"))
    elif ativos < 5:
        avisos.append(f"Só {_plural(ativos, 'anúncio ativo', 'anúncios ativos')}")
    nota += W_NEW * _log_part(novos, NEW_FULL)
    if novos > 0:
        motivos.append(
            f"{_plural(novos, 'criativo novo', 'criativos novos')} em 7 dias"
        )
    if growth_7d_pct is not None:
        g = float(growth_7d_pct)
        if g > 0:
            nota += W_GROWTH * min(1.0, g / GROWTH_FULL)
            if g >= 10:
                motivos.append(f"Cresceu {_pct(g)} em 7 dias")
        elif g <= -10:
            avisos.append(f"Caiu {_pct(g)} em 7 dias")
    if delta > 0:
        nota += W_DELTA * min(1.0, delta / DELTA_FULL)
        motivos.append(f"+{_plural(delta, 'anúncio', 'anúncios')} em 72 h")
    elif delta < 0:
        avisos.append(f"{_plural(abs(delta), 'anúncio', 'anúncios')} a menos em 72 h")

    # prova sem saturação
    nota += W_DAYS * _days_part(dias)
    if dias < 4:
        avisos.append(f"No ar há só {_plural(dias, 'dia', 'dias')}: ainda sem prova")
    elif 7 <= dias <= 60:
        motivos.append(f"No ar há {dias} dias")
    elif dias > 120:
        avisos.append(f"No ar há {dias} dias: pode estar saturado")
    nota += W_ADVERTISERS * _advertisers_part(anunciantes)
    if 1 <= anunciantes <= 5:
        motivos.append(f"Só {_plural(anunciantes, 'anunciante', 'anunciantes')}")
    elif anunciantes > 10:
        avisos.append(f"{anunciantes} anunciantes: disputado")

    # facilidade de copiar
    facilidade, nome = funnel_ease(funnel_types)
    if has_vsl and facilidade > VSL_CAP:
        facilidade = VSL_CAP
        avisos.append("Tem VSL: dá para modelar, mas dá mais trabalho")
    elif nome == "VSL":
        avisos.append("Funil com VSL: dá para modelar, mas dá mais trabalho")
    nota += W_FUNNEL * facilidade
    if nome is not None and facilidade >= 0.85:
        motivos.append(f"Funil simples: {nome}")
    elif nome is not None and facilidade < HARD_FUNNEL:
        avisos.append(f"Funil com {nome}: mais difícil de copiar")
    if has_price:
        nota += W_PRICE
        motivos.append("Preço conhecido")
    if has_checkout:
        nota += W_CHECKOUT
        motivos.append("Checkout conhecido")
    if concepts > 0:
        nota += W_CONCEPT
    if hooks > 0:
        nota += W_HOOK
    if concepts > 0 or hooks > 0:
        motivos.append("Ângulo identificado: dá para modelar")

    if do_not_model:
        nota = min(nota, DNM_CAP)
        avisos.insert(0, "Marcado como não modelar")

    nota = round(max(0.0, min(100.0, nota)), 1)
    return HotScore(score=nota, speed=speed_of(nota), reasons=motivos, warnings=avisos)


# ------------------------------------------------------------------ calor do nicho (visão geral)

HEAT_NEW = 35.0  # fatia de criativos novos em 7 dias
HEAT_GROWTH = 25.0  # crescimento médio em 7 dias
HEAT_ADS = 25.0  # anúncios ativos (escala log)
HEAT_ADVERTISERS = 15.0  # anunciantes (escala log)
NEW_SHARE_FULL = 0.4  # 40% de criativos novos na semana já é nicho fervendo
HEAT_GROWTH_FULL = 50.0
HEAT_ADS_FULL = 5000
HEAT_ADVERTISERS_FULL = 200


def niche_heat(
    *,
    creatives: int,
    new_creatives_7d: int,
    growth_7d_pct: float | None,
    active_ads: int,
    advertisers: int,
) -> float:
    """0 a 100: o quanto um nicho está aquecendo num país."""
    fatia = new_creatives_7d / creatives if creatives > 0 else 0.0
    calor = HEAT_NEW * min(1.0, fatia / NEW_SHARE_FULL)
    if growth_7d_pct is not None and growth_7d_pct > 0:
        calor += HEAT_GROWTH * min(1.0, float(growth_7d_pct) / HEAT_GROWTH_FULL)
    calor += HEAT_ADS * _log_part(active_ads, HEAT_ADS_FULL)
    calor += HEAT_ADVERTISERS * _log_part(advertisers, HEAT_ADVERTISERS_FULL)
    return round(max(0.0, min(100.0, calor)), 1)
