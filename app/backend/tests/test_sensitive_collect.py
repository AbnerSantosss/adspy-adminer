"""Testes da coleta dos nichos sensíveis (plano v5, N2).

Cobre `adspy/lexicon/keywords.py` (sincronização das palavras, rendimento e poda), a fatia
sensível do agendador (piso por nicho, fatias por grupo, simulação de um dia de 15 000 anúncios),
a bola de neve sensível, a matriz de cobertura e a tarefa `collect_keyword` (frase exata e
contagem de sensíveis).
"""

from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy import delete, func, select

from adspy.collector import base
from adspy.collector.base import CollectResult
from adspy.collector.meta_browser import build_url
from adspy.collector.parse import iter_fixture
from adspy.config import settings
from adspy.enrich import snowball
from adspy.ingest import tasks
from adspy.jobs import queue, scheduler
from adspy.lexicon import coverage, keywords, store
from adspy.lexicon.normalize import normalize_term
from adspy.markets import GROUPS, MARKET_BY_CODE, group_of
from adspy.models import (
    CollectRun,
    ConceptMarket,
    Creative,
    CreativeSensitive,
    Job,
    Keyword,
    LexiconTerm,
    Page,
)

FIXTURES = Path(__file__).parent / "fixtures"
# 12:00 UTC = 09:00 em São Paulo
AGORA = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)
PRIO = ["desempenho_masculino", "calvicie", "emagrecimento"]
TODOS = ["BR", "US", "CA", "GB", "AU", "MX", "CO", "CL", "PE", "AR", "ES", "PT", "IT", "FR", "DE"]


@pytest.fixture(autouse=True)
def ambiente(monkeypatch):
    monkeypatch.setattr(settings, "tz", "America/Sao_Paulo")
    monkeypatch.setattr(settings, "collect_window", "00:00-24:00")
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 15000)
    store.clear_cache()
    yield
    store.clear_cache()


def mk_term(
    s,
    display: str,
    niche: str | None = "desempenho_masculino",
    lang: str = "pt",
    *,
    dimension: str = "nicho",
    kind: str = "forte",
    collect: bool = True,
    exact: bool = False,
    verified: bool = True,
    active: bool = True,
    hits: int = 0,
    key: str | None = None,
    concept: str | None = None,
) -> LexiconTerm:
    t = LexiconTerm(
        dimension=dimension, niche=niche, key=key, lang=lang, term=normalize_term(display),
        display=display, kind=kind, weight=1.0, collect=collect, exact_phrase=exact,
        verified=verified, active=active, hits_7d=hits, concept=concept,
    )
    s.add(t)
    s.flush()
    return t


def mk_kw(s, term: str, country: str = "BR", **kw) -> Keyword:
    kw.setdefault("language", MARKET_BY_CODE[country].language)
    k = Keyword(term=term, country=country, **kw)
    s.add(k)
    s.flush()
    return k


def mk_sens(s, term: str, country: str, niche: str, **kw) -> Keyword:
    """Palavra gerida pela sincronização (fonte `dicionario`)."""
    kw.setdefault("interval_h", 96)
    kw.setdefault("max_ads", 100)
    return mk_kw(
        s, term, country, source="dicionario", sens_niche=niche,
        niche=keywords.keyword_niche(niche), **kw,
    )


def palavras(s) -> dict[tuple[str, str], Keyword]:
    return {(k.term, k.country): k for k in s.execute(select(Keyword)).scalars()}


def jobs(s, kind: str = "collect_keyword") -> list[Job]:
    return s.execute(select(Job).where(Job.kind == kind).order_by(Job.id)).scalars().all()


def sens_cfg(s, **valores) -> None:
    scheduler.set_setting(s, scheduler.SENSITIVE_COLLECT_KEY, valores)
    s.flush()


# --------------------------------------------------------------------------- regras puras


def test_paises_de_cada_termo():
    n = normalize_term
    assert keywords.countries_for(n("ejaculação precoce"), "pt", TODOS) == ["BR", "PT"]
    assert keywords.countries_for(n("disfunção eréctil"), "pt", TODOS) == ["PT"]
    assert keywords.countries_for(n("pagamento na entrega"), "pt", TODOS) == ["PT"]
    assert keywords.countries_for(n("tadalafila"), "pt", TODOS) == ["BR"]
    # produto descoberto vale nos dois países de língua portuguesa
    assert keywords.countries_for(n("tadalafila"), "pt", TODOS, product=True) == ["BR", "PT"]
    assert keywords.countries_for(n("contraentrega"), "es", TODOS) == ["CO", "PE"]
    assert keywords.countries_for(n("pastillas para adelgazar"), "es", TODOS) == [
        "MX", "CO", "CL", "PE", "AR", "ES",
    ]
    assert keywords.countries_for(n("hair loss"), "en", TODOS) == ["US", "CA", "GB", "AU"]
    assert keywords.countries_for(n("perdita di capelli"), "it", TODOS) == ["IT"]
    # sempre dentro de sensitive_countries
    assert keywords.countries_for(n("hair loss"), "en", ["BR", "GB"]) == ["GB"]
    assert keywords.countries_for(n("hair loss"), "en", ["BR"]) == []


@pytest.mark.parametrize(
    ("rendimento", "faixa"),
    [(None, "baixo"), (0.0, "baixo"), (0.0999, "baixo"), (0.10, "medio"), (0.2999, "medio"),
     (0.30, "alto"), (1.0, "alto")],
)
def test_faixa_de_rendimento(rendimento, faixa):
    assert keywords.yield_band(rendimento) == faixa


