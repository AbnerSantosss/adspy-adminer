"""Conceitos Lá fora × Brasil (plano v5, N4): `cross_market` puro e `load_gaps` no banco."""

from __future__ import annotations

from datetime import UTC, date, datetime
from types import SimpleNamespace

from adspy.lexicon.concepts import (
    CHEGANDO,
    PRESENTE,
    SATURADO_BR,
    SO_FORA,
    concept_family,
    cross_market,
    load_gaps,
)
from adspy.models import ConceptMarket, Creative, CreativeSensitive, Page

HOJE = date(2026, 10, 23)


def linha(concept, country, ads, *, creatives=None, pages=1, first=None, last=None,
          niche="emagrecimento"):
    return {
        "concept": concept,
        "niche": niche,
        "country": country,
        "ads_active": ads,
        "creatives": ads if creatives is None else creatives,
        "pages": pages,
        "first_seen": first or date(2026, 6, 1),
        "last_seen": last or date(2026, 10, 20),
    }


def por_conceito(gaps):
    return {g.concept: g for g in gaps}


# --------------------------------------------------------------------------- cross_market


def test_so_fora_com_dois_paises_e_dez_anuncios():
    gaps = por_conceito(cross_market(
        [linha("sal_azul", "US", 8), linha("sal_azul", "MX", 5, first=date(2026, 7, 1))], HOJE
    ))
    g = gaps["sal_azul"]
    assert g.status == SO_FORA
    assert g.abroad_countries == ["US", "MX"]
    assert (g.abroad_ads_active, g.home_ads_active) == (13, 0)
    assert g.abroad_first_seen == date(2026, 6, 1)
    assert g.gap_days == 144  # de 1/6 até hoje
    assert g.niche == "emagrecimento"
    assert g.opportunity > 0


def test_fraco_la_fora_ou_so_no_brasil_fica_de_fora():
    rows = [
        linha("um_pais", "US", 30),  # um país só
        linha("poucos", "US", 5), linha("poucos", "MX", 4),  # 9 anúncios
        linha("so_br", "BR", 20, pages=5),  # só no Brasil e não saturado
    ]
    assert cross_market(rows, HOJE) == []


def test_chegando_quando_o_brasil_comecou_ha_pouco_e_fora_bem_antes():
    rows = [
        linha("gelatina", "BR", 3, first=date(2026, 10, 10)),
        linha("gelatina", "US", 20, first=date(2026, 7, 12)),
    ]
    g = por_conceito(cross_market(rows, HOJE))["gelatina"]
    assert g.status == CHEGANDO
    assert g.gap_days == 90
    assert g.home_first_seen == date(2026, 10, 10)


def test_saturado_no_brasil_vale_mais_que_o_resto():
    rows = [
        linha("sal_rosa", "BR", 60, pages=20, first=date(2026, 10, 10)),
        linha("sal_rosa", "US", 50, first=date(2026, 1, 1)),
    ]
    g = por_conceito(cross_market(rows, HOJE))["sal_rosa"]
    assert g.status == SATURADO_BR


def test_presente_quando_esta_nos_dois_lados():
    rows = [
        linha("cha_x", "BR", 5, first=date(2026, 1, 1)),
        linha("cha_x", "US", 5, first=date(2025, 12, 1)),
    ]
    g = por_conceito(cross_market(rows, HOJE))["cha_x"]
    assert g.status == PRESENTE
    assert g.gap_days == 31
    assert g.abroad_countries == ["US"]


def test_brasil_sem_anuncio_ativo_e_forte_fora_conta_como_so_fora():
    rows = [
        linha("pinkbelly", "BR", 0, creatives=2, first=date(2026, 1, 1)),
        linha("pinkbelly", "US", 10, first=date(2025, 11, 1)),
        linha("pinkbelly", "CO", 4),
    ]
    g = por_conceito(cross_market(rows, HOJE))["pinkbelly"]
    assert g.status == SO_FORA
    assert g.home_creatives == 2
    assert g.gap_days == 61  # de 1/11/2025 até a 1ª vez no Brasil


def test_global_nao_entra():
    rows = [
        linha("x", "GLOBAL", 100), linha("x", "US", 3),
        linha("y", "GLOBAL", 100), linha("y", "US", 6), linha("y", "MX", 6),
    ]
    gaps = por_conceito(cross_market(rows, HOJE))
    assert "x" not in gaps
    assert [c["country"] for c in gaps["y"].countries] == ["MX", "US"]
    assert gaps["y"].abroad_ads_active == 12


