"""Nota 0-100, decomposição, confiança e selo (funções puras) e a tarefa `score_creatives`."""

import math
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from adspy.jobs.scheduler import local_day, set_setting
from adspy.models import Creative, CreativeSnapshot, Page
from adspy.scoring import tasks as score_tasks
from adspy.scoring.creative import (
    ScoreInput,
    growth_baseline,
    longevity_points,
    merge_config,
    normalize_weights,
    replication_points,
    score_creative,
    variations_points,
)

HOJE = date(2026, 10, 5)
AGORA = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)
PESOS = {"longevity": 30, "variations": 35, "growth": 20, "replication": 15}


def entrada(**kw) -> ScoreInput:
    base = {"today": HOJE, "is_active": True, "days_active": 1, "active_ads": 1}
    base.update(kw)
    return ScoreInput(**base)


def selo(**kw) -> str:
    return score_creative(entrada(**kw), now=AGORA).badge


def sinal(res, chave: str) -> dict:
    return next(s for s in res.breakdown["signals"] if s["key"] == chave)


# --------------------------------------------------------------------------- sinais


@pytest.mark.parametrize(
    "dias,pontos",
    [(0, 5), (2, 5), (3, 20), (6, 20), (7, 45), (13, 45), (14, 70), (29, 70), (30, 90),
     (59, 90), (60, 100), (400, 100)],
)
def test_pontos_de_tempo_no_ar(dias, pontos):
    assert longevity_points(dias) == pontos


def test_pontos_de_variacoes_e_replicacao():
    assert variations_points(0) == 0
    assert variations_points(1) == pytest.approx(100 * math.log(2) / math.log(31))
    assert variations_points(30) == pytest.approx(100.0)
    assert variations_points(500) == 100.0
    assert [replication_points(n) for n in (1, 2, 3, 4, 9)] == [0, 50, 75, 100, 100]


def test_base_do_crescimento_usa_o_snapshot_mais_proximo_de_7_dias():
    fotos = [(HOJE - timedelta(days=d), n) for d, n in ((10, 1), (9, 2), (8, 3), (5, 4), (4, 5))]
    assert growth_baseline(fotos, HOJE) == (HOJE - timedelta(days=8), 3)  # empate: o mais antigo
    assert growth_baseline([(HOJE - timedelta(days=4), 1)], HOJE) is None
    assert growth_baseline([], HOJE) is None


# --------------------------------------------------------------------------- selo (tabela)

# (dias, variações, réplicas, variações há 7 dias (None = sem foto), selo esperado)
CASOS_SELO = [
    # campeão, regra 1: 14 dias e 5 variações
    (14, 5, 1, None, "campeao"),
    (13, 5, 1, None, "validado"),
    (14, 4, 1, None, "validado"),
    # campeão, regra 2: 30 dias e 3 variações
    (30, 3, 1, None, "campeao"),
    (29, 3, 1, None, "validado"),
    (30, 2, 1, None, "validado"),
    # campeão, regra 3: 3 réplicas e 7 dias
    (7, 1, 3, None, "campeao"),
    (6, 1, 3, None, "teste"),
    (7, 1, 2, None, "teste"),
    # em ascensão: até 10 dias e (4 variações ou +50% em 7 dias)
    (5, 4, 1, None, "ascensao"),
    (10, 4, 1, None, "ascensao"),
    (11, 4, 1, None, "validado"),
    (5, 3, 1, None, "teste"),
    (5, 3, 1, 2, "ascensao"),  # 2 -> 3 = +50%
    (5, 3, 1, 3, "teste"),  # sem crescimento
    (5, 2, 1, 1, "ascensao"),  # 1 -> 2 = +100%
    # campeão ganha de ascensão
    (14, 6, 1, 2, "campeao"),
    # validado: 7 dias e 2 variações
    (7, 2, 1, None, "validado"),
    (6, 2, 1, None, "teste"),
    (7, 1, 1, None, "teste"),
    (0, 1, 1, None, "teste"),
]


@pytest.mark.parametrize("dias,variacoes,replicas,antes,esperado", CASOS_SELO)
def test_regras_de_selo(dias, variacoes, replicas, antes, esperado):
    fotos = () if antes is None else [(HOJE - timedelta(days=7), antes)]
    assert selo(
        days_active=dias, active_ads=variacoes, replicas=replicas, snapshots=fotos,
        replication_available=True,
    ) == esperado


