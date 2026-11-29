"""Opportunity Score, adequação ao Brasil, saturação, risco e veredito de regra (T1 do plano v4)."""

import math

import pytest

from adspy.pricing import calc
from adspy.scoring import opportunity as opp
from adspy.scoring.verdict import VERDICT_LABELS, rule_summary, rule_verdict

STRONG = {
    "longevity_days": 180, "variations": 30, "growth_pct": 100,
    "similar": 10, "advertisers": 8, "markets": 4, "br_fit": 1.0, "cpa_max": 60,
    "saturation": 0.0,
}


def _factor(res, key):
    return next(f for f in res["factors"] if f["key"] == key)


# ------------------------------------------------------------------ compute


def test_sem_sinais_vale_50_com_confianca_zero():
    res = opp.compute({}, None)
    assert res["score"] == 50.0
    assert res["confidence"] == 0.0
    assert all(f["estimated"] and f["factor"] == 0.5 for f in res["factors"])
    assert res["ups"] == [] and res["downs"] == []
    assert res["evidence_level"] == "sinal"
    # fator com peso zero (recorrência) não aparece; risco regulatório não é mais fator
    assert [f["key"] for f in res["factors"]] == [
        k for k, peso in opp.DEFAULT_WEIGHTS.items() if peso > 0
    ]
    assert {"recurrence", "reg_risk"}.isdisjoint(f["key"] for f in res["factors"])


def test_sinais_maximos_chegam_perto_de_100():
    res = opp.compute(STRONG, opp.DEFAULT_WEIGHTS)
    assert res["confidence"] == 1.0
    assert res["score"] >= 98  # anunciantes dá 0,916 com 8 páginas, não 1,0
    assert all(not f["estimated"] for f in res["factors"])


def test_pontos_e_deltas_somam_a_nota():
    sinais = {"longevity_days": 42, "advertisers": 1, "cpa_max": 12}
    res = opp.compute(sinais, opp.DEFAULT_WEIGHTS)
    assert math.isclose(sum(f["points"] for f in res["factors"]), res["score"], abs_tol=0.1)
    assert math.isclose(sum(f["delta"] for f in res["factors"]), res["score"] - 50, abs_tol=0.1)
    pesos_reais = 18 + 15 + 8
    assert res["confidence"] == round(pesos_reais / 95, 3)


def test_risco_regulatorio_nao_mexe_na_nota():
    sinais = {"longevity_days": 42, "advertisers": 4, "cpa_max": 30}
    notas = {
        opp.compute({**sinais, "reg_risk": risco}, None)["score"]
        for risco in (None, "baixo", "medio", "alto")
    }
    assert len(notas) == 1


def test_dado_ausente_puxa_menos_para_o_meio():
    """Só fator real entra na média; a falta de dado encolhe o desvio pela raiz da confiança."""
    res = opp.compute({"longevity_days": 180}, opp.DEFAULT_WEIGHTS)
    confianca = 18 / 95
    assert res["confidence"] == round(confianca, 3)
    assert res["score"] == pytest.approx(50 + 50 * math.sqrt(confianca), abs=0.1)
    # na conta antiga (ausente = 0,5 na média) daria 50 + 50 × confiança, bem mais perto de 50
    assert res["score"] > 50 + 50 * confianca + 5


def test_pesos_que_nao_somam_100_continuam_em_0_a_100():
    pesos = {k: v * 3 for k, v in opp.DEFAULT_WEIGHTS.items()}
    a = opp.compute(STRONG, pesos)
    b = opp.compute(STRONG, opp.DEFAULT_WEIGHTS)
    assert a["score"] == b["score"]
    assert _factor(a, "longevity")["weight"] == 54


def test_peso_zero_some_da_nota():
    pesos = {k: 0 for k in opp.DEFAULT_WEIGHTS} | {"longevity": 10}
    res = opp.compute({"longevity_days": 180, "advertisers": 0}, pesos)
    assert res["score"] == 100.0
    assert res["confidence"] == 1.0


