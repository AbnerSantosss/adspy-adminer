"""Plano v3: mercados (país), "em alta", engajamento honesto, lojas e filtros novos.

Tudo sem internet: leitura de anúncio em memória, banco de testes e API pelo TestClient.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from adspy.api.routes.creatives import today
from adspy.collector.parse import iter_fixture, parse_ad
from adspy.config import settings
from adspy.enrich import landing as ld
from adspy.ingest.language import detect_language
from adspy.ingest.upsert import ingest_ads
from adspy.jobs import scheduler
from adspy.jobs.scheduler import set_setting
from adspy.markets import GLOBAL, MARKET_CODES, group_of, normalize_country
from adspy.models import (
    Ad,
    CollectRun,
    Competitor,
    Creative,
    Job,
    Keyword,
    LandingPage,
    Page,
)
from adspy.scoring.creative import ScoreInput, merge_config, score_creative
from adspy.scoring.tasks import real_growth

FIXTURES = Path(__file__).parent / "fixtures"
AGORA = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)  # 09:00 em São Paulo
_seq = {"n": 0}


@pytest.fixture(scope="module")
def raw_base() -> dict:
    return next(iter(iter_fixture(FIXTURES / "ads-br-501.jsonl")))


def make_page(db, name="Loja A", **kw) -> Page:
    _seq["n"] += 1
    p = Page(page_id=kw.pop("page_id", f"p{_seq['n']}"), name=name, **kw)
    db.add(p)
    db.flush()
    return p


def make_creative(db, page=None, **kw) -> Creative:
    _seq["n"] += 1
    page = page or make_page(db)
    dados = {
        "creative_key": f"v3key{_seq['n']}",
        "page_id": page.id,
        "display_format": "video",
        "destination": "site",
        "qualified": True,
        "countries": ["BR"],
        "start_date": today() - timedelta(days=10),
        "body_text": "Texto do anúncio",
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def make_landing(db, **kw) -> LandingPage:
    _seq["n"] += 1
    n = _seq["n"]
    dados = {"url_key": f"loja{n}.com/p", "first_url": f"https://loja{n}.com/p",
             "domain": f"loja{n}.com"}
    dados.update(kw)
    lp = LandingPage(**dados)
    db.add(lp)
    db.flush()
    return lp


def ids(resp) -> list[int]:
    assert resp.status_code == 200, resp.text
    return [i["id"] for i in resp.json()["items"]]


# --------------------------------------------------------------------------- mercados


def test_quinze_mercados_e_grupos():
    assert len(MARKET_CODES) == 15
    assert MARKET_CODES[:7] == ("BR", "US", "MX", "CO", "CL", "PE", "AR") or list(
        MARKET_CODES[:7]
    ) == ["BR", "US", "MX", "CO", "CL", "PE", "AR"]
    assert group_of("US") == "us" and group_of("BR") == "br"
    assert {group_of(c) for c in ("MX", "CO", "CL", "PE", "AR")} == {"latam"}
    assert group_of("DE") == "europe" and group_of("AU") == "others"
    assert normalize_country("uk") == "GB" and normalize_country(" us ") == "US"


# --------------------------------------------------------------------------- leitura do anúncio


def test_parse_le_impressoes_paises_e_alcance_europeu(raw_base):
    raw = dict(raw_base)
    raw["impressions_with_index"] = {"impressions_text": "10 mil a 15 mil", "impressions_index": 7}
    raw["total_active_time"] = 86400
    raw["reach_estimate"] = {"lower_bound": 1000, "upper_bound": 5000}
    raw["targeted_or_reached_countries"] = ["us", "MX", "US", "xx1"]
    raw["eu_total_reach"] = 1500
    raw["age_country_gender_reach_breakdown"] = [
        {"country": "de", "age_gender_breakdowns": [
            {"age_range": "18-24", "male": 300, "female": 200, "unknown": 0},
            {"age_range": "25-34", "male": 400, "female": 100},
        ]},
        {"country": "FR", "age_gender_breakdowns": [
            {"age_range": "18-24", "male": 250, "female": 250},
        ]},
    ]
    r = parse_ad(raw)
    assert (r.impressions_text, r.impressions_index) == ("10 mil a 15 mil", 7)
    assert r.total_active_time_s == 86400
    assert r.reach_estimate_text == "1000 a 5000"
    assert r.target_countries == ["US", "MX"]
    assert r.eu_reach["total"] == 1500
    assert r.eu_reach["by_country"] == {"DE": 1000, "FR": 500}
    assert r.eu_reach["by_age_gender"]["18-24"] == {"male": 550, "female": 450, "unknown": 0}


def test_parse_sem_os_campos_devolve_sem_dado(raw_base):
    raw = dict(raw_base)
    for chave in ("impressions_with_index", "total_active_time", "reach_estimate",
                  "targeted_or_reached_countries", "eu_total_reach",
                  "age_country_gender_reach_breakdown"):
        raw.pop(chave, None)
    r = parse_ad(raw)
    assert r.impressions_text is None and r.impressions_index is None
    assert r.total_active_time_s is None and r.reach_estimate_text is None
    assert r.target_countries is None and r.eu_reach is None
    # índice -1 é a forma de a Meta dizer "não publicado": nunca vira zero
    raw["impressions_with_index"] = {"impressions_text": None, "impressions_index": -1}
    assert parse_ad(raw).impressions_index is None


# --------------------------------------------------------------------------- ingestão


def test_ingest_junta_pais_da_coleta_com_paises_de_entrega(db_session, raw_base):
    raw = dict(raw_base)
    raw["targeted_or_reached_countries"] = ["MX", "CO"]
    raw["impressions_with_index"] = {"impressions_text": "1 mil a 2 mil", "impressions_index": 3}
    ingest_ads(db_session, [raw], country="US", now=AGORA)
    c = db_session.query(Creative).one()
    assert c.countries == ["CO", "MX", "US"]
    assert c.impressions_index == 3 and c.impressions_text == "1 mil a 2 mil"
    ad = db_session.query(Ad).one()
    assert ad.target_countries == ["MX", "CO"] and ad.impressions_index == 3


def test_ingest_sem_pais_usa_pais_da_pagina_ou_global(db_session, raw_base):
    """Coleta de página acompanhada (sem país): o criativo nunca fica com a lista vazia."""
    raw = dict(raw_base)
    raw.pop("targeted_or_reached_countries", None)
    ingest_ads(db_session, [raw], country="", now=AGORA)
    c = db_session.query(Creative).one()
    assert c.countries and c.countries != [""]
    pagina = db_session.get(Page, c.page_id)
    esperado = normalize_country(pagina.home_country) if pagina.home_country else GLOBAL
    assert c.countries == [esperado]


# --------------------------------------------------------------------------- idioma


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Compre agora com frete grátis para todo o Brasil, só hoje você garante", "pt"),
        ("Envío gratis y pago contra entrega, aprovecha la oferta hoy con descuento", "es"),
        ("Free shipping today only, get your order now with money back guarantee", "en"),
        ("Oi", None),  # curto demais
        ("12345 !!! ###", None),  # sem palavra nenhuma
    ],
)
def test_detecta_idioma_ou_devolve_sem_dado(texto, esperado):
    assert detect_language(texto) == esperado


# --------------------------------------------------------------------------- crescimento real


def test_crescimento_real_com_tres_fotos():
    hoje = date(2026, 10, 10)
    fotos = [(hoje - timedelta(days=7), 2), (hoje - timedelta(days=3), 4),
             (hoje - timedelta(days=1), 5)]
    pct, delta = real_growth(6, fotos, hoje)
    assert pct == 200.0  # de 2 para 6 variações em 7 dias
    assert delta == 2  # de 4 para 6 em 72 horas


def test_crescimento_sem_foto_e_sem_dado_nunca_zero():
    hoje = date(2026, 10, 10)
    assert real_growth(6, [], hoje) == (None, None)
    # só a foto de 3 dias atrás: tem 72 h, não tem 7 dias
    pct, delta = real_growth(6, [(hoje - timedelta(days=3), 6)], hoje)
    assert pct is None and delta == 0


# --------------------------------------------------------------------------- nota


def test_impressoes_so_entram_na_nota_com_peso_e_com_dado():
    hoje = date(2026, 10, 10)
    pesos_sem, regras = merge_config(None, None)
    assert pesos_sem.get("impressions", 0) == 0
    base = ScoreInput(today=hoje, days_active=20, active_ads=5, peak_active_ads=5,
                      impressions_index=20)
    sem_peso = score_creative(base, pesos_sem, regras)
    com_peso = score_creative(base, {**pesos_sem, "impressions": 30}, regras)
    assert "impressions" in {s["key"] for s in com_peso.breakdown["signals"]}
    assert com_peso.score != sem_peso.score
    # sem o dado, o sinal fica de fora e a nota não cai por causa dele
    sem_dado = ScoreInput(today=hoje, days_active=20, active_ads=5, peak_active_ads=5)
    a = score_creative(sem_dado, pesos_sem, regras)
    b = score_creative(sem_dado, {**pesos_sem, "impressions": 30}, regras)
    assert a.score == b.score


# --------------------------------------------------------------------------- agendador


@pytest.fixture
def janela(monkeypatch):
    monkeypatch.setattr(settings, "tz", "America/Sao_Paulo")
    monkeypatch.setattr(settings, "collect_window", "08:00-23:00")
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 1000)


def _kw(s, term, country, max_ads=500) -> Keyword:
    k = Keyword(term=term, country=country, language="pt", max_ads=max_ads, interval_h=24,
                next_run_at=AGORA - timedelta(hours=1))
    s.add(k)
    s.flush()
    return k


def test_orcamento_e_dividido_entre_os_mercados(db_session, janela):
    set_setting(db_session, "collect_market_weights",
                {"br": 50, "us": 30, "latam": 20, "europe": 0, "others": 0})
    db_session.commit()
    assert scheduler.market_budgets(db_session) == {
        "br": 500, "us": 300, "latam": 200, "europe": 0, "others": 0,
    }
    for i in range(3):
        _kw(db_session, f"br{i}", "BR")
        _kw(db_session, f"us{i}", "US")
        _kw(db_session, f"mx{i}", "MX")
    _kw(db_session, "de0", "DE")
    db_session.commit()

    scheduler.tick(db_session, AGORA)
    db_session.commit()
    fila = {
        db_session.get(Keyword, int(j.payload["keyword_id"])).country
        for j in db_session.query(Job).filter(Job.kind == "collect_keyword")
    }
    # cada mercado com fatia recebe a sua vez; Europa (peso 0) espera
    assert fila == {"BR", "US", "MX"}
    por_pais: dict[str, int] = {}
    for j in db_session.query(Job).filter(Job.kind == "collect_keyword"):
        pais = db_session.get(Keyword, int(j.payload["keyword_id"])).country
        por_pais[pais] = por_pais.get(pais, 0) + 1
    assert por_pais == {"BR": 1, "US": 1, "MX": 1}  # 500 anúncios por palavra esgotam a fatia


def test_mercado_que_ja_gastou_a_fatia_nao_tira_a_vez_dos_outros(db_session, janela):
    set_setting(db_session, "collect_market_weights",
                {"br": 50, "us": 50, "latam": 0, "europe": 0, "others": 0})
    kw_br = _kw(db_session, "br", "BR")
    _kw(db_session, "us", "US")
    db_session.add(CollectRun(kind="keyword", country="BR", keyword_id=kw_br.id,
                              started_at=AGORA - timedelta(hours=1), status="ok", ads_seen=500))
    db_session.commit()
    assert scheduler.market_usage_today(db_session, AGORA)["br"] == 500

    scheduler.tick(db_session, AGORA)
    db_session.commit()
    paises = [
        db_session.get(Keyword, int(j.payload["keyword_id"])).country
        for j in db_session.query(Job).filter(Job.kind == "collect_keyword")
    ]
    assert paises == ["US"]


def test_uso_por_mercado_na_api(client, db_session, janela):
    kw = _kw(db_session, "us", "US")
    db_session.add(CollectRun(kind="keyword", country="US", keyword_id=kw.id,
                              started_at=scheduler.utcnow() - timedelta(minutes=5),
                              status="ok", ads_seen=120))
    _kw(db_session, "mx", "MX")
    db_session.commit()
    d = client.get("/api/runs/markets").json()
    assert d["daily_budget"] == 1000
    itens = {i["group"]: i for i in d["items"]}
    assert set(itens) == {"br", "us", "latam", "europe", "others"}
    assert itens["us"]["used"] == 120 and itens["us"]["ads_7d"] == 120
    assert itens["us"]["stale"] is False
    assert itens["latam"]["active_keywords"] == 1 and itens["latam"]["stale"] is True
    assert itens["latam"]["countries"] == ["MX", "CO", "CL", "PE", "AR"]
    assert itens["br"]["stale"] is False  # sem palavra ligada não é "parado"


# --------------------------------------------------------------------------- filtro de país


def test_filtro_de_pais_inclui_criativo_global(client, db_session):
    br = make_creative(db_session, countries=["BR"])
    us = make_creative(db_session, countries=["US"])
    mundo = make_creative(db_session, countries=[GLOBAL])
    db_session.commit()
    assert set(ids(client.get("/api/creatives", params={"country": "US"}))) == {us.id, mundo.id}
    assert set(ids(client.get("/api/creatives", params={"country": ["BR", "US"]}))) == {
        br.id, us.id, mundo.id,
    }
    assert set(ids(client.get("/api/creatives", params={"country": "uk"}))) == {mundo.id}
    assert len(ids(client.get("/api/creatives", params={"country": "ALL"}))) == 3


def test_meta_options_conta_criativos_por_mercado(client, db_session):
    make_creative(db_session, countries=["US"])
    make_creative(db_session, countries=["US", "MX"])
    make_creative(db_session, countries=[GLOBAL])
    make_creative(db_session, countries=["US"], is_active=False)
    db_session.commit()
    d = client.get("/api/meta/options").json()
    mercados = {m["code"]: m for m in d["markets"]}
    assert mercados["US"]["active_creatives"] == 3  # 2 dos EUA + o global
    assert mercados["MX"]["active_creatives"] == 2
    assert mercados["BR"]["active_creatives"] == 1  # só o global
    assert mercados["US"]["name"] == "Estados Unidos" and mercados["MX"]["group"] == "latam"
    assert {s["value"] for s in d["sorts"]} >= {"growth", "impressions", "eu_reach"}
    assert {t["value"] for t in d["offer_types"]} == {"dropshipping", "infoproduto", "outros"}
    assert d["format_labels"]["video"] == "Vídeo"
    assert d["triggers"] and all(t["value"] and t["label"] for t in d["triggers"])


# --------------------------------------------------------------------------- em alta


def test_em_alta_exige_crescimento_medido(client, db_session):
    subiu7 = make_creative(db_session, active_ads=5, growth_7d_pct=80)
    subiu72 = make_creative(db_session, active_ads=3, growth_72h_delta=2)
    make_creative(db_session, active_ads=5)  # sem dado de crescimento
    make_creative(db_session, active_ads=5, growth_7d_pct=-20, growth_72h_delta=0)  # caiu
    make_creative(db_session, active_ads=2, growth_7d_pct=300)  # poucas variações
    make_creative(db_session, active_ads=5, growth_7d_pct=90,
                  start_date=today() - timedelta(days=40))  # antigo demais
    db_session.commit()
    params = {"growing": "true", "min_active_ads": 3, "max_days": 14, "sort": "growth"}
    assert ids(client.get("/api/creatives", params=params)) == [subiu7.id, subiu72.id]
    contagem = client.get("/api/creatives/counts").json()["counts"]
    assert contagem["em_alta"] == 2 and contagem["todos"] == 6


def test_ordenar_por_crescimento_deixa_sem_dado_no_fim(client, db_session):
    a = make_creative(db_session, growth_7d_pct=10)
    b = make_creative(db_session, growth_7d_pct=150)
    c = make_creative(db_session)
    db_session.commit()
    assert ids(client.get("/api/creatives", params={"sort": "growth"})) == [b.id, a.id, c.id]
    item = client.get("/api/creatives", params={"sort": "growth"}).json()["items"][-1]
    assert item["growth_7d_pct"] is None and item["growth_72h_delta"] is None


def test_ordenar_por_crescimento_nao_premia_queda(client, db_session):
    caiu = make_creative(db_session, growth_7d_pct=-30, growth_72h_delta=0, score=90)
    parado = make_creative(db_session, growth_7d_pct=0, score=80)
    sem_foto = make_creative(db_session, score=95)
    subiu = make_creative(db_session, growth_7d_pct=20, score=10)
    subiu_72h = make_creative(db_session, growth_7d_pct=0, growth_72h_delta=4, score=5)
    db_session.commit()
    # quem cresceu vem primeiro; o resto fica pela nota, sem "queda" passar na frente de "sem foto"
    assert ids(client.get("/api/creatives", params={"sort": "growth"})) == [
        subiu.id, subiu_72h.id, sem_foto.id, caiu.id, parado.id,
    ]


def test_escalando_agora_pede_tempo_variacoes_e_crescimento(client, db_session):
    antigo = today() - timedelta(days=40)
    forte = make_creative(db_session, active_ads=8, growth_7d_pct=60, start_date=antigo)
    make_creative(db_session, active_ads=8, growth_7d_pct=60,
                  start_date=today() - timedelta(days=3))  # novo demais
    make_creative(db_session, active_ads=2, growth_7d_pct=100, start_date=antigo)  # 1 -> 2
    make_creative(db_session, active_ads=8, growth_7d_pct=0, start_date=antigo)  # parado
    make_creative(db_session, active_ads=8, start_date=antigo)  # sem foto para comparar
    db_session.commit()
    params = {"growing": "true", "min_active_ads": 3, "min_days": 7}
    assert ids(client.get("/api/creatives", params=params)) == [forte.id]
    contagem = client.get("/api/creatives/counts").json()["counts"]
    assert contagem["escalando"] == 1 and contagem["em_alta"] == 1


def test_contagem_das_abas_respeita_o_mercado(client, db_session):
    make_creative(db_session, countries=["US"], badge="campeao")
    make_creative(db_session, countries=["BR"], badge="campeao")
    make_creative(db_session, countries=["BR"], badge="ascensao")
    make_creative(db_session, countries=["BR"], is_active=False)
    db_session.commit()
    geral = client.get("/api/creatives/counts").json()["counts"]
    assert geral["campeoes"] == 2 and geral["ascensao"] == 1
    assert geral["todos"] == 3 and geral["acervo"] == 1
    eua = client.get("/api/creatives/counts", params={"country": "US"}).json()["counts"]
    assert eua["campeoes"] == 1 and eua["ascensao"] == 0 and eua["todos"] == 1


def test_hoje_traz_em_alta_e_filtra_por_mercado(client, db_session):
    us = make_creative(db_session, countries=["US"], active_ads=4, growth_7d_pct=50)
    br = make_creative(db_session, countries=["BR"], active_ads=4, growth_7d_pct=90)
    db_session.commit()
    d = client.get("/api/today").json()
    assert [c["id"] for c in d["trending"]] == [br.id, us.id] and d["countries"] == []
    d = client.get("/api/today", params={"country": "US"}).json()
    assert [c["id"] for c in d["trending"]] == [us.id] and d["countries"] == ["US"]


# --------------------------------------------------------------------------- filtros novos


def test_filtro_tipo_de_oferta(client, db_session):
    loja = make_landing(db_session, store_platform="Shopify")
    info = make_landing(db_session, info_platform="Hotmart")
    vsl = make_landing(db_session, vsl_player="VTurb", checkout="Kiwify")
    nada = make_landing(db_session)
    drop = make_creative(db_session, landing_page_id=loja.id)
    curso = make_creative(db_session, landing_page_id=info.id)
    video = make_creative(db_session, landing_page_id=vsl.id)
    vazio = make_creative(db_session, landing_page_id=nada.id)
    sem_pagina = make_creative(db_session)
    db_session.commit()

    def lista(tipo):
        return set(ids(client.get("/api/creatives", params={"offer_type": tipo})))

    assert lista("dropshipping") == {drop.id, video.id}
    assert lista("infoproduto") == {curso.id, video.id}
    assert lista("outros") == {vazio.id, sem_pagina.id}
    assert client.get("/api/creatives", params={"offer_type": "xx"}).status_code == 422


def test_filtro_gatilho_idioma_categoria_e_curtidas(client, db_session):
    grande = make_page(db_session, "Marca Grande", like_count=50000,
                       categories=["Health & Beauty"])
    pequena = make_page(db_session, "Lojinha", like_count=120, categories=["Clothing (Brand)"])
    frete = make_creative(db_session, grande, body_text="Aproveite o FRETE GRÁTIS hoje",
                          language="pt")
    cod = make_creative(db_session, pequena, body_text="Envío gratis y pago contra entrega",
                        language="es")
    liso = make_creative(db_session, pequena, body_text="Conheça a coleção", language=None)
    db_session.commit()

    opcoes = client.get("/api/meta/options").json()
    assert {c["value"] for c in opcoes["page_categories"]} == {
        "Health & Beauty", "Clothing (Brand)",
    }
    gatilhos = [t["value"] for t in opcoes["triggers"]]
    achados = set()
    for g in gatilhos:
        achados |= set(ids(client.get("/api/creatives", params={"trigger": g})))
    assert frete.id in achados and cod.id in achados and liso.id not in achados
    # gatilho desconhecido é ignorado, não esvazia a lista
    assert len(ids(client.get("/api/creatives", params={"trigger": "nao_existe"}))) == 3

    assert ids(client.get("/api/creatives", params={"language": "es"})) == [cod.id]
    assert ids(client.get("/api/creatives", params={"page_category": "Health & Beauty"})) == [
        frete.id
    ]
    assert ids(client.get("/api/creatives", params={"min_page_likes": 1000})) == [frete.id]
    cartao = client.get("/api/creatives", params={"min_page_likes": 1000}).json()["items"][0]
    assert cartao["page"]["like_count"] == 50000
    assert cartao["page"]["categories"] == ["Health & Beauty"]
    assert cartao["language"] == "pt"


def test_filtro_nicho_adulto(client, db_session):
    potencia = make_creative(db_session, body_text="Recupere o DESEMPENHO MASCULINO na hora H")
    calvo = make_creative(db_session, body_text="Chega de calvície: tônico com minoxidil")
    pelo = make_creative(db_session, body_text="Detén la caída del cabello en 30 días")
    barba = make_creative(db_session, body_text="Óleo para barba cheia")
    cadeira = make_creative(db_session, body_text="The best office chair, free shipping")
    db_session.commit()

    def lista(*assuntos):
        return set(ids(client.get("/api/creatives", params={"adult_niche": list(assuntos)})))

    assert lista("impotencia") == {potencia.id}
    assert lista("calvicie") == {calvo.id, pelo.id}
    assert lista("cabelo_barba") == {pelo.id, barba.id}
    assert lista("impotencia", "calvicie") == {potencia.id, calvo.id, pelo.id}
    assert lista("todos") == {potencia.id, calvo.id, pelo.id, barba.id}
    # assunto desconhecido é ignorado, não esvazia a lista
    assert cadeira.id in lista("nao_existe") and len(lista("nao_existe")) == 5
    contagem = client.get("/api/creatives/counts", params={"adult_niche": "todos"}).json()
    assert contagem["counts"]["todos"] == 4

    opcoes = [o["value"] for o in client.get("/api/meta/options").json()["adult_niches"]]
    assert opcoes[0] == "todos" and {"impotencia", "calvicie", "cabelo_barba"} <= set(opcoes)


def test_sementes_do_nicho_adulto_gravam_o_nicho(db_session):
    from adspy.seeds import run_seeds

    run_seeds(db_session)
    adultas = db_session.query(Keyword).filter(Keyword.niche == "adulto").all()
    assert {(k.term, k.country) for k in adultas} >= {("calvície", "BR"), ("hair loss", "US")}
    assert all(k.active for k in adultas)


def test_filtro_nicho_black_saude(client, db_session):
    peso = make_creative(db_session, body_text="Perca PESO sem dieta: emagrecedor natural")
    azucar = make_creative(db_session, body_text="Controla el azúcar en la sangre en 7 días")
    joelho = make_creative(db_session, body_text="End joint pain and knee pain for good")
    zumbido = make_creative(db_session, body_text="Acabe com o zumbido no ouvido")
    verruga = make_creative(db_session, body_text="Remova verrugas em casa")
    # "rugas" dentro de "tartarugas" não casa (plano v5: verruga agora é do nicho pele)
    tartaruga = make_creative(db_session, body_text="Tartarugas de pelúcia para presente")
    cadeira = make_creative(db_session, body_text="The best office chair, free shipping")
    db_session.commit()

    def lista(*assuntos):
        return set(ids(client.get("/api/creatives", params={"health_niche": list(assuntos)})))

    assert lista("emagrecer") == {peso.id}
    assert lista("diabetes") == {azucar.id}
    assert lista("articulacoes", "audicao") == {joelho.id, zumbido.id}
    assert lista("pele_antiidade") == {verruga.id}
    assert lista("todos") == {peso.id, azucar.id, joelho.id, zumbido.id, verruga.id}
    assert tartaruga.id not in lista("todos")
    # assunto desconhecido é ignorado, não esvazia a lista
    assert cadeira.id in lista("nao_existe") and len(lista("nao_existe")) == 7
    # combina com o nicho adulto (E)
    assert set(ids(client.get(
        "/api/creatives", params={"health_niche": "todos", "adult_niche": "todos"}
    ))) == set()
    contagem = client.get("/api/creatives/counts", params={"health_niche": "todos"}).json()
    assert contagem["counts"]["todos"] == 5

    opcoes = [o["value"] for o in client.get("/api/meta/options").json()["health_niches"]]
    assert opcoes[0] == "todos"
    assert {"emagrecer", "diabetes", "articulacoes", "audicao", "menopausa"} <= set(opcoes)


def test_sementes_do_nicho_black_saude_em_todos_os_mercados(db_session):
    from adspy.seeds import run_seeds

    run_seeds(db_session)
    saude = db_session.query(Keyword).filter(Keyword.niche == "saude").all()
    paises = {k.country for k in saude}
    assert paises == {"BR", "US", "MX", "CO", "CL", "PE", "AR"}
    assert {(k.term, k.country) for k in saude} >= {
        ("perder peso", "BR"), ("tinnitus", "US"), ("bajar de peso", "AR"),
    }
    assert all(k.active and k.next_run_at is not None for k in saude)
    assert {k.language for k in saude if k.country in {"MX", "CO", "CL", "PE", "AR"}} == {"es"}
    # rodar de novo não duplica
    antes = db_session.query(Keyword).count()
    run_seeds(db_session)
    assert db_session.query(Keyword).count() == antes


def test_filtro_situacao_da_pagina_de_venda_e_impressoes(client, db_session):
    ok = make_landing(db_session, status="ok")
    erro = make_landing(db_session, status="failed", last_error="A página demorou demais.")
    lida = make_creative(db_session, landing_page_id=ok.id, impressions_index=9,
                         impressions_text="50 mil a 100 mil")
    falhou = make_creative(db_session, landing_page_id=erro.id, impressions_index=2,
                           impressions_text="1 mil a 2 mil")
    sem = make_creative(db_session)
    db_session.commit()

    def lista(**p):
        return ids(client.get("/api/creatives", params=p))

    assert lista(landing_status="lida") == [lida.id]
    assert lista(landing_status="com_erro") == [falhou.id]
    assert lista(landing_status="nao_lida") == [sem.id]
    assert lista(min_impressions_index=5) == [lida.id]
    assert lista(sort="impressions") == [lida.id, falhou.id, sem.id]
    cartao = client.get("/api/creatives", params={"landing_status": "com_erro"}).json()["items"][0]
    assert cartao["landing_status"] == "failed" and cartao["impressions_text"] == "1 mil a 2 mil"
    dossie = client.get(f"/api/creatives/{falhou.id}").json()
    assert dossie["landing_page"]["last_error"] == "A página demorou demais."
    assert "reach" in dossie


def test_dossie_mostra_alcance_sem_inventar(client, db_session):
    pagina = make_page(db_session, "Marca", like_count=900)
    c = make_creative(db_session, pagina, countries=["DE"], impressions_index=4,
                      impressions_text="5 mil a 10 mil")
    vazio = make_creative(db_session, pagina)
    for n, total in enumerate((700, 1200)):
        db_session.add(Ad(
            ad_archive_id=f"ad{c.id}{n}", creative_id=c.id, page_id=pagina.id, is_active=True,
            first_seen_at=AGORA, last_seen_at=AGORA, raw={},
            eu_reach={"total": total, "by_country": {"DE": total}, "by_age_gender": {}},
        ))
    db_session.commit()
    alcance = client.get(f"/api/creatives/{c.id}").json()["reach"]
    assert alcance["impressions_text"] == "5 mil a 10 mil"
    assert alcance["page_like_count"] == 900
    # o mesmo público vê as variações: vale o maior número, não a soma
    assert alcance["eu"]["total"] == 1200 and alcance["eu"]["by_country"] == {"DE": 1200}
    sem = client.get(f"/api/creatives/{vazio.id}").json()["reach"]
    assert sem["impressions_text"] is None and sem["eu"] is None


# --------------------------------------------------------------------------- lojas vencedoras


def test_lojas_vencedoras_ranqueia_paginas(client, db_session):
    grande = make_page(db_session, "Loja Grande", like_count=10, categories=["Shopping"])
    media = make_page(db_session, "Loja Média", like_count=900)
    lp = make_landing(db_session, domain="grande.com", store_platform="Shopify")
    for _ in range(3):
        make_creative(db_session, grande, landing_page_id=lp.id, active_ads=4,
                      link_url="https://grande.com/p", countries=["US"])
    make_creative(db_session, grande, badge="campeao", active_ads=2, countries=["US"],
                  link_url="https://outra.com/x")
    make_creative(db_session, media, active_ads=1, countries=["BR"],
                  link_url="https://media.com.br/p")
    make_creative(db_session, media, is_active=False)
    db_session.commit()

    d = client.get("/api/stores").json()
    assert d["total"] == 2
    primeira, segunda = d["items"]
    assert primeira["name"] == "Loja Grande"
    assert primeira["active_creatives"] == 4 and primeira["active_ads"] == 14
    assert primeira["champions"] == 1
    assert primeira["domain"] == "grande.com" and primeira["domains_count"] == 2
    assert primeira["store_platform"] == "Shopify" and primeira["countries"] == ["US"]
    assert primeira["growth_7d_delta"] is None  # ainda sem foto de 7 dias: sem dado
    assert segunda["active_creatives"] == 1 and segunda["domain"] == "media.com.br"

    assert [i["name"] for i in client.get("/api/stores", params={"sort": "likes"}).json()[
        "items"
    ]] == ["Loja Média", "Loja Grande"]
    assert [i["name"] for i in client.get("/api/stores", params={"country": "BR"}).json()[
        "items"
    ]] == ["Loja Média"]
    assert client.get("/api/stores", params={"min_active_creatives": 2}).json()["total"] == 1
    assert client.get("/api/stores", params={"q": "grande"}).json()["total"] == 1
    assert client.get("/api/stores", params={"page_category": "Shopping"}).json()["total"] == 1


def test_seguir_loja_cria_concorrente_uma_vez(client, db_session):
    pagina = make_page(db_session, "  Loja   Nova ")
    make_creative(db_session, pagina)
    db_session.commit()
    r = client.post(f"/api/stores/{pagina.id}/follow")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["created"] is True and d["competitor_name"] == "Loja Nova"
    db_session.expire_all()
    assert db_session.get(Page, pagina.id).competitor_id == d["competitor_id"]
    de_novo = client.post(f"/api/stores/{pagina.id}/follow").json()
    assert de_novo["created"] is False and de_novo["competitor_id"] == d["competitor_id"]
    assert db_session.query(Competitor).count() == 1
    assert client.post("/api/stores/999999/follow").status_code == 404


# --------------------------------------------------------------------------- página de venda


def test_reprocessar_paginas_com_erro(client, db_session):
    erro = make_landing(db_session, status="failed", last_error="Erro 503.")
    orfa = make_landing(db_session, status="failed")
    boa = make_landing(db_session, status="ok")
    make_creative(db_session, landing_page_id=erro.id)
    make_creative(db_session, landing_page_id=boa.id)
    db_session.commit()
    assert client.get("/api/health").json()["failed_landings"] == 2
    r = client.post("/api/ops/retry-landings")
    assert r.status_code == 200, r.text
    assert r.json() == {"failed": 2, "queued": 1}  # a órfã não tem criativo: não gasta leitura
    tarefas = db_session.query(Job).all()
    assert [j.payload["landing_page_id"] for j in tarefas] == [erro.id]
    assert orfa.id not in [j.payload["landing_page_id"] for j in tarefas]
    # pedir de novo não duplica a tarefa
    assert client.post("/api/ops/retry-landings").json()["queued"] == 0


def test_pagina_de_catalogo_nao_vira_preco_de_produto():
    cartoes = "".join(
        f'<div class="card"><h3>Produto {i}</h3><span>R$ {i}9,90</span></div>' for i in range(1, 9)
    )
    extraido = ld.extract(f"<html><head><title>Loja</title></head><body>{cartoes}</body></html>",
                          "https://loja.com/collections/all")
    assert extraido.price is None and extraido.price_note == ld.CATALOG_NOTE
    produto = ld.extract(
        "<html><head><title>Tênis</title></head><body><h1>Tênis</h1>"
        "<p>De R$ 199,90 por R$ 99,90</p></body></html>",
        "https://loja.com/products/tenis",
    )
    assert produto.price_note is None
