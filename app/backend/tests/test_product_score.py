"""Temperatura do produto: funções puras (pesos, renormalização, trava, faixas, confiança)."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from adspy.scoring import product as P
from adspy.scoring.product import TempInput, temperature

HOJE = date(2026, 10, 4)
AGORA = datetime(2026, 10, 4, 15, 0, tzinfo=UTC)


def _inp(**kw) -> TempInput:
    base = dict(
        active_ads=10, active_creatives=4, growth_pct=50.0, new_creatives_72h=2,
        system_days=30, today=HOJE,
    )
    base.update(kw)
    return TempInput(**base)


def _sinais(res) -> dict[str, dict]:
    return {s["key"]: s for s in res.breakdown["signals"]}


# ------------------------------------------------------------------ sinais


def test_pontos_de_anuncios_ativos():
    assert P.active_ads_points(0) == 0
    assert P.active_ads_points(100) == pytest.approx(100.0)
    assert P.active_ads_points(5000) == 100.0  # limitado a 100
    assert P.active_ads_points(10) == pytest.approx(100 * math.log(11) / math.log(101))


def test_pontos_de_criativos_ativos():
    assert P.active_creatives_points(0) == 0
    assert P.active_creatives_points(20) == pytest.approx(100.0)
    assert P.active_creatives_points(400) == 100.0


def test_pontos_de_crescimento_e_velocidade():
    assert P.growth_points(-30) == 0
    assert P.growth_points(42.5) == 42.5
    assert P.growth_points(900) == 100
    assert P.velocity_points(0) == 0
    assert P.velocity_points(3) == 60
    assert P.velocity_points(9) == 100


# ------------------------------------------------------------------ pesos


def test_pesos_padrao_35_20_25_20():
    assert P.DEFAULT_WEIGHTS == {
        "active_ads": 35, "active_creatives": 20, "growth": 25, "velocity": 20,
    }


def test_merge_ignora_chaves_invalidas_e_completa_as_que_faltam():
    w = P.merge_weights({"active_ads": 50, "growth": "x", "outra": 9, "velocity": True})
    assert w == {"active_ads": 50, "active_creatives": 20, "growth": 25, "velocity": 20}
    assert P.merge_weights(None) == P.DEFAULT_WEIGHTS


def test_normalize_soma_sempre_100():
    ok = dict.fromkeys(P.SIGNALS, True)
    assert sum(P.normalize_weights(P.DEFAULT_WEIGHTS, ok).values()) == 100
    sem = {**ok, "growth": False}
    pesos = P.normalize_weights(P.DEFAULT_WEIGHTS, sem)
    assert pesos["growth"] == 0
    assert sum(pesos.values()) == 100
    # 35/75 = 46,67; a sobra de arredondamento (-0,01) sai do maior peso
    assert pesos["active_ads"] == Decimal("46.66")


def test_normalize_pesos_zerados_dividem_por_igual():
    ok = dict.fromkeys(P.SIGNALS, True)
    pesos = P.normalize_weights(dict.fromkeys(P.SIGNALS, 0), ok)
    assert sum(pesos.values()) == 100
    assert pesos["active_ads"] == pesos["velocity"] == Decimal("25")


def test_normalize_sem_nenhum_sinal():
    assert sum(P.normalize_weights(P.DEFAULT_WEIGHTS, {}).values()) == 0


# ------------------------------------------------------------------ temperatura


def test_temperatura_com_os_quatro_sinais():
    res = temperature(_inp(), now=AGORA)
    esperado = (
        P.active_ads_points(10) * 0.35
        + P.active_creatives_points(4) * 0.20
        + 50 * 0.25
        + 40 * 0.20
    )
    assert float(res.temperature) == pytest.approx(esperado, abs=0.05)
    s = _sinais(res)
    assert [s[k]["weight"] for k in P.SIGNALS] == [35.0, 20.0, 25.0, 20.0]
    assert all(x["available"] for x in s.values())
    assert sum(x["points"] for x in s.values()) == pytest.approx(float(res.temperature), abs=0.02)
    assert res.breakdown["growth_note"] is None
    assert res.breakdown["computed_at"] == "2026-10-04T15:00:00+00:00"


def test_crescimento_ausente_sai_da_conta_e_redistribui():
    res = temperature(_inp(growth_pct=None), now=AGORA)
    s = _sinais(res)
    assert s["growth"]["available"] is False and s["growth"]["weight"] == 0
    assert s["growth"]["points"] == 0
    assert s["growth"]["raw_label"] == "indisponível"
    assert sum(x["weight"] for x in s.values()) == pytest.approx(100.0)
    assert s["active_ads"]["weight"] == pytest.approx(46.66)
    assert "7 dias" in res.breakdown["growth_note"]


def test_sem_crescimento_nos_primeiros_7_dias_do_sistema():
    res = temperature(_inp(system_days=3, growth_pct=80.0), now=AGORA)
    s = _sinais(res)
    assert s["growth"]["available"] is False
    assert res.breakdown["growth_note"] == "Crescimento entra em 08/10"  # hoje + (7 - 3)
    # com 7 dias de sistema o crescimento entra
    assert _sinais(temperature(_inp(system_days=7), now=AGORA))["growth"]["available"] is True


def test_trava_de_74_graus_com_menos_de_3_anuncios():
    pesos = {"active_ads": 0, "active_creatives": 50, "growth": 25, "velocity": 25}
    forte = _inp(active_ads=2, active_creatives=40, growth_pct=300.0, new_creatives_72h=9)
    res = temperature(forte, pesos, now=AGORA)
    assert res.temperature == Decimal("74.00")
    assert res.breakdown["cap_applied"] is True
    assert res.band == "aquecendo"
    # com 3 anúncios a trava não vale
    livre = temperature(_inp(**{**forte.__dict__, "active_ads": 3}), pesos, now=AGORA)
    assert livre.temperature == Decimal("100.00")
    assert livre.breakdown["cap_applied"] is False
    assert livre.band == "fervendo"


def test_trava_nao_sobe_temperatura_baixa():
    res = temperature(_inp(active_ads=1, active_creatives=1, growth_pct=0, new_creatives_72h=0))
    assert res.temperature < 74
    assert res.breakdown["cap_applied"] is False


def test_produto_vazio_fica_em_zero():
    res = temperature(
        _inp(active_ads=0, active_creatives=0, growth_pct=None, new_creatives_72h=0,
             system_days=0)
    )
    assert res.temperature == Decimal("0.00")
    assert res.band == "teste"


def test_textos_em_portugues():
    s = _sinais(temperature(_inp(active_ads=1, active_creatives=1, new_creatives_72h=1,
                                 growth_delta=4), now=AGORA))
    assert s["active_ads"]["raw_label"] == "1 anúncio"
    assert s["active_creatives"]["raw_label"] == "1 criativo"
    assert s["velocity"]["raw_label"] == "1 criativo novo em 72 h"
    assert s["growth"]["raw_label"] == "+4 anúncios em 7 dias (+50%)"
    nada = _sinais(temperature(_inp(new_creatives_72h=0), now=AGORA))
    assert nada["velocity"]["raw_label"] == "nenhum criativo novo em 72 h"
    assert nada["velocity"]["label"] == "Velocidade (72 h)"


# ------------------------------------------------------------------ faixas e confiança


@pytest.mark.parametrize(
    "valor,faixa",
    [
        (0, "teste"), (49.4, "teste"), (49.5, "aquecendo"), (50, "aquecendo"),
        (74, "aquecendo"), (74.5, "muito_quente"), (89, "muito_quente"), (89.5, "fervendo"),
        (100, "fervendo"),
    ],
)
def test_faixas(valor, faixa):
    assert P.band_of(valor) == faixa
    assert P.band_of(Decimal(str(valor))) == faixa


def test_rotulos_das_faixas_no_breakdown():
    res = temperature(_inp(active_ads=100, active_creatives=20, growth_pct=100,
                           new_creatives_72h=5), now=AGORA)
    assert res.band == "fervendo"
    assert res.breakdown["band_label"] == "Fervendo"


@pytest.mark.parametrize(
    "dias,conf", [(0, "baixa"), (6, "baixa"), (7, "media"), (13, "media"), (14, "alta"),
                  (60, "alta")],
)
def test_confianca_por_dias_de_historico(dias, conf):
    assert P.confidence_of(dias) == conf
    assert temperature(_inp(system_days=dias), now=AGORA).confidence == conf


def test_historico_do_produto_manda_na_confianca():
    # sistema antigo, produto novo: a confiança vem do histórico do produto
    res = temperature(_inp(system_days=40, history_days=2), now=AGORA)
    assert res.confidence == "baixa"