def test_intervalo_por_faixa():
    assert [keywords.interval_for({}, f) for f in ("alto", "medio", "baixo")] == [48, 96, 168]
    cfg = {"yield_intervals_days": {"alto": 1, "medio": 0.5, "baixo": True}}
    assert keywords.interval_for(cfg, "alto") == 24
    assert keywords.interval_for(cfg, "medio") == 12
    assert keywords.interval_for(cfg, "baixo") == 168  # valor inválido: padrão
    assert keywords.interval_for({"yield_intervals_days": "x"}, "medio") == 96


@pytest.mark.parametrize(
    ("termo", "ok"),
    [("minoxidil", True), ("viagra", True), ("sal azul", True), ("sal", False), ("kit", False),
     ("v1agra", False), ("chá   seca barriga", True)],
)
def test_tamanho_minimo_de_produto(termo, ok):
    assert keywords.eligible_length(termo) is ok


def test_nicho_geral_da_palavra_sensivel():
    assert keywords.keyword_niche("desempenho_masculino") == "adulto"
    assert keywords.keyword_niche("calvicie") == "adulto"
    assert keywords.keyword_niche("emagrecimento") == "saude"
    assert keywords.keyword_niche("pegadas") is None
    assert keywords.keyword_niche(None) is None


@pytest.mark.parametrize(
    ("palavra", "tarefa", "esperado"),
    [(100, None, 100), (100, 80, 80), (50, 80, 50), (0, 80, 80), (100, "80", 100),
     (100, True, 100), (100, 0, 100), (None, None, 0)],
)
def test_max_ads_da_tarefa(palavra, tarefa, esperado):
    assert scheduler.job_max_ads(palavra, tarefa) == esperado


def test_url_de_frase_exata():
    exata = urlparse(build_url("BR", term="ozempic natural", exact_phrase=True))
    q = parse_qs(exata.query)
    assert q["q"] == ['"ozempic natural"']
    assert q["search_type"] == ["keyword_exact_phrase"]
    # aspas já digitadas não duplicam
    q2 = parse_qs(urlparse(build_url("BR", term='"ozempic natural"', exact_phrase=True)).query)
    assert q2["q"] == ['"ozempic natural"']
    solta = parse_qs(urlparse(build_url("BR", term="ozempic natural")).query)
    assert solta["q"] == ["ozempic natural"]
    assert solta["search_type"] == ["keyword_unordered"]


# --------------------------------------------------------------------------- sincronização


def test_sync_cria_palavras_por_pais_e_idioma(db_session):
    s = db_session
    mk_term(s, "ejaculação precoce", hits=9)
    mk_term(s, "disfunção eréctil")
    mk_term(s, "tadalafila")
    mk_term(s, "erectile dysfunction", lang="en", exact=True)
    mk_term(s, "contraentrega", "emagrecimento", "es")
    mk_term(s, "pastillas para adelgazar", "emagrecimento", "es")
    # fora: sem collect, não conferido, desligado, idioma "*"
    mk_term(s, "pau duro", collect=False)
    mk_term(s, "pinto grande", verified=False)
    mk_term(s, "rola dura", active=False)
    mk_term(s, "🍆", lang="*")
    s.commit()

    rel = keywords.sync_keywords(s, AGORA)
    s.commit()

    kws = palavras(s)
    assert set(kws) == {
        ("ejaculação precoce", "BR"), ("ejaculação precoce", "PT"),
        ("disfunção eréctil", "PT"),
        ("tadalafila", "BR"),
        *(("erectile dysfunction", c) for c in ("US", "CA", "GB", "AU")),
        ("contraentrega", "CO"), ("contraentrega", "PE"),
        *(("pastillas para adelgazar", c) for c in ("MX", "CO", "CL", "PE", "AR", "ES")),
    }
    assert rel.created_total == 16 and sum(rel.active.values()) == 16
    assert rel.created[("BR", "desempenho_masculino")] == 2

    k = kws[("tadalafila", "BR")]
    assert (k.source, k.sens_niche, k.niche, k.language) == (
        "dicionario", "desempenho_masculino", "adulto", "pt",
    )
    assert (k.interval_h, k.max_ads, k.next_run_at, k.active) == (96, 100, None, True)
    assert k.exact_phrase is False
    assert kws[("erectile dysfunction", "GB")].exact_phrase is True
    assert kws[("pastillas para adelgazar", "AR")].niche == "saude"

    # segunda rodada: nada muda
    rel2 = keywords.sync_keywords(s, AGORA + timedelta(hours=1))
    s.commit()
    assert (rel2.created_total, rel2.updated, rel2.deactivated) == (0, 0, 0)
    assert len(palavras(s)) == 16


def test_sync_frase_exata_em_todo_termo_composto_com_a_chave(db_session):
    s = db_session
    mk_term(s, "ejaculação precoce")
    mk_term(s, "tadalafila")
    sens_cfg(s, exact_phrase_multiword=True)
    s.commit()
    keywords.sync_keywords(s, AGORA)
    kws = palavras(s)
    assert kws[("ejaculação precoce", "BR")].exact_phrase is True
    assert kws[("tadalafila", "BR")].exact_phrase is False


def test_sync_teto_por_nicho_e_idioma(db_session):
    s = db_session
    scheduler.set_setting(s, scheduler.SENSITIVE_COUNTRIES_KEY, ["BR"])
    for i in range(30):
        mk_term(s, f"termo prioritario {i:02d}", hits=100 - i)
    for i in range(8):
        mk_term(s, f"termo comum {i:02d}", "prostata", hits=100 - i)
    s.commit()

    rel = keywords.sync_keywords(s, AGORA)
    s.commit()
    por_nicho = Counter(k.sens_niche for k in palavras(s).values())
    assert por_nicho == {"desempenho_masculino": 25, "prostata": 6}
    # ficam os termos com mais acertos
    termos = {k.term for k in palavras(s).values()}
    assert "termo prioritario 24" in termos and "termo prioritario 25" not in termos
    assert "termo comum 05" in termos and "termo comum 06" not in termos
    assert rel.created_total == 31