def test_dado_ausente_nunca_satisfaz_regra():
    # sem data de início não vira campeão nem validado, mesmo com muitas variações
    assert selo(days_active=None, active_ads=50) == "teste"
    # sem snapshot de 7 dias o crescimento não conta para ascensão
    assert selo(days_active=3, active_ads=2) == "teste"


def test_frase_do_selo_explica_o_motivo():
    res = score_creative(entrada(days_active=77, active_ads=12), now=AGORA)
    assert res.badge == "campeao"
    assert res.breakdown["badge_rule"] == "Campeão: 12 variações ativas há 77 dias"
    teste = score_creative(entrada(days_active=3, active_ads=1), now=AGORA)
    assert teste.breakdown["badge_rule"].startswith("Em teste:")
    assert "Validado" in teste.breakdown["badge_rule"]


def test_limites_vem_das_settings_e_mudar_limite_muda_o_selo():
    inp = entrada(days_active=4, active_ads=2)
    assert score_creative(inp, rules=None, now=AGORA).badge == "teste"
    regras = {"validado": {"min_days": 3, "min_variations": 2}}
    assert score_creative(inp, rules=regras, now=AGORA).badge == "validado"
    campeao = {"campeao": {"any": [{"min_days": 3, "min_variations": 2}]}}
    assert score_creative(inp, rules=campeao, now=AGORA).badge == "campeao"
    # as regras que faltam continuam com o padrão
    _, completas = merge_config(None, regras)
    assert completas["campeao"]["any"][0] == {"min_days": 14, "min_variations": 5}


# --------------------------------------------------------------------------- nota e pesos


def test_pesos_efetivos_sempre_somam_100():
    todos = {k: True for k in PESOS}
    assert sum(normalize_weights(PESOS, todos).values()) == Decimal(100)
    sem_crescimento = {**todos, "growth": False}
    pesos = normalize_weights(PESOS, sem_crescimento)
    assert pesos["growth"] == 0 and sum(pesos.values()) == Decimal(100)
    iguais = normalize_weights({k: 1 for k in PESOS}, todos)  # 33,33 x 3 sobra 0,01
    assert sum(iguais.values()) == Decimal(100)
    so_variacoes = normalize_weights(PESOS, {"variations": True})
    assert so_variacoes["variations"] == Decimal(100)
    assert sum(normalize_weights(PESOS, {}).values()) == 0


def test_sinal_ausente_redistribui_o_peso_proporcionalmente():
    res = score_creative(entrada(days_active=77, active_ads=12), PESOS, now=AGORA)
    pesos = {s["key"]: s["weight"] for s in res.breakdown["signals"]}
    assert pesos["growth"] == 0 and pesos["replication"] == 0
    assert sum(pesos.values()) == pytest.approx(100)
    assert pesos["longevity"] == pytest.approx(30 / 65 * 100, abs=0.01)
    assert pesos["variations"] == pytest.approx(35 / 65 * 100, abs=0.01)
    disponiveis = {s["key"]: s["available"] for s in res.breakdown["signals"]}
    assert disponiveis == {
        "longevity": True, "variations": True, "growth": False, "replication": False
    }
    esperado = 100 * 30 / 65 + variations_points(12) * 35 / 65
    assert float(res.score) == pytest.approx(esperado, abs=0.02)


def test_nota_com_os_quatro_sinais():
    fotos = [(HOJE - timedelta(days=7), 8)]
    inp = entrada(
        days_active=77, active_ads=12, replicas=3, replication_available=True, snapshots=fotos
    )
    res = score_creative(inp, PESOS, now=AGORA)
    assert res.confidence == "alta"
    assert sum(s["weight"] for s in res.breakdown["signals"]) == pytest.approx(100)
    esperado = 0.30 * 100 + 0.35 * variations_points(12) + 0.20 * 50 + 0.15 * 75
    assert float(res.score) == pytest.approx(esperado, abs=0.02)
    assert isinstance(res.score, Decimal) and res.score == res.score.quantize(Decimal("0.01"))
    for s in res.breakdown["signals"]:
        assert 0 <= s["points"] <= s["weight"] + 0.001


