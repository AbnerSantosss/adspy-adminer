"""Nota "modelar e vender rápido" (`adspy.scoring.hot`, plano v7): função pura, sem banco."""

from __future__ import annotations

from adspy.scoring.hot import DNM_CAP, funnel_ease, hot_score, speed_of

QUENTE = {
    "active_ads": 120,
    "new_creatives_7d": 15,
    "growth_7d_pct": 80.0,
    "growth_72h_delta": 20,
    "days_active": 21,
    "advertisers": 2,
    "funnel_types": ["advertorial"],
    "has_price": True,
    "has_checkout": True,
    "concepts": 2,
    "hooks": 1,
}


def test_oferta_quente_e_facil_e_rapida():
    nota = hot_score(**QUENTE)
    assert nota.score >= 90
    assert nota.speed == "rapido"
    assert "120 anúncios ativos" in nota.reasons
    assert "15 criativos novos em 7 dias" in nota.reasons
    assert "Cresceu 80% em 7 dias" in nota.reasons
    assert "+20 anúncios em 72 h" in nota.reasons
    assert "No ar há 21 dias" in nota.reasons
    assert "Só 2 anunciantes" in nota.reasons
    assert "Funil simples: advertorial" in nota.reasons
    assert nota.warnings == []


def test_nota_fica_entre_0_e_100():
    assert 0 <= hot_score(active_ads=0, advertisers=0).score <= 100
    exagero = {**QUENTE, "active_ads": 10**6, "growth_7d_pct": 10**5, "growth_72h_delta": 10**4}
    assert hot_score(**exagero).score <= 100


def test_tracao_pesa_mais():
    parada = hot_score(**{**QUENTE, "active_ads": 2, "new_creatives_7d": 0,
                          "growth_7d_pct": None, "growth_72h_delta": 0})
    assert parada.score < hot_score(**QUENTE).score - 40
    assert "Só 2 anúncios ativos" in parada.warnings


def test_mais_anuncios_ativos_sobe_a_nota():
    notas = [hot_score(**{**QUENTE, "active_ads": n}).score for n in (1, 5, 20, 60)]
    assert notas == sorted(notas)
    assert len(set(notas)) == 4


def test_dias_no_ar_ideal_entre_7_e_60():
    def nota(dias):
        return hot_score(**{**QUENTE, "days_active": dias})

    assert nota(2).score < nota(30).score
    assert nota(200).score < nota(30).score
    assert "No ar há só 2 dias: ainda sem prova" in nota(2).warnings
    assert "No ar há 1 dia" not in " ".join(nota(1).reasons)
    assert "No ar há 200 dias: pode estar saturado" in nota(200).warnings


def test_muitos_anunciantes_e_disputado():
    poucos = hot_score(**QUENTE)
    muitos = hot_score(**{**QUENTE, "advertisers": 30})
    assert muitos.score < poucos.score
    assert "30 anunciantes: disputado" in muitos.warnings
    assert "Só 1 anunciante" in hot_score(**{**QUENTE, "advertisers": 1}).reasons


def test_funil_simples_vale_mais_que_consulta_e_vsl():
    def nota(funil, **kw):
        return hot_score(**{**QUENTE, "funnel_types": [funil], **kw})

    assert nota("quiz").score > nota("vsl").score > nota("telemedicina").score
    assert "Funil com consulta: mais difícil de copiar" in nota("telemedicina").warnings
    assert any("VSL" in w for w in nota("vsl").warnings)
    com_player = nota("advertorial", has_vsl=True)
    assert com_player.score < nota("advertorial").score
    assert "Tem VSL: dá para modelar, mas dá mais trabalho" in com_player.warnings


def test_funil_desconhecido_fica_no_meio():
    assert funnel_ease(["desconhecido", "quiz"]) == (1.0, "quiz")
    assert funnel_ease([])[1] is None
    assert funnel_ease(["telemedicina"])[0] < funnel_ease([])[0] < funnel_ease(["loja"])[0]


def test_preco_checkout_e_angulo_ajudam():
    sem = hot_score(**{**QUENTE, "has_price": False, "has_checkout": False,
                       "concepts": 0, "hooks": 0})
    assert sem.score < hot_score(**QUENTE).score
    assert "Preço conhecido" not in sem.reasons
    assert "Ângulo identificado: dá para modelar" in hot_score(**QUENTE).reasons


def test_nao_modelar_derruba_a_nota():
    nota = hot_score(**QUENTE, do_not_model=True)
    assert nota.score <= DNM_CAP
    assert nota.speed == "dificil"
    assert nota.warnings[0] == "Marcado como não modelar"


def test_queda_vira_aviso():
    nota = hot_score(**{**QUENTE, "growth_7d_pct": -30.0, "growth_72h_delta": -4})
    assert "Caiu 30% em 7 dias" in nota.warnings
    assert "4 anúncios a menos em 72 h" in nota.warnings


def test_velocidade_pelos_cortes():
    assert speed_of(70) == "rapido"
    assert speed_of(69.9) == "medio"
    assert speed_of(45) == "medio"
    assert speed_of(44.9) == "dificil"