def test_sync_pegadas_so_com_a_chave_ligada(db_session):
    s = db_session
    mk_term(s, "contraentrega", None, "es", dimension="oferta", key="pague_na_entrega")
    s.commit()
    keywords.sync_keywords(s, AGORA)
    s.commit()
    assert palavras(s) == {}

    sens_cfg(s, footprint_keywords=True)
    s.commit()
    keywords.sync_keywords(s, AGORA)
    s.commit()
    kws = palavras(s)
    assert set(kws) == {("contraentrega", "CO"), ("contraentrega", "PE")}
    k = kws[("contraentrega", "CO")]
    assert (k.sens_niche, k.sens_key, k.niche) == ("pegadas", "pague_na_entrega", None)


def test_sync_nao_duplica_nem_mexe_na_palavra_manual(db_session):
    s = db_session
    mk_term(s, "ejaculação precoce", key="ejaculacao_precoce")
    manual = mk_kw(s, "Ejaculação  Precoce", "BR", niche="adulto", interval_h=24, max_ads=500)
    ja_marcada = mk_kw(s, "ejaculação precoce", "PT", sens_niche="outro_nicho")
    s.commit()

    rel = keywords.sync_keywords(s, AGORA)
    s.commit()
    s.refresh(manual)
    s.refresh(ja_marcada)
    # nenhuma palavra nova: BR e PT já existem como manuais
    assert s.scalar(select(func.count()).select_from(Keyword)) == 2
    assert (manual.source, manual.interval_h, manual.max_ads, manual.active) == (
        "manual", 24, 500, True,
    )
    assert (manual.sens_niche, manual.sens_key) == ("desempenho_masculino", "ejaculacao_precoce")
    assert ja_marcada.sens_niche == "outro_nicho"  # já tinha nicho: fica como está
    assert rel.manual_conflicts == 2 and rel.manual_tagged == 1
    assert rel.created_total == 0


def test_sync_desliga_e_religa_so_as_geridas(db_session):
    s = db_session
    a = mk_term(s, "ejaculação precoce")
    mk_term(s, "tadalafila")
    s.commit()
    keywords.sync_keywords(s, AGORA)
    s.commit()
    kws = palavras(s)
    kw_a, kw_b = kws[("ejaculação precoce", "BR")], kws[("tadalafila", "BR")]

    # o usuário desliga a B; o léxico tira a A
    kw_b.active = False
    a.collect = False
    s.commit()
    rel = keywords.sync_keywords(s, AGORA)
    s.commit()
    s.refresh(kw_a)
    assert kw_a.active is False and rel.deactivated == 2  # A em BR e em PT

    # A volta ao léxico: só ela é religada; a B, que o usuário desligou, fica desligada
    a.collect = True
    s.commit()
    rel = keywords.sync_keywords(s, AGORA + timedelta(days=1))
    s.commit()
    s.refresh(kw_a)
    s.refresh(kw_b)
    assert kw_a.active is True and kw_b.active is False
    assert rel.reactivated == 2 and rel.created_total == 0


def test_sync_desliga_geridas_repetidas(db_session):
    s = db_session
    mk_term(s, "tadalafila")
    mk_term(s, "sildenafila")
    g1 = mk_sens(s, "tadalafila", "BR", "desempenho_masculino")
    g2 = mk_sens(s, "Tadalafila", "BR", "desempenho_masculino")
    gerida = mk_sens(s, "sildenafila", "BR", "desempenho_masculino")
    manual = mk_kw(s, "Sildenafila", "BR", niche="adulto")
    s.commit()

    keywords.sync_keywords(s, AGORA)
    s.commit()
    for k in (g1, g2, gerida, manual):
        s.refresh(k)
    assert (g1.active, g2.active) == (True, False)  # fica a mais antiga
    assert gerida.active is False and manual.active is True  # a manual ganha
    assert manual.sens_niche == "desempenho_masculino"


def test_sync_de_produtos_com_limite_diario(db_session):
    s = db_session
    mk_term(
        s, "Gelatina Mounjaro", "emagrecimento", kind="produto", collect=False,
        concept="gelatina_mounjaro", hits=5,
    )
    mk_term(s, "sal", "emagrecimento", kind="produto", collect=False, concept="sal_rosa")
    mk_term(
        s, "gotas milagrosas", "emagrecimento", kind="produto", collect=False, verified=False,
    )
    s.add(ConceptMarket(concept="gelatina_mounjaro", niche="emagrecimento", country="MX",
                        ads_active=3))
    s.add(ConceptMarket(concept="sal_rosa", niche="emagrecimento", country="US", ads_active=9))
    sens_cfg(s, max_auto_keywords_day=2)
    s.commit()

    rel = keywords.sync_keywords(s, AGORA)
    s.commit()
    kws = palavras(s)
    # onde o conceito apareceu (MX) primeiro, depois os países do idioma (BR, PT)
    assert set(kws) == {("Gelatina Mounjaro", "MX"), ("Gelatina Mounjaro", "BR")}
    assert kws[("Gelatina Mounjaro", "MX")].language == "es"
    assert kws[("Gelatina Mounjaro", "MX")].source == "produto"
    assert (rel.products_created, rel.products_waiting) == (2, 1)

    # mesmo dia: o limite já foi usado
    rel = keywords.sync_keywords(s, AGORA + timedelta(hours=2))
    s.commit()
    assert (rel.products_created, rel.products_waiting) == (0, 1)
    assert len(palavras(s)) == 2

    # dia seguinte: entra o que faltava, e as que já existem continuam ligadas
    rel = keywords.sync_keywords(s, AGORA + timedelta(days=1))
    s.commit()
    assert rel.products_created == 1 and rel.deactivated == 0
    assert ("Gelatina Mounjaro", "PT") in palavras(s)
    assert all(k.active for k in palavras(s).values())