def test_peso_invalido_cai_no_padrao():
    res = opp.compute({}, {"longevity": "x", "variations": None})
    assert _factor(res, "longevity")["weight"] == 18
    assert _factor(res, "variations")["weight"] == 13


def test_ups_e_downs_top_3_com_explicacao():
    sinais = {
        "longevity_days": 180, "variations": 30, "advertisers": 6, "markets": 4,
        "cpa_max": 5, "reg_risk": "alto", "saturation": 0.9, "growth_pct": -50,
    }
    res = opp.compute(sinais, opp.DEFAULT_WEIGHTS)
    assert len(res["ups"]) == 3 and len(res["downs"]) == 3
    assert res["ups"][0]["key"] == "longevity"
    assert res["ups"][0]["explain"] == "No ar há 180 dias"
    assert {d["key"] for d in res["downs"]} == {"margin", "growth", "saturation"}
    deltas = [u["delta"] for u in res["ups"]]
    assert deltas == sorted(deltas, reverse=True)


def test_estimados_nao_entram_em_ups_e_downs():
    res = opp.compute({"advertisers": 1}, opp.DEFAULT_WEIGHTS)
    assert [d["key"] for d in res["downs"]] == ["advertisers"]
    assert res["downs"][0]["explain"] == "Só 1 anunciante: pouca validação"
    assert _factor(res, "margin")["explain"] == "Sem preço: margem desconhecida"


@pytest.mark.parametrize(
    "key,value,esperado",
    [
        ("longevity", 0, 0.0),
        ("longevity", 90, 0.868),  # 90 dias já não é o teto: só 180 ou mais
        ("longevity", 180, 1.0),
        ("longevity", 500, 1.0),
        ("variations", 30, 1.0),
        ("recurrence", 5, 1.0),
        ("recurrence", 2, 0.4),
        ("growth", -50, 0.0),
        ("growth", 100, 1.0),
        ("growth", 25, 0.5),
        ("similar", 10, 1.0),
        ("markets", 2, 0.5),
        ("markets", 9, 1.0),
        ("br_fit", 0.7, 0.7),
        ("margin", 30, 0.5),
        ("margin", -10, 0.0),
        ("saturation", 0.2, 0.8),
    ],
)
def test_normalizacoes(key, value, esperado):
    assert opp.factor_of(key, value) == pytest.approx(esperado, abs=1e-3)


@pytest.mark.parametrize("value", [None, "abc", float("nan"), True])
def test_fator_ausente(value):
    assert opp.factor_of("longevity", value) is None


def test_anunciantes_em_sino():
    f = [opp.advertisers_factor(n) for n in (1, 3, 8, 12, 30, 100)]
    assert f[0] < f[1] < f[2]
    assert f[2] > f[3] > f[4]
    assert f[5] == pytest.approx(f[2] * 0.4, abs=1e-3)
    assert opp.advertisers_factor(10) == pytest.approx(math.log(9) / math.log(11) * 0.95, abs=1e-3)


@pytest.mark.parametrize(
    "key,value,frase",
    [
        ("longevity", 3, "No ar há só 3 dias"),
        ("longevity", 1, "No ar há só 1 dia"),
        ("variations", 1, "Só 1 variação de anúncio"),
        ("advertisers", 20, "20 anunciantes: concorrência alta"),
        ("advertisers", 5, "5 anunciantes vendendo: produto validado"),
        ("markets", 1, "Anunciado em 1 país"),
        ("margin", 12, "Margem apertada: CPA máximo de R$ 12,00"),
        ("margin", 45.5, "Margem boa: CPA máximo de R$ 45,50"),
        ("growth", -20, "Anúncios ativos caíram 20% em 7 dias"),
    ],
)
def test_explicacoes(key, value, frase):
    assert opp.explain_of(key, value, opp.factor_of(key, value)) == frase


def test_brl():
    assert opp.brl(1234.5) == "R$ 1.234,50"
    assert opp.brl(0) == "R$ 0,00"
    assert opp.brl(-5) == "-R$ 5,00"


# ------------------------------------------------------------------ evidência