def test_peso_vindo_das_settings_muda_a_nota():
    inp = entrada(days_active=77, active_ads=2)
    padrao = score_creative(inp, PESOS, now=AGORA).score
    so_tempo = score_creative(inp, {"longevity": 100, "variations": 0}, now=AGORA).score
    assert so_tempo == Decimal("100.00") and padrao < so_tempo


def test_formato_obrigatorio_do_breakdown():
    res = score_creative(
        entrada(days_active=10, active_ads=3, replication_available=True, replicas=2),
        now=AGORA,
    )
    bd = res.breakdown
    assert {"signals", "badge_rule", "confidence_reason", "computed_at"} <= set(bd)
    assert bd["computed_at"].startswith("2026-10-05T15:00:00")
    assert [s["key"] for s in bd["signals"]] == ["longevity", "variations", "growth", "replication"]
    assert [s["label"] for s in bd["signals"]] == [
        "Tempo no ar", "Variações", "Crescimento", "Replicação"
    ]
    for s in bd["signals"]:
        assert {"key", "label", "raw", "raw_label", "weight", "points", "available"} <= set(s)
        assert isinstance(s["raw_label"], str) and isinstance(s["available"], bool)
    assert sinal(res, "longevity")["raw_label"] == "10 dias"
    assert sinal(res, "variations")["raw_label"] == "3 variações"
    assert sinal(res, "growth")["raw"] is None and sinal(res, "growth")["available"] is False
    assert sinal(res, "replication")["raw_label"] == "2 réplicas"


def test_confianca_pelo_numero_de_sinais_disponiveis():
    fotos = [(HOJE - timedelta(days=7), 1)]
    alta = score_creative(
        entrada(days_active=5, replication_available=True, snapshots=fotos), now=AGORA
    )
    media = score_creative(entrada(days_active=5, replication_available=True), now=AGORA)
    baixa = score_creative(entrada(days_active=5), now=AGORA)
    sem_data = score_creative(entrada(days_active=None), now=AGORA)
    assert (alta.confidence, media.confidence, baixa.confidence) == ("alta", "media", "baixa")
    assert sem_data.confidence == "baixa"
    assert alta.breakdown["confidence_reason"].startswith("Alta")
    assert "Falta:" in baixa.breakdown["confidence_reason"]
    assert "replicação" in baixa.breakdown["confidence_reason"]


# --------------------------------------------------------------------------- pausa e pico


def test_pausado_congela_a_nota():
    ativo = score_creative(entrada(days_active=20, active_ads=6), now=AGORA)
    pausado = score_creative(
        entrada(
            is_active=False, days_active=200, active_ads=0, badge=ativo.badge,
            inactive_since=HOJE, prev_score=ativo.score, prev_confidence=ativo.confidence,
            prev_breakdown=ativo.breakdown,
        ),
        now=AGORA + timedelta(days=30),
    )
    assert pausado.frozen is True
    assert pausado.score == ativo.score and pausado.confidence == ativo.confidence
    assert pausado.breakdown["signals"] == ativo.breakdown["signals"]
    assert pausado.breakdown["computed_at"] == ativo.breakdown["computed_at"]


def test_campeao_pausado_vira_ex_campeao_e_mantem_o_pico():
    ativo = score_creative(entrada(days_active=40, active_ads=8), now=AGORA)
    assert ativo.badge == "campeao" and ativo.peak_badge == "campeao"
    pausado = score_creative(
        entrada(
            is_active=False, badge="campeao", peak_badge="campeao", inactive_since=HOJE,
            prev_score=ativo.score, prev_breakdown=ativo.breakdown,
        ),
        now=AGORA,
    )
    assert (pausado.badge, pausado.peak_badge) == ("ex_campeao", "campeao")
    assert pausado.breakdown["badge_rule"] == "Ex-campeão: pausado em 05/10; já foi Campeão."
    # recalcular de novo não muda nada
    de_novo = score_creative(
        entrada(
            is_active=False, badge="ex_campeao", peak_badge="campeao", inactive_since=HOJE,
            prev_score=pausado.score, prev_breakdown=pausado.breakdown,
        ),
        now=AGORA,
    )
    assert (de_novo.badge, de_novo.peak_badge, de_novo.score) == (
        "ex_campeao", "campeao", pausado.score
    )