def test_sync_etiqueta_palavra_manual_pelo_lexico(db_session):
    s = db_session
    mk_term(s, "ejaculação precoce", collect=False, key="ejaculacao_precoce")
    adulta = mk_kw(s, "remédio para ejaculação precoce", "BR", niche="adulto")
    sem_nicho = mk_kw(s, "ejaculação precoce barata", "BR")
    s.commit()

    rel = keywords.sync_keywords(s, AGORA)
    s.commit()
    s.refresh(adulta)
    s.refresh(sem_nicho)
    assert adulta.sens_niche == "desempenho_masculino"
    assert adulta.sens_key == "ejaculacao_precoce"
    assert sem_nicho.sens_niche is None  # só as de nicho adulto ou saúde
    assert rel.manual_tagged == 1 and rel.created_total == 0


def test_sync_com_a_coleta_sensivel_desligada(db_session):
    s = db_session
    mk_term(s, "tadalafila")
    sens_cfg(s, enabled=False)
    s.commit()
    rel = keywords.sync_keywords(s, AGORA)
    assert rel.skipped and palavras(s) == {}

    sens_cfg(s, enabled=True)
    s.commit()
    keywords.sensitive_keywords_sync(s, {})  # o handler confirma sozinho
    s.rollback()
    assert ("tadalafila", "BR") in palavras(s)
    estado = scheduler.get_setting(s, keywords.STATE_KEY)
    assert estado["last_report"]["created"] == 1


# --------------------------------------------------------------------------- rendimento e poda


def test_rendimento_define_o_intervalo(db_session):
    s = db_session
    kw = mk_sens(s, "tadalafila", "BR", "desempenho_masculino")
    s.commit()
    t0 = AGORA - timedelta(hours=1)

    keywords.apply_tally(s, kw, 1, 100, 40, t0, now=AGORA)
    assert (kw.recent_yield, kw.ads_sensitive_total, kw.zero_runs) == (0.4, 40, 0)
    assert kw.interval_h == 48 and kw.next_run_at == t0 + timedelta(hours=48)

    keywords.apply_tally(s, kw, 2, 100, 0, t0, now=AGORA)
    assert kw.recent_yield == 0.2 and kw.interval_h == 96 and kw.zero_runs == 1

    # contagem repetida da mesma coleta não conta de novo
    keywords.apply_tally(s, kw, 2, 100, 0, t0, now=AGORA)
    assert kw.zero_runs == 1 and kw.ads_sensitive_total == 40

    keywords.apply_tally(s, kw, 3, 200, 10, t0, now=AGORA)
    assert kw.recent_yield == round(50 / 400, 4) and kw.interval_h == 96
    keywords.apply_tally(s, kw, 4, 200, 5, t0, now=AGORA)
    # só as 3 últimas: (0 + 10 + 5) / 500
    assert kw.recent_yield == 0.03 and kw.interval_h == 168
    assert kw.auto_paused_at is None


def test_poda_e_reteste(db_session):
    s = db_session
    kw = mk_sens(s, "tadalafila", "BR", "desempenho_masculino")
    s.commit()

    keywords.apply_tally(s, kw, 1, 50, 1, AGORA, now=AGORA)
    keywords.apply_tally(s, kw, 2, 50, 0, AGORA, now=AGORA)
    assert kw.auto_paused_at is None  # só 2 coletas
    keywords.apply_tally(s, kw, 3, 50, 0, AGORA, now=AGORA)
    # 3 coletas com 1 sensível (< 2): podada, reteste em 14 dias
    assert kw.auto_paused_at == AGORA
    assert kw.next_run_at == AGORA + timedelta(days=14)
    cfg = scheduler.get_sensitive_config(s)
    assert s.scalar(
        select(func.count()).select_from(Keyword).where(
            Keyword.id == kw.id, scheduler.keyword_available_clause(AGORA, cfg)
        )
    ) == 0

    # reteste sem sensível: continua podada
    depois = AGORA + timedelta(days=14)
    keywords.apply_tally(s, kw, 4, 50, 0, depois, now=depois)
    assert kw.auto_paused_at == depois and kw.next_run_at == depois + timedelta(days=14)

    # reteste com sensível: volta, com a conta recomeçada
    mais = depois + timedelta(days=14)
    keywords.apply_tally(s, kw, 5, 50, 20, mais, now=mais)
    assert kw.auto_paused_at is None
    assert kw.recent_yield == 0.4 and kw.interval_h == 48
    assert kw.next_run_at == mais + timedelta(hours=48)
    historico = scheduler.get_setting(s, keywords.HISTORY_KEY)
    assert historico[str(kw.id)] == [[5, 50, 20]]


def test_palavra_manual_so_ganha_os_numeros(db_session):
    s = db_session
    proxima = AGORA + timedelta(hours=5)
    kw = mk_kw(s, "tadalafila", "BR", sens_niche="desempenho_masculino", interval_h=24,
               next_run_at=proxima)
    s.commit()
    for i in range(1, 5):
        keywords.apply_tally(s, kw, i, 100, 0, AGORA, now=AGORA)
    assert kw.zero_runs == 4 and kw.recent_yield == 0.0
    assert kw.auto_paused_at is None and kw.interval_h == 24 and kw.next_run_at == proxima