def test_evidencia():
    assert opp.evidence_level(None) == "sinal"
    assert opp.evidence_level({}) == "sinal"
    assert opp.evidence_level({"sold_count": 120}) == "comprovada"
    assert opp.evidence_level({"source": "mercado livre"}) == "comprovada"
    assert opp.evidence_level(None, 15000) == "comprovada"
    assert opp.evidence_level(None, 0) == "sinal"
    res = opp.compute({"brazil_match": {"sold_count": 3}}, None)
    assert res["evidence_level"] == "comprovada"


# ------------------------------------------------------------------ br_fit


def test_br_fit_base_e_limite():
    valor, motivos = opp.br_fit()
    assert valor == 0.5 and motivos == []
    valor, motivos = opp.br_fit(
        countries=["MX", "US"], languages=["es"], price_brl=99.9, store_platform="Shopify",
        category="calvicie", priority_categories=["calvicie"],
    )
    assert valor == 1.0
    assert len(motivos) == 5


def test_br_fit_contra():
    valor, motivos = opp.br_fit(
        countries=["US"], price_brl=899,
        text=["Nike® original, size chart below", "Thanksgiving sale! Subscription box"],
    )
    assert valor == 0.0  # 0,5 - 0,55 limitado a zero
    assert "- marca registrada" in motivos
    assert "- depende de tamanho ou voltagem" in motivos
    assert "- venda por assinatura" in motivos
    assert "- data comemorativa dos EUA" in motivos
    assert "- preço acima de R$ 250,00" in motivos


def test_br_fit_voltagem_e_texto_string():
    valor, motivos = opp.br_fit(text="Disponível em 110v e 220v")
    assert valor == 0.4 and motivos == ["- depende de tamanho ou voltagem"]
    # "original" sozinho não é marca registrada
    assert opp.br_fit(text="Produto original com garantia")[0] == 0.5


# ------------------------------------------------------------------ saturação


def test_saturacao():
    assert opp.saturation(0, 0, 0) == 0.0
    assert opp.saturation(20, 120, 1) == 1.0
    assert opp.saturation(None, None, None) == 0.0
    meio = opp.saturation(4, 60, 0.5)
    esperado = 0.5 * math.log(5) / math.log(21) + 0.3 * 0.5 + 0.2 * 0.5
    assert meio == pytest.approx(esperado, abs=1e-3)
    assert opp.saturation(500, 1000, 3) == 1.0


# ------------------------------------------------------------------ risco


@pytest.mark.parametrize(
    "texto,nivel",
    [
        ("Gel com tadalafila para desempenho", "alto"),
        ("Minoxidil 5% para barba", "alto"),
        ("Canetas de semaglutida sem receita", "alto"),
        ("Tirzepatide pens", "alto"),
        ("Suplemento natural em cápsulas", "medio"),
        ("Gummies for sleep", "medio"),
        ("Tratamiento para la artritis", "medio"),
        ("Clinicamente comprovado", "medio"),
        ("Organizador de gaveta dobrável", "baixo"),
        ("Procura um presente? Capinha linda", "baixo"),
    ],
)
def test_risco_regulatorio(texto, nivel):
    assert opp.reg_risk(texto)[0] == nivel


def test_risco_motivos_e_categoria():
    nivel, motivos = opp.reg_risk(["Sildenafil + suplemento", None])
    assert nivel == "alto" and motivos == ["sildenafil"]
    assert opp.reg_risk("Kit para barba", "calvicie") == ("medio", ["categoria:calvicie"])
    assert opp.reg_risk("Kit para barba", "casa_utilidades") == ("baixo", [])
    assert opp.reg_risk(None) == ("baixo", [])


def test_risco_ate():
    assert opp.risk_at_most("baixo", "medio")
    assert opp.risk_at_most("medio", "medio")
    assert not opp.risk_at_most("alto", "medio")
    assert opp.risk_at_most(None, "baixo")


# ------------------------------------------------------------------ veredito


def _pricing(preco):
    return calc.compute(preco, {}, None)