def test_ordem_pela_oportunidade_e_objetos_valem():
    rows = [
        SimpleNamespace(**linha("grande", "US", 80)),
        SimpleNamespace(**linha("grande", "MX", 40)),
        SimpleNamespace(**linha("grande", "CO", 20)),
        SimpleNamespace(**linha("pequeno", "US", 6)),
        SimpleNamespace(**linha("pequeno", "MX", 6)),
        SimpleNamespace(**linha("dividido", "US", 40, first=date(2026, 1, 1))),
        SimpleNamespace(**linha("dividido", "BR", 30, pages=4, first=date(2026, 2, 1))),
    ]
    gaps = cross_market(rows, datetime(2026, 10, 23, 15, 0, tzinfo=UTC))
    assert [g.concept for g in gaps] == ["grande", "pequeno", "dividido"]
    assert gaps[-1].status == PRESENTE


def test_as_dict_com_datas_iso():
    g = cross_market([linha("sal_azul", "US", 8), linha("sal_azul", "MX", 5)], HOJE)[0]
    d = g.as_dict()
    assert d["status"] == SO_FORA
    assert d["abroad_first_seen"] == "2026-06-01"
    assert d["home_first_seen"] is None
    assert d["countries"][0]["first_seen"] == "2026-06-01"
    assert isinstance(d["opportunity"], float)
    assert d["members"] == ["sal_azul"]


FIN_EN = "calvicie:calvicie_masculina:finasteride"
FIN_PT = "calvicie:calvicie_masculina:finasterida"


def test_concept_family_junta_traducoes():
    f = concept_family
    assert f(FIN_EN) == f(FIN_PT)
    assert f("emagrecimento:canetas:glp_1") == f("emagrecimento:canetas:glp1")
    assert f("emagrecimento:remedios:phentermine") == f("emagrecimento:remedios:fentermina")
    assert f("diabetes:remedios:metformin") == f("diabetes:remedios:metformina")
    # outro subnicho, termo curto e conceito nomeado à mão ficam como estão
    assert f("calvicie:outro:finasteride") != f(FIN_EN)
    assert f("emagrecimento:chas:mate") == "emagrecimento:chas:mate"
    assert f("sal_azul") == "sal_azul"


def test_traducoes_viram_uma_familia_na_comparacao():
    rows = [
        linha(FIN_EN, "US", 20, first=date(2026, 3, 1), niche="calvicie"),
        linha(FIN_PT, "MX", 8, niche="calvicie"),
        linha(FIN_PT, "BR", 4, first=date(2026, 9, 1), niche="calvicie"),
    ]
    gaps = cross_market(rows, HOJE)
    assert len(gaps) == 1
    g = gaps[0]
    assert g.concept == FIN_EN  # o membro com mais criativos dá o nome
    assert g.members == [FIN_EN, FIN_PT]
    assert g.status == PRESENTE
    assert (g.abroad_ads_active, g.home_ads_active) == (28, 4)
    assert g.abroad_countries == ["US", "MX"]
    assert g.gap_days == 184  # 1/3 lá fora (inglês) até 1/9 no Brasil (português)

    # sem juntar, o inglês só está nos EUA e cai; o português sobra com o México
    separados = por_conceito(cross_market(rows, HOJE, merge_translations=False))
    assert set(separados) == {FIN_PT}
    assert separados[FIN_PT].abroad_ads_active == 8


def test_mesmo_pais_nas_duas_grafias_soma():
    rows = [
        linha(FIN_EN, "US", 6, first=date(2026, 5, 1), niche="calvicie"),
        linha(FIN_PT, "US", 3, first=date(2026, 4, 1), niche="calvicie"),
        linha(FIN_PT, "MX", 4, niche="calvicie"),
    ]
    g = cross_market(rows, HOJE)[0]
    assert g.status == SO_FORA
    us = next(c for c in g.countries if c["country"] == "US")
    assert (us["ads_active"], us["first_seen"]) == (9, date(2026, 4, 1))
    assert g.abroad_ads_active == 13


# --------------------------------------------------------------------------- load_gaps