def test_coleta_sem_anuncios_conta_na_hora(db_session):
    s = db_session
    kw = mk_sens(s, "tadalafila", "BR", "desempenho_masculino")
    run = CollectRun(kind="keyword", keyword_id=kw.id, country="BR", started_at=AGORA,
                     status="ok")
    s.add(run)
    s.commit()
    keywords.enqueue_keyword_tally(s, kw, run, [])
    assert jobs(s, keywords.TALLY_KIND) == []
    assert kw.zero_runs == 1 and kw.recent_yield == 0.0


def test_coleta_vazia_de_palavra_que_ja_rendeu_fica_fora_da_poda(db_session):
    # bloqueio silencioso da Meta: lista vazia sem aviso, em palavras que sempre trouxeram anúncio
    s = db_session
    kw = mk_sens(s, "tadalafila", "BR", "desempenho_masculino")
    s.commit()
    keywords.apply_tally(s, kw, 1, 50, 1, AGORA, now=AGORA)
    marcado = kw.next_run_at
    for i in (2, 3, 4):
        keywords.apply_tally(s, kw, i, 0, 0, AGORA, now=AGORA)
    assert kw.auto_paused_at is None and kw.zero_runs == 0 and kw.next_run_at == marcado
    historico = scheduler.get_setting(s, keywords.HISTORY_KEY)
    assert historico[str(kw.id)] == [[1, 50, 1]]
    # palavra que nunca trouxe anúncio continua sendo podada
    nada = mk_sens(s, "tadalafil", "US", "desempenho_masculino")
    s.commit()
    for i in (5, 6, 7):
        keywords.apply_tally(s, nada, i, 0, 0, AGORA, now=AGORA)
    assert nada.auto_paused_at == AGORA


def _criativo(s, n: int) -> Creative:
    pg = s.execute(select(Page).where(Page.page_id == "pg-sens")).scalar_one_or_none()
    if pg is None:
        pg = Page(page_id="pg-sens", name="Página sensível")
        s.add(pg)
        s.flush()
    c = Creative(creative_key=f"ck-sens-{n}", page_id=pg.id, display_format="IMAGE",
                 destination="landing", is_active=True, qualified=False, countries=["BR"])
    s.add(c)
    s.flush()
    return c


def test_contagem_espera_a_classificacao(db_session):
    s = db_session
    kw = mk_sens(s, "tadalafila", "BR", "desempenho_masculino")
    c1, c2 = _criativo(s, 1), _criativo(s, 2)
    s.add(CreativeSensitive(creative_id=c1.id, status="sensivel",
                            primary_niche="desempenho_masculino"))
    s.add(CreativeSensitive(creative_id=c2.id, status="fora"))
    run = CollectRun(kind="keyword", keyword_id=kw.id, country="BR", started_at=AGORA,
                     status="ok", ads_seen=5)
    s.add(run)
    classif = queue.enqueue(s, "compute", keywords.CLASSIFY_KIND, {"creative_ids": [c1.id]},
                            dedupe_key="teste-classif")
    s.commit()
    desde = s.execute(select(func.now())).scalar_one()
    payload = {
        "keyword_id": kw.id, "run_id": run.id, "seen": 5,
        "creatives": {str(c1.id): 3, str(c2.id): 2},
        "enqueued_at": desde.isoformat(), "waits": 0,
    }

    # classificação ainda na fila: reenfileira e não conta
    keywords.sensitive_keyword_tally(s, payload)
    nova = jobs(s, keywords.TALLY_KIND)
    assert len(nova) == 1 and nova[0].payload["waits"] == 1
    assert nova[0].dedupe_key == f"sens_tally:{run.id}:1"
    s.refresh(kw)
    assert kw.ads_sensitive_total == 0 and kw.recent_yield is None

    # classificação terminou: conta só os anúncios dos criativos sensíveis
    classif = s.get(Job, classif.id)
    classif.status = "done"
    s.commit()
    keywords.sensitive_keyword_tally(s, payload)
    s.refresh(kw)
    assert kw.ads_sensitive_total == 3 and kw.recent_yield == 0.6
    assert kw.interval_h == 48 and kw.next_run_at == AGORA + timedelta(hours=48)


def test_contagem_desiste_de_esperar_depois_do_limite(db_session):
    s = db_session
    kw = mk_sens(s, "tadalafila", "BR", "desempenho_masculino")
    c1 = _criativo(s, 1)
    s.add(CreativeSensitive(creative_id=c1.id, status="sensivel"))
    queue.enqueue(s, "compute", keywords.CLASSIFY_KIND, {}, dedupe_key="teste-classif")
    s.commit()
    desde = s.execute(select(func.now())).scalar_one()
    keywords.sensitive_keyword_tally(s, {
        "keyword_id": kw.id, "run_id": 77, "seen": 4, "creatives": {str(c1.id): 4},
        "enqueued_at": desde.isoformat(), "waits": keywords.TALLY_MAX_WAITS,
    })
    s.refresh(kw)
    assert jobs(s, keywords.TALLY_KIND) == []
    assert kw.ads_sensitive_total == 4 and kw.recent_yield == 1.0


# --------------------------------------------------------------------------- tarefa de coleta


class _Gravador:
    """Coletor falso que guarda os argumentos de cada chamada."""

    def __init__(self, ads: list[dict]):
        self.ads = ads
        self.chamadas: list[tuple] = []

    def collect_keyword(self, term, country, max_ads, **kw):
        self.chamadas.append((term, country, max_ads, kw))
        return CollectResult(ads=list(self.ads), complete=True)


@pytest.fixture
def coletor(monkeypatch):
    monkeypatch.setattr(settings, "collector", "fixture")  # sem pausa entre coletas
    monkeypatch.setattr(base.settings, "collector", "fixture")
    monkeypatch.setattr(tasks, "_now", lambda: AGORA)
    raws = list(iter_fixture(FIXTURES / "ads-br-501.jsonl"))[:30]
    gravador = _Gravador(raws)
    monkeypatch.setattr(tasks, "get_collector", lambda: gravador)
    return gravador