def test_pausado_nao_campeao_mantem_o_selo():
    ativo = score_creative(entrada(days_active=8, active_ads=2), now=AGORA)
    assert ativo.badge == "validado"
    pausado = score_creative(
        entrada(
            is_active=False, badge="validado", peak_badge="validado", prev_score=ativo.score,
            prev_breakdown=ativo.breakdown,
        ),
        now=AGORA,
    )
    assert (pausado.badge, pausado.peak_badge) == ("validado", "validado")


def test_peak_badge_nunca_rebaixa():
    sobe = score_creative(entrada(days_active=8, active_ads=2, peak_badge="teste"), now=AGORA)
    assert (sobe.badge, sobe.peak_badge) == ("validado", "validado")
    # as contagens caíram: o selo cai, o pico fica
    caiu = score_creative(
        entrada(days_active=8, active_ads=1, badge="campeao", peak_badge="campeao"), now=AGORA
    )
    assert (caiu.badge, caiu.peak_badge) == ("teste", "campeao")
    # ex_campeao gravado como pico volta a ser lido como campeão
    legado = score_creative(entrada(days_active=1, peak_badge="ex_campeao"), now=AGORA)
    assert legado.peak_badge == "campeao"


# --------------------------------------------------------------------------- tarefa (banco)


def _pagina(s, nome="Página", tracking="auto") -> Page:
    p = Page(page_id=f"p-{nome}", name=nome, tracking=tracking)
    s.add(p)
    s.flush()
    return p


def _criativo(s, pagina, chave, *, dias=10, ativos=3, **kw) -> Creative:
    c = Creative(
        creative_key=chave, page_id=pagina.id, display_format="IMAGE", destination="site",
        qualified=kw.pop("qualified", True), start_date=local_day(AGORA) - timedelta(days=dias),
        active_ads=ativos, peak_active_ads=max(ativos, kw.pop("pico", ativos)), **kw,
    )
    s.add(c)
    s.flush()
    return c


def test_score_all_grava_nota_selo_e_decomposicao(db_session):
    pg = _pagina(db_session)
    forte = _criativo(db_session, pg, "k1", dias=40, ativos=8)
    fraco = _criativo(db_session, pg, "k2", dias=2, ativos=1)
    db_session.commit()

    n = score_tasks.score_all(db_session, now=AGORA)
    assert n == 2
    db_session.expire_all()
    assert (forte.badge, forte.peak_badge, forte.confidence) == ("campeao", "campeao", "baixa")
    assert forte.score > fraco.score > 0
    assert fraco.badge == "teste"
    assert forte.score_breakdown["signals"][0]["key"] == "longevity"
    assert forte.score_breakdown["badge_rule"].startswith("Campeão:")


def test_crescimento_entra_quando_ha_snapshot_de_7_dias(db_session):
    pg = _pagina(db_session)
    c = _criativo(db_session, pg, "k1", dias=5, ativos=6)
    db_session.add(CreativeSnapshot(
        creative_id=c.id, day=local_day(AGORA) - timedelta(days=7), is_active=True, active_ads=3,
    ))
    db_session.commit()
    score_tasks.score_all(db_session, now=AGORA)
    db_session.refresh(c)
    cresc = next(s for s in c.score_breakdown["signals"] if s["key"] == "growth")
    assert cresc["available"] is True and cresc["raw"] == 100.0
    assert c.badge == "ascensao"  # 5 dias, 6 variações


def test_replicacao_so_com_phash(db_session):
    pg = _pagina(db_session)
    sem = _criativo(db_session, pg, "k1", replicas=3)
    com = _criativo(db_session, pg, "k2", replicas=3, media_phash="01" * 32)
    # hash zerado (imagem vazia) não serve para comparar: replicação fica indisponível
    vazio = _criativo(db_session, pg, "k3", replicas=3, media_phash="0" * 64)
    db_session.commit()
    score_tasks.score_all(db_session, now=AGORA)
    db_session.expire_all()
    rep = lambda c: next(s for s in c.score_breakdown["signals"] if s["key"] == "replication")  # noqa: E731
    assert rep(sem)["available"] is False and rep(com)["available"] is True
    assert rep(com)["raw"] == 3
    assert rep(vazio)["available"] is False