def mk_page(s, n):
    p = Page(page_id=f"pg{n}", name=f"Página {n}")
    s.add(p)
    s.flush()
    return p


def mk_creative(s, page, n, countries, concepts, *, status="sensivel", verdict=None,
                active_ads=1):
    c = Creative(
        creative_key=f"c{page.id}-{n}", page_id=page.id, display_format="IMAGE",
        destination="landing", language="pt", is_active=True, qualified=True,
        countries=countries, active_ads=active_ads, body_text=f"anúncio {n}",
    )
    s.add(c)
    s.flush()
    s.add(CreativeSensitive(creative_id=c.id, status=status, concepts=concepts,
                            niches=["emagrecimento"], primary_niche="emagrecimento",
                            user_verdict=verdict))
    s.flush()
    return c


def mk_market(s, concept, country, ads, *, niche="emagrecimento", creatives=None,
              first=date(2026, 6, 1)):
    s.add(ConceptMarket(concept=concept, niche=niche, country=country, ads_active=ads,
                        creatives=ads if creatives is None else creatives, pages=2,
                        first_seen=first, last_seen=date(2026, 10, 20)))
    s.flush()


def test_load_gaps_com_exemplos_filtros_e_limite(db_session):
    s = db_session
    p1, p2 = mk_page(s, 1), mk_page(s, 2)
    mk_market(s, "sal_azul", "US", 8)
    mk_market(s, "sal_azul", "MX", 5)
    mk_market(s, "cha_x", "BR", 5, niche="diabetes", first=date(2026, 1, 1))
    mk_market(s, "cha_x", "US", 5, niche="diabetes", first=date(2025, 12, 1))
    fora1 = mk_creative(s, p1, 1, ["US"], ["sal_azul"], active_ads=5)
    fora2 = mk_creative(s, p2, 2, ["MX"], ["sal_azul"])
    mk_creative(s, p1, 3, ["BR", "US"], ["sal_azul"])  # tem Brasil: não é exemplo de so_fora
    mk_creative(s, p1, 4, ["US"], ["sal_azul"], status="duvidoso")
    mk_creative(s, p1, 5, ["US"], ["sal_azul"], verdict="nao_sensivel")
    casa = mk_creative(s, p2, 6, ["BR"], ["cha_x"])
    mk_creative(s, p2, 7, ["US"], ["cha_x"])  # presente: exemplo vem do Brasil

    gaps = {g.concept: g for g in load_gaps(s, HOJE)}
    assert gaps["sal_azul"].status == SO_FORA
    assert gaps["sal_azul"].examples == [fora1.id, fora2.id]
    assert gaps["cha_x"].status == PRESENTE
    assert gaps["cha_x"].examples == [casa.id]

    assert [g.concept for g in load_gaps(s, HOJE, statuses=[PRESENTE])] == ["cha_x"]
    assert [g.concept for g in load_gaps(s, HOJE, niche="diabetes")] == ["cha_x"]
    um = load_gaps(s, HOJE, limit=1, examples=1)
    assert len(um) == 1 and um[0].concept == "sal_azul" and um[0].examples == [fora1.id]
    assert all(g.examples == [] for g in load_gaps(s, HOJE, examples=0))


def test_load_gaps_junta_traducoes_e_alterna_exemplos(db_session):
    s = db_session
    p1, p2 = mk_page(s, 1), mk_page(s, 2)
    mk_market(s, FIN_EN, "US", 8, niche="calvicie")
    mk_market(s, FIN_PT, "MX", 5, niche="calvicie")
    en1 = mk_creative(s, p1, 1, ["US"], [FIN_EN], active_ads=5)
    en2 = mk_creative(s, p1, 2, ["US"], [FIN_EN], active_ads=4)
    pt1 = mk_creative(s, p2, 3, ["MX"], [FIN_PT], active_ads=3)

    gaps = load_gaps(s, HOJE)
    assert len(gaps) == 1
    g = gaps[0]
    assert (g.concept, g.status) == (FIN_EN, SO_FORA)
    assert g.members == [FIN_EN, FIN_PT]
    # um de cada membro antes de repetir o mesmo membro
    assert g.examples == [en1.id, pt1.id, en2.id]
    assert load_gaps(s, HOJE, examples=2)[0].examples == [en1.id, pt1.id]