def test_coleta_sensivel_usa_frase_exata_e_pede_a_contagem(db_session, coletor):
    s = db_session
    kw = mk_sens(s, "ozempic natural", "BR", "emagrecimento", exact_phrase=True, max_ads=500)
    s.commit()

    tasks.collect_keyword(s, {"keyword_id": kw.id, "max_ads": 80})
    assert coletor.chamadas == [("ozempic natural", "BR", 80, {"exact_phrase": True})]
    run = s.execute(select(CollectRun)).scalar_one()
    contagem = jobs(s, keywords.TALLY_KIND)
    assert len(contagem) == 1
    job = contagem[0]
    assert job.queue == "ops" and job.priority == keywords.PRIORITY_SENSITIVE_TALLY
    assert job.payload["keyword_id"] == kw.id and job.payload["run_id"] == run.id
    assert job.payload["seen"] == run.ads_seen == 30
    assert sum(job.payload["creatives"].values()) == 30
    assert job.run_after - job.created_at == keywords.TALLY_DELAY


def test_coleta_geral_nao_passa_frase_exata_nem_conta(db_session, coletor):
    s = db_session
    kw = mk_kw(s, "frete grátis", "BR", max_ads=500)
    s.commit()
    tasks.collect_keyword(s, {"keyword_id": kw.id})
    assert coletor.chamadas == [("frete grátis", "BR", 500, {})]
    assert jobs(s, keywords.TALLY_KIND) == []


def test_coleta_sensivel_sem_anuncios_conta_zero(db_session, coletor):
    s = db_session
    coletor.ads = []
    kw = mk_sens(s, "tadalafila", "BR", "desempenho_masculino")
    s.commit()
    tasks.collect_keyword(s, {"keyword_id": kw.id})
    s.refresh(kw)
    assert jobs(s, keywords.TALLY_KIND) == []
    assert kw.zero_runs == 1 and kw.last_run_at == AGORA


# --------------------------------------------------------------------------- agendador


def test_piso_sensivel_br_e_us_por_nicho(db_session):
    s = db_session
    depois = AGORA + timedelta(days=3)  # nenhuma vence hoje: só o piso enfileira
    mk_sens(s, "br emagrecer 1", "BR", "emagrecimento", next_run_at=depois)
    mk_sens(s, "br emagrecer 2", "BR", "emagrecimento", next_run_at=depois + timedelta(hours=1))
    mk_sens(s, "br calvicie", "BR", "calvicie", next_run_at=depois)
    mk_sens(s, "br desempenho", "BR", "desempenho_masculino", next_run_at=depois)
    mk_sens(s, "us weight", "US", "emagrecimento", next_run_at=depois)
    mk_sens(s, "br prostata", "BR", "prostata", next_run_at=depois)  # nicho comum: sem piso
    s.commit()

    r = scheduler.tick(s, AGORA)
    s.commit()
    tarefas = jobs(s)
    assert r.keywords == len(tarefas) == 4
    nichos = Counter(
        (s.get(Keyword, j.payload["keyword_id"]).country,
         s.get(Keyword, j.payload["keyword_id"]).sens_niche)
        for j in tarefas
    )
    assert nichos == {
        ("BR", "emagrecimento"): 1, ("BR", "calvicie"): 1, ("BR", "desempenho_masculino"): 1,
        ("US", "emagrecimento"): 1,
    }
    for j in tarefas:
        assert j.priority == scheduler.PRIORITY_KEYWORD_FLOOR
        assert j.payload["max_ads"] == 80
    # a palavra que vence primeiro é a escolhida
    escolhida = {s.get(Keyword, j.payload["keyword_id"]).term for j in tarefas}
    assert "br emagrecer 1" in escolhida

    # com as tarefas na fila, o piso não se repete
    assert scheduler.tick(s, AGORA + timedelta(minutes=5)).keywords == 0


def test_piso_dos_outros_paises_gira_o_nicho_por_dia(db_session):
    s = db_session
    for nicho in PRIO:
        mk_sens(s, f"mx {nicho}", "MX", nicho, next_run_at=AGORA + timedelta(days=5))
    s.commit()
    cfg = scheduler.get_sensitive_config(s)
    idx = cfg["countries"].index("MX")

    escolhidos = []
    for d in range(3):
        quando = AGORA + timedelta(days=d)
        scheduler.tick(s, quando)
        s.commit()
        tarefas = jobs(s)
        assert len(tarefas) == 1
        escolhidos.append(s.get(Keyword, tarefas[0].payload["keyword_id"]).sens_niche)
        dia = scheduler.local_day(quando).toordinal()
        assert escolhidos[-1] == PRIO[(dia + idx) % len(PRIO)]
        s.execute(delete(Job))
        s.commit()
    assert len(set(escolhidos)) == 3


def test_palavra_manual_com_nicho_sensivel_fica_na_coleta_geral(db_session):
    s = db_session
    kw = mk_kw(s, "chá seca barriga", "BR", sens_niche="emagrecimento", niche="saude",
               max_ads=500)
    s.commit()
    plano = scheduler.sensitive_plan(s, AGORA)
    assert sum(plano.demand.values()) == 0 and plano.floor == []

    scheduler.tick(s, AGORA)
    s.commit()
    (job,) = jobs(s)
    assert job.payload == {"keyword_id": kw.id}  # sem teto do piso sensível
    assert scheduler._queued_keywords(s) == [scheduler.QueuedCollect("BR", 500, False, None)]