def test_veredito_modelar():
    pr = _pricing(199.9)
    assert pr["viable"]
    v = rule_verdict(78, 0.8, pr)
    assert v["verdict"] == "modelar"
    assert v["label"] == VERDICT_LABELS["modelar"]
    assert any("CPA máximo" in r for r in v["reasons"])


def test_veredito_preco_inviavel_descarta():
    pr = _pricing(19.9)
    assert pr["sale_price"] is not None and not pr["viable"]
    v = rule_verdict(80, 0.9, pr)
    assert v["verdict"] == "descartar"
    assert v["reasons"][0].startswith("Preço não sustenta o anúncio")


def test_veredito_nota_baixa_descarta():
    v = rule_verdict(40, 0.9, _pricing(199.9))
    assert v["verdict"] == "descartar"


def test_veredito_sem_preco_valida():
    v = rule_verdict(85, 0.9, _pricing(None))
    assert v["verdict"] == "validar"
    assert "Sem preço: falta fazer a conta de margem" in v["reasons"]


def test_veredito_confianca_baixa_valida():
    v = rule_verdict(85, 0.3, _pricing(199.9))
    assert v["verdict"] == "validar"
    assert any("Confiança baixa" in r for r in v["reasons"])


def test_veredito_limites_configurados():
    pr = _pricing(199.9)
    assert rule_verdict(65, 0.8, pr, {"model_min": 60})["verdict"] == "modelar"
    assert rule_verdict(65, 0.8, pr, {"model_min": "x"})["verdict"] == "validar"
    assert rule_verdict(45, 0.8, pr, {"validate_min": 40})["verdict"] == "validar"


def test_resumo_de_regra():
    sinais = {"longevity_days": 90, "advertisers": 5, "cpa_max": 40, "growth_pct": -40}
    res = opp.compute(sinais, None)
    pr = _pricing(199.9)
    v = rule_verdict(res["score"], res["confidence"], pr)
    s = rule_summary({"title": "Escova secadora"}, res, pr, v)
    assert set(s) == {
        "potencial", "por_que_funciona", "riscos", "preco_recomendado_brl", "cpa_maximo_brl",
        "veredito", "texto", "fonte",
    }
    assert s["fonte"] == "regra"
    assert s["veredito"] == v["verdict"]
    assert s["por_que_funciona"][0] == "No ar há 90 dias"
    assert s["cpa_maximo_brl"] == pr["cpa_max"]
    assert s["texto"].startswith("Escova secadora: nota")
    assert "R$" in s["texto"]


def test_resumo_potencial():
    pr = _pricing(None)
    for nota, pot in ((75, "alto"), (60, "medio"), (30, "baixo")):
        s = rule_summary({}, {"score": nota}, pr, {"verdict": "validar"})
        assert s["potencial"] == pot
        assert s["preco_recomendado_brl"] is None


# ------------------------------------------------------------------ barreiras (plano v6, E4)


def test_br_barriers_nos_titulos():
    bs = opp.br_barriers(["Fone Bluetooth 5.3", None, "Air Fryer 4L"], "casa")
    assert [b["key"] for b in bs] == ["anatel", "inmetro_eletro"]
    assert bs[0]["body"] == "Anatel" and bs[0]["terms"] == ["bluetooth"]
    assert "715/2019" in bs[0]["reason"]
    assert bs[1]["body"] == "Inmetro" and bs[1]["terms"] == ["air fryer"]
    assert [b["key"] for b in opp.br_barriers("Squishy de unicórnio")] == ["inmetro_brinquedo"]


def test_br_barriers_sem_falso_alarme():
    assert opp.br_barriers(None) == [] and opp.br_barriers([]) == []
    assert opp.br_barriers("Chá secativo natural") == []
    assert opp.br_barriers("Brinquedo para cachorro mordedor") == []
    assert opp.br_barriers("Sex toy discreto") == []
    assert opp.br_barriers("Bola toy resistente", "pet") == []
    assert opp.br_barriers("Curso de drone para iniciantes", "infoproduto") == []