def test_pausado_nao_e_recalculado_pela_tarefa(db_session):
    pg = _pagina(db_session)
    c = _criativo(db_session, pg, "k1", dias=40, ativos=8)
    db_session.commit()
    score_tasks.score_all(db_session, now=AGORA)
    db_session.refresh(c)
    nota, quando = c.score, c.score_breakdown["computed_at"]
    c.is_active = False
    c.inactive_since = local_day(AGORA)
    c.active_ads = 8
    db_session.commit()

    score_tasks.score_all(db_session, now=AGORA + timedelta(days=20))
    db_session.refresh(c)
    assert c.score == nota and c.score_breakdown["computed_at"] == quando
    assert c.badge == "ex_campeao" and c.peak_badge == "campeao"


def test_mudar_limite_em_settings_muda_o_selo_no_banco(db_session):
    pg = _pagina(db_session)
    c = _criativo(db_session, pg, "k1", dias=4, ativos=2)
    db_session.commit()
    score_tasks.score_all(db_session, now=AGORA)
    db_session.refresh(c)
    assert c.badge == "teste"
    set_setting(db_session, "badge_rules", {"validado": {"min_days": 3, "min_variations": 2}})
    db_session.commit()
    score_tasks.score_all(db_session, now=AGORA)
    db_session.refresh(c)
    assert c.badge == "validado"
    set_setting(db_session, "score_weights", {"longevity": 0, "variations": 1,
                                               "growth": 0, "replication": 0})
    db_session.commit()
    score_tasks.score_all(db_session, now=AGORA)
    db_session.refresh(c)
    assert float(c.score) == pytest.approx(variations_points(2), abs=0.01)


def test_prioridade_da_pagina_e_a_maior_nota_ativa_e_qualificada(db_session):
    auto = _pagina(db_session, "auto", "auto")
    vigiada = _pagina(db_session, "vigiada", "watch")
    vigiada.priority = Decimal("77")
    a = _criativo(db_session, auto, "a1", dias=40, ativos=8)
    _criativo(db_session, auto, "a2", dias=1, ativos=1)
    _criativo(db_session, auto, "a3", dias=90, ativos=30, qualified=False)  # não conta
    _criativo(db_session, vigiada, "v1", dias=40, ativos=8)
    db_session.commit()

    score_tasks.score_all(db_session, now=AGORA)
    db_session.expire_all()
    assert auto.priority == db_session.get(Creative, a.id).score
    assert vigiada.priority == Decimal("77.00")  # `watch` não é tocada


def test_handler_aceita_ids_pagina_e_all(db_session):
    p1, p2 = _pagina(db_session, "p1"), _pagina(db_session, "p2")
    a = _criativo(db_session, p1, "a", dias=40, ativos=8)
    b = _criativo(db_session, p1, "b", dias=40, ativos=8)
    c = _criativo(db_session, p2, "c", dias=40, ativos=8)
    db_session.commit()

    def zerar():
        for x in (a, b, c):
            db_session.get(Creative, x.id).score = Decimal("0")
        db_session.commit()
        db_session.expire_all()

    def notas():
        db_session.expire_all()
        return [db_session.get(Creative, x.id).score > 0 for x in (a, b, c)]

    score_tasks.score_creatives(db_session, {"creative_ids": [a.id]})
    assert notas() == [True, False, False]
    zerar()
    score_tasks.score_creatives(db_session, {"page_id": p1.id})
    assert notas() == [True, True, False]
    zerar()
    score_tasks.score_creatives(db_session, {"all": True})
    assert notas() == [True, True, True]
    zerar()
    score_tasks.score_creatives(db_session, {})  # nada a fazer: não quebra
    assert notas() == [False, False, False]


def test_handler_esta_registrado_na_fila_de_calculo():
    from adspy.jobs import handlers

    handlers.load_all()
    assert "score_creatives" in handlers.HANDLERS
    assert score_tasks.QUEUE_COMPUTE == "compute"


def test_score_all_em_lotes_pequenos(db_session):
    pg = _pagina(db_session)
    for i in range(5):
        _criativo(db_session, pg, f"k{i}", dias=10 + i, ativos=2 + i)
    db_session.commit()
    assert score_tasks.score_all(db_session, now=AGORA, batch_size=2) == 5
    notas = db_session.execute(select(Creative.score)).scalars().all()
    assert len(notas) == 5 and all(n > 0 for n in notas)