def test_coleta_sensivel_desligada_deixa_as_sensiveis_esperando(db_session):
    s = db_session
    sens = mk_sens(s, "tadalafila", "BR", "desempenho_masculino")
    geral = mk_kw(s, "frete grátis", "BR", max_ads=500)
    sens_cfg(s, enabled=False)
    s.commit()
    assert scheduler.sensitive_budgets(s) == dict.fromkeys(GROUPS, 0)
    scheduler.tick(s, AGORA)
    s.commit()
    assert [j.payload["keyword_id"] for j in jobs(s)] == [geral.id]
    s.refresh(sens)
    assert sens.next_run_at is None


def test_fatias_sensiveis_com_o_orcamento_padrao(db_session):
    fatias = scheduler.sensitive_budgets(db_session)
    # plano v7: foco em EUA e França (a França está no grupo `europe`)
    assert fatias == {"br": 1312, "us": 1837, "latam": 525, "europe": 1312, "others": 262}
    assert sum(fatias.values()) == 5248  # 5 250 com o arredondamento de cada grupo


def test_pais_em_foco_recebe_tres_coletas_para_cada_uma_dos_outros(db_session, monkeypatch):
    """Plano v7: dentro da fatia do grupo, a França (em foco) passa na frente da Alemanha."""
    s = db_session
    for i in range(9):
        mk_sens(s, f"mot clé {i}", "FR", "pele")
        mk_sens(s, f"stichwort {i}", "DE", "pele")
    # sem piso, só a fatia da Europa: 800 anúncios = 8 coletas de 100
    sens_cfg(
        s, daily_share_pct=100, floor_by_niche_countries=[], floor_rotating=False,
        market_weights={"br": 0, "us": 0, "latam": 0, "europe": 100, "others": 0},
        focus_countries=["FR"],
    )
    scheduler.set_setting(s, scheduler.SENSITIVE_COUNTRIES_KEY, ["FR", "DE"])
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 800)
    s.commit()
    scheduler.tick(s, AGORA)
    s.commit()
    ids = [j.payload["keyword_id"] for j in jobs(s)]
    paises = [s.get(Keyword, i).country for i in ids]
    assert paises.count("FR") == 6
    assert paises.count("DE") == 2


def _simula_dia(s, inicio: datetime) -> list[tuple[Keyword, int, Job]]:
    """Um tick por hora; cada tarefa enfileirada "roda" na hora (coleta com o seu custo)."""
    feitas: list[tuple[Keyword, int, Job]] = []
    for h in range(24):
        agora = inicio + timedelta(hours=h)
        scheduler.tick(s, agora)
        s.flush()
        for job in s.execute(
            select(Job).where(Job.kind == "collect_keyword", Job.status == "pending")
        ).scalars().all():
            kw = s.get(Keyword, job.payload["keyword_id"])
            custo = scheduler.job_max_ads(kw.max_ads, job.payload.get("max_ads"))
            s.add(CollectRun(kind="keyword", keyword_id=kw.id, country=kw.country,
                             started_at=agora, finished_at=agora, status="ok", complete=True,
                             ads_seen=custo))
            kw.last_run_at = agora
            job.status = "done"
            job.finished_at = agora
            feitas.append((kw, custo, job))
        s.commit()
    return feitas


def test_simulacao_de_um_dia_com_15_mil_anuncios(db_session):
    """15 países, 3 nichos prioritários: a fatia sensível (35%) é cumprida mesmo com as
    palavras sensíveis vencendo só à tarde, e o total do dia fica no orçamento."""
    s = db_session
    inicio = datetime(2026, 10, 5, 3, 0, tzinfo=UTC)  # 00:00 em São Paulo
    i = 0
    for pais in TODOS:
        for nicho in PRIO:
            # BR, US e FR têm palavras para mais que a sua fatia; os outros, 4 por nicho
            for n in range(8 if pais in ("BR", "US", "FR") else 4):
                mk_sens(s, f"{nicho} {pais} {n}", pais, nicho,
                        next_run_at=inicio + timedelta(hours=12 + i % 10))
                i += 1
        for n in range(8):
            mk_kw(s, f"geral {pais} {n}", pais, max_ads=500, interval_h=24)
    s.commit()

    feitas = _simula_dia(s, inicio)
    fim = inicio + timedelta(hours=23, minutes=59)
    fatias = scheduler.sensitive_budgets(s)
    uso_sens = scheduler.market_usage_today(s, fim, sensitive=True)
    uso_geral = scheduler.market_usage_today(s, fim, sensitive=False)
    total = scheduler.ads_seen_today(s, fim)
    print(f"\nsensível por grupo: {uso_sens} (fatias {fatias})")
    print(f"geral por grupo: {uso_geral}; total do dia: {total}")

    # cada grupo pode estourar a sua fatia sensível em um max_ads (100): 5 grupos
    assert total <= 15000 + 500
    assert total >= 15000 - 500
    for g in GROUPS:  # cada grupo usa a sua fatia sensível (estouro máximo de um max_ads)
        assert fatias[g] - 100 <= uso_sens[g] <= fatias[g] + 100, g

    # piso: todo país teve coleta sensível; BR, US e FR, uma por nicho prioritário
    sensiveis = [(kw, job) for kw, _, job in feitas if kw.source == "dicionario"]
    assert {kw.country for kw, _ in sensiveis} == set(TODOS)
    for pais in ("BR", "US", "FR"):
        assert {kw.sens_niche for kw, _ in sensiveis if kw.country == pais} == set(PRIO)
    pisos = [job for _, job in sensiveis if job.priority == scheduler.PRIORITY_KEYWORD_FLOOR]
    assert len(pisos) == 3 * 3 + 12 and all(j.payload["max_ads"] == 80 for j in pisos)
    # e todo país teve também a sua coleta geral
    assert {kw.country for kw, _, _ in feitas if kw.source == "manual"} == set(TODOS)
    # nenhuma palavra rodou duas vezes
    assert len({kw.id for kw, _, _ in feitas}) == len(feitas)
    por_grupo = Counter(group_of(kw.country) for kw, _ in sensiveis)
    assert set(por_grupo) == set(GROUPS)


def test_sync_diario_so_com_lexico_e_coleta_ligada(db_session):
    s = db_session
    scheduler.run_daily_tasks(s, AGORA)
    s.commit()
    assert jobs(s, keywords.SYNC_KIND) == []

    mk_term(s, "tadalafila")
    s.commit()
    scheduler.run_daily_tasks(s, AGORA + timedelta(days=1))
    s.commit()
    (job,) = jobs(s, keywords.SYNC_KIND)
    assert job.queue == "ops"

    s.execute(delete(Job))
    sens_cfg(s, enabled=False)
    s.commit()
    scheduler.run_daily_tasks(s, AGORA + timedelta(days=2))
    s.commit()
    assert jobs(s, keywords.SYNC_KIND) == []


# --------------------------------------------------------------------------- bola de neve


def _pagina(s, n: int, tracking: str = "none", **kw) -> Page:
    p = Page(page_id=f"pg{n}", name=f"Página {n}", tracking=tracking, **kw)
    s.add(p)
    s.flush()
    return p


def test_bola_de_neve_sensivel_teto_proprio_e_troca(db_session):
    s = db_session
    sens_cfg(s, max_auto_pages=2)
    p1 = _pagina(s, 1, sens_ads=5)
    p2 = _pagina(s, 2, sens_ads=4)
    p3 = _pagina(s, 3, sens_ads=2)  # abaixo do mínimo (3)
    funil = _pagina(s, 4, tracking="auto")
    s.commit()

    ids = [p1.id, p2.id, p3.id, funil.id]
    assert snowball.promote_sensitive_pages(s, ids, AGORA) == 2
    for p in (p1, p2):
        assert (p.tracking, p.sens_promoted_at, p.collect_interval_h, p.next_collect_at) == (
            "auto", AGORA, 48, AGORA,
        )
    assert p3.tracking == "none" and funil.sens_promoted_at is None

    # teto cheio: entra a de mais anúncios sensíveis, sai a de menos
    p5 = _pagina(s, 5, sens_ads=10)
    assert snowball.promote_sensitive_pages(s, [p5.id], AGORA) == 1
    assert (p2.tracking, p2.sens_promoted_at, p2.next_collect_at) == ("none", None, None)
    assert p5.tracking == "auto" and p1.tracking == "auto"

    # quem tem menos que a pior promovida não entra
    p6 = _pagina(s, 6, sens_ads=4)
    assert snowball.promote_sensitive_pages(s, [p6.id], AGORA) == 0
    assert p6.tracking == "none"

    # o teto do funil não conta nem troca as páginas sensíveis
    assert snowball._evict_candidate(s).id == funil.id

    sens_cfg(s, enabled=False)
    p7 = _pagina(s, 7, sens_ads=50)
    assert snowball.promote_sensitive_pages(s, [p7.id], AGORA) == 0


def test_paginas_sensiveis_entram_pela_fatia_sensivel(db_session):
    s = db_session
    sensivel = _pagina(s, 1, tracking="auto", sens_ads=8, sens_promoted_at=AGORA,
                       collect_interval_h=48, home_country="BR")
    funil = _pagina(s, 2, tracking="auto", collect_interval_h=24)
    s.commit()
    r = scheduler.tick(s, AGORA)
    s.commit()
    assert r.pages == 2
    paginas = {j.payload["page_id"] for j in jobs(s, "collect_page")}
    assert paginas == {sensivel.id, funil.id}
    # custo da página sensível: ativos × 1,5 entre 50 e 300 (sem anúncios: 50)
    assert scheduler._queued_sensitive_pages(s) == [scheduler.QueuedCollect("BR", 50, True)]


# --------------------------------------------------------------------------- cobertura


def test_matriz_de_cobertura(db_session):
    s = db_session
    desde = AGORA - timedelta(days=1)
    k1 = mk_sens(s, "ozempic natural", "BR", "emagrecimento")
    mk_sens(s, "chá emagrecedor", "BR", "emagrecimento", auto_paused_at=AGORA)
    mk_sens(s, "hair loss", "US", "calvicie", active=False)
    mk_kw(s, "frete grátis", "BR")  # geral: fora da matriz
    s.add_all([
        CollectRun(kind="keyword", keyword_id=k1.id, country="BR", status="ok", ads_seen=50,
                   started_at=desde + timedelta(hours=1)),
        CollectRun(kind="keyword", keyword_id=k1.id, country="BR", status="error",
                   error="falhou", started_at=desde + timedelta(hours=2),
                   finished_at=desde + timedelta(hours=2)),
        CollectRun(kind="keyword", keyword_id=k1.id, country="BR", status="ok", ads_seen=999,
                   started_at=desde - timedelta(hours=1)),  # antes do período
    ])
    c = _criativo(s, 1)
    c.first_seen_at = AGORA
    s.add(CreativeSensitive(creative_id=c.id, status="sensivel", primary_niche="emagrecimento"))
    s.commit()

    celulas = {(x.niche, x.country): x for x in coverage.matrix(s, desde)}
    assert set(celulas) == {("calvicie", "US"), ("emagrecimento", "BR")}
    br = celulas[("emagrecimento", "BR")]
    assert (br.keywords_active, br.keywords_paused, br.runs, br.ads_seen, br.sensitive_new) == (
        1, 1, 2, 50, 1,
    )
    assert br.last_error == "falhou"
    us = celulas[("calvicie", "US")]
    assert (us.keywords_active, us.keywords_paused, us.runs) == (0, 1, 0)
    assert br.as_dict()["last_error_at"] is not None
