"""Tarefas da mineração e do rollup de conceitos (plano v5, N4), no banco."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import func, select

from adspy.jobs import handlers
from adspy.jobs.scheduler import get_setting, local_day
from adspy.lexicon import store
from adspy.lexicon.mine import FEEDBACK, MINERACAO, Suggestion
from adspy.lexicon.mine_tasks import (
    LAST_RUN_KEY,
    MINE_KIND,
    ROLLUP_KIND,
    accept_suggestion,
    in_lexicon,
    reject_suggestion,
    run_mine_lexicon,
    run_rollup_concepts,
    save_suggestions,
)
from adspy.models import (
    ConceptMarket,
    Creative,
    CreativeSensitive,
    LexiconSuggestion,
    LexiconTerm,
    Page,
)
from adspy.seeds.lexicon_sensitive import KIND_WEIGHT

AGORA = datetime(2026, 10, 20, 12, 0, tzinfo=UTC)


def dia(mes: int, d: int) -> datetime:
    """Meio-dia em UTC: o mesmo dia em qualquer fuso do banco."""
    return datetime(2026, mes, d, 12, tzinfo=UTC)

JAMBOLAO = [
    "Chá de jambolão: o segredo da vovó para baixar a glicose.",
    "Descubra como o chá de jambolão ajuda no controle do açúcar no sangue.",
    "Médicos não querem que você saiba do chá de jambolão.",
    "Tomei o chá de jambolão por 30 dias e meus exames mudaram.",
    "O chá de jambolão é antigo, mas pouca gente conhece.",
    "Receita simples de chá de jambolão para diabéticos.",
]

FUNDO = [
    "Tênis de corrida confortável com frete grátis para todo o Brasil.",
    "Kit de panelas antiaderentes com 30% de desconto hoje.",
    "Curso de inglês online com certificado reconhecido.",
    "Mochila impermeável para notebook, várias cores.",
    "Promoção de celulares com parcelamento sem juros.",
]


@pytest.fixture(autouse=True)
def lexico_limpo():
    store.clear_cache()
    yield
    store.clear_cache()


def mk_page(s, n=1, **kw) -> Page:
    kw.setdefault("name", f"Página {n}")
    p = Page(page_id=f"pg{n}", **kw)
    s.add(p)
    s.flush()
    return p


def mk_creative(s, page, n=1, body=None, **kw) -> Creative:
    kw.setdefault("is_active", True)
    kw.setdefault("qualified", True)
    kw.setdefault("display_format", "IMAGE")
    kw.setdefault("destination", "landing")
    kw.setdefault("language", "pt")
    kw.setdefault("countries", ["BR"])
    kw.setdefault("last_seen_at", AGORA - timedelta(days=1))
    c = Creative(creative_key=f"c{page.id}-{n}", page_id=page.id, body_text=body, **kw)
    s.add(c)
    s.flush()
    return c


def mk_linha(s, c, **kw) -> CreativeSensitive:
    kw.setdefault("status", "sensivel")
    linha = CreativeSensitive(creative_id=c.id, **kw)
    s.add(linha)
    s.flush()
    return linha


def mk_termo(s, term, *, niche="sexual", kind="forte", lang="pt", key=None, **kw) -> LexiconTerm:
    t = LexiconTerm(dimension=kw.pop("dimension", "nicho"), niche=niche, key=key, lang=lang,
                    term=term, display=kw.pop("display", term), kind=kind,
                    weight=kw.pop("weight", KIND_WEIGHT[kind]), **kw)
    s.add(t)
    s.flush()
    return t


def mk_sugestao(s, term, **kw) -> LexiconSuggestion:
    kw.setdefault("display", term)
    kw.setdefault("lang", "pt")
    kw.setdefault("niche_guess", "diabetes")
    kw.setdefault("key_guess", "chas")
    kw.setdefault("kind_guess", "medio")
    kw.setdefault("origin", MINERACAO)
    sug = LexiconSuggestion(term=term, **kw)
    s.add(sug)
    s.flush()
    return sug


def cenario_jambolao(s):
    """6 anúncios sensíveis de 3 páginas com "chá de jambolão" e 60 de fundo, em português."""
    mk_termo(s, "vibrador")  # o léxico do banco (sem ele, o estático da semente)
    paginas = [mk_page(s, n) for n in range(1, 4)]
    for i, txt in enumerate(JAMBOLAO):
        c = mk_creative(s, paginas[i % 3], 100 + i, txt)
        mk_linha(s, c, niches=["diabetes"], primary_niche="diabetes", primary_subniche="chas")
    fundo = [mk_page(s, n) for n in range(10, 17)]
    for i in range(60):
        mk_creative(s, fundo[i % 7], 200 + i, FUNDO[i % len(FUNDO)])


def pendentes(s):
    return {x.term: x for x in s.scalars(select(LexiconSuggestion))}


# --------------------------------------------------------------------------- handlers


def test_handlers_registrados():
    handlers.load_all()
    assert MINE_KIND in handlers.HANDLERS
    assert ROLLUP_KIND in handlers.HANDLERS


# --------------------------------------------------------------------------- mineração


def test_mineracao_grava_atualiza_e_respeita_decisao(db_session):
    s = db_session
    cenario_jambolao(s)

    stats = run_mine_lexicon(s, now=AGORA, min_docs=5)
    assert stats["inserted"] >= 1
    assert stats["langs"]["pt"]["sensitive"] == 6
    sug = pendentes(s)["cha de jambolao"]
    assert (sug.status, sug.origin, sug.lang) == ("pendente", MINERACAO, "pt")
    assert (sug.niche_guess, sug.key_guess, sug.support, sug.pages) == ("diabetes", "chas", 6, 3)
    assert sug.display == "chá de jambolão"
    assert sug.countries == ["BR"]
    assert len(sug.examples) >= 1
    assert get_setting(s, LAST_RUN_KEY) == local_day(AGORA).isoformat()

    # de novo: nada duplica, a pendente é atualizada
    total = s.scalar(select(func.count()).select_from(LexiconSuggestion))
    stats = run_mine_lexicon(s, now=AGORA, min_docs=5)
    assert stats["inserted"] == 0 and stats["updated"] >= 1
    assert s.scalar(select(func.count()).select_from(LexiconSuggestion)) == total

    # recusada não volta a ser pendente
    reject_suggestion(s, sug.id)
    stats = run_mine_lexicon(s, now=AGORA, min_docs=5)
    assert stats["decided"] >= 1
    s.refresh(sug)
    assert sug.status == "recusada"


def test_idioma_com_poucos_anuncios_nao_e_minerado(db_session):
    s = db_session
    cenario_jambolao(s)
    stats = run_mine_lexicon(s, now=AGORA)  # mínimo padrão: 20 anúncios
    assert stats["langs"]["pt"]["skipped"]
    assert s.scalar(select(func.count()).select_from(LexiconSuggestion)) == 0


def test_anuncio_antigo_ou_corrigido_nao_entra(db_session):
    s = db_session
    cenario_jambolao(s)
    for c in s.scalars(select(Creative).where(Creative.body_text.in_(JAMBOLAO[:2]))):
        c.last_seen_at = AGORA - timedelta(days=45)
    s.flush()
    stats = run_mine_lexicon(s, now=AGORA, min_docs=1)
    assert stats["langs"]["pt"]["sensitive"] == 4
    c3 = s.scalars(select(Creative).where(Creative.body_text == JAMBOLAO[2])).one()
    s.get(CreativeSensitive, c3.id).user_verdict = "nao_sensivel"
    s.flush()
    stats = run_mine_lexicon(s, now=AGORA, min_docs=1)
    assert stats["langs"]["pt"]["sensitive"] == 3


def test_aceitar_grava_no_lexico_e_a_mineracao_nao_sugere_de_novo(db_session):
    s = db_session
    cenario_jambolao(s)
    run_mine_lexicon(s, now=AGORA, min_docs=5)
    sug = pendentes(s)["cha de jambolao"]
    versao = store.get_version(s)

    termo = accept_suggestion(s, sug.id)
    assert (termo.term, termo.display, termo.lang) == ("cha de jambolao", "chá de jambolão", "pt")
    assert (termo.niche, termo.key, termo.kind) == ("diabetes", "chas", sug.kind_guess)
    assert termo.weight == pytest.approx(KIND_WEIGHT[sug.kind_guess])
    assert (termo.source, termo.active, termo.dimension) == ("minerado", True, "nicho")
    assert sug.status == "aceita" and sug.decided_at is not None
    assert store.get_version(s) == versao + 1

    with pytest.raises(ValueError):
        accept_suggestion(s, sug.id)
    with pytest.raises(ValueError):
        reject_suggestion(s, sug.id)

    # o termo agora está no léxico: nada com ele volta como sugestão nova
    store.clear_cache()
    run_mine_lexicon(s, now=AGORA, min_docs=5)
    novas = [x for x in s.scalars(select(LexiconSuggestion)) if x.id != sug.id]
    assert not any("cha de jambolao" in x.term for x in novas)


def test_aceitar_com_correcoes(db_session):
    s = db_session
    sug = mk_sugestao(s, "cha de jambolao", display="chá de jambolão")
    termo = accept_suggestion(s, sug.id, overrides={"kind": "truque", "key": "chas"})
    assert termo.kind == "truque"
    assert termo.weight == pytest.approx(KIND_WEIGHT["truque"])
    assert termo.concept == "diabetes:chas:cha_de_jambolao"

    outra = mk_sugestao(s, "xarope de guaco", kind_guess="forte")
    termo = accept_suggestion(s, outra.id, overrides={"display": "Xarope de Guaco",
                                                      "niche": "respiratorio", "weight": 0.8})
    assert (termo.term, termo.display, termo.niche) == ("xarope de guaco", "Xarope de Guaco",
                                                       "respiratorio")
    assert termo.weight == pytest.approx(0.8)
    assert termo.concept is None


def test_aceitar_com_erro(db_session):
    s = db_session
    sug = mk_sugestao(s, "cha de jambolao")
    with pytest.raises(LookupError):
        accept_suggestion(s, 999_999)
    with pytest.raises(LookupError):
        reject_suggestion(s, 999_999)
    with pytest.raises(ValueError):
        accept_suggestion(s, sug.id, overrides={"source": "semente"})
    with pytest.raises(ValueError):
        accept_suggestion(s, sug.id, overrides={"kind": "inventado"})
    with pytest.raises(ValueError):
        accept_suggestion(s, sug.id, overrides={"niche": None})
    assert sug.status == "pendente"

    # recusar duas vezes não muda nada; aceitar uma recusada vale
    reject_suggestion(s, sug.id)
    primeira = sug.decided_at
    reject_suggestion(s, sug.id)
    assert sug.decided_at == primeira
    accept_suggestion(s, sug.id)
    assert sug.status == "aceita"


def test_rebaixar_desliga_o_termo_e_grava_a_versao_baixa(db_session):
    s = db_session
    forte = mk_termo(s, "vibrador", key="brinquedos")
    sug = mk_sugestao(s, "vibrador", niche_guess="sexual", key_guess="brinquedos",
                      kind_guess="baixo", origin=FEEDBACK)
    termo = accept_suggestion(s, sug.id)
    s.refresh(forte)
    assert forte.active is False
    assert (termo.kind, termo.active, termo.source) == ("baixo", True, "usuario")
    assert termo.weight == pytest.approx(KIND_WEIGHT["baixo"])
    assert termo.key == "brinquedos"
    linhas = [(t.lang, t.niche, t.kind, t.active) for t in s.scalars(select(LexiconTerm))]
    sugestao = Suggestion(term="vibrador", display="vibrador", lang="pt", niche_guess="sexual",
                          key_guess="brinquedos", kind_guess="baixo", origin=FEEDBACK)
    assert in_lexicon(sugestao, linhas)


def test_correcao_nao_sensivel_vira_negativo(db_session):
    s = db_session
    mk_termo(s, "vibrador", key="brinquedos")
    p = mk_page(s, 1, name="Construtora Alfa")
    c = mk_creative(s, p, 1, "Aluguel de vibrador de concreto para sua obra. Peça orçamento.")
    mk_linha(s, c, status="fora", method="manual", user_verdict="nao_sensivel",
             matched=[{"term": "vibrador", "field": "ad", "weight": 1.0, "kind": "forte",
                       "dimension": "nicho", "niche": "sexual", "key": "brinquedos"}])
    stats = run_mine_lexicon(s, now=AGORA)
    assert stats["langs"]["pt"]["feedback_rows"] == 1
    sugs = [x for x in s.scalars(select(LexiconSuggestion)) if x.origin == FEEDBACK]
    negativos = {x.term: x for x in sugs if x.kind_guess == "negativo"}
    assert "vibrador de concreto" in negativos
    assert negativos["vibrador de concreto"].niche_guess == "sexual"
    assert negativos["vibrador de concreto"].examples == [c.id]


def test_tetos_de_gravacao(db_session):
    s = db_session

    def sug(t):
        return Suggestion(term=t, display=t, lang="pt", niche_guess="diabetes", key_guess=None,
                          kind_guess="medio", origin=MINERACAO, support=5, pages=2)

    stats = save_suggestions(s, [sug("aaaa"), sug("bbbb"), sug("cccc")], limit=2)
    assert (stats["inserted"], stats["capped"]) == (2, 1)
    stats = save_suggestions(s, [sug("dddd"), sug("eeee")], max_pending=3)
    assert (stats["inserted"], stats["capped"]) == (1, 1)
    mk_termo(s, "ffff", niche="diabetes", kind="medio", lang="*")
    stats = save_suggestions(s, [sug("ffff")])
    assert stats["known"] == 1 and stats["inserted"] == 0


# --------------------------------------------------------------------------- rollup


def test_rollup_de_conceitos(db_session):
    s = db_session
    p1, p2 = mk_page(s, 1), mk_page(s, 2)
    conceito = "emagrecimento:canetas:sal_azul"
    c1 = mk_creative(s, p1, 1, "a", countries=["BR"], active_ads=3,
                     start_date=date(2026, 9, 1), last_seen_at=dia(10, 19))
    c2 = mk_creative(s, p2, 2, "b", countries=["br", "US"], active_ads=1,
                     start_date=date(2026, 5, 1), last_seen_at=dia(10, 18))
    c3 = mk_creative(s, p1, 3, "c", countries=["US"], is_active=False, active_ads=4,
                     start_date=date(2026, 4, 1), last_seen_at=dia(8, 1))
    for c in (c1, c2, c3):
        mk_linha(s, c, concepts=[conceito], primary_niche="emagrecimento")
    # não entram: duvidoso, corrigido como não sensível, sem país (GLOBAL)
    mk_linha(s, mk_creative(s, p1, 4, "d", countries=["BR"]), status="duvidoso",
             concepts=[conceito])
    mk_linha(s, mk_creative(s, p1, 5, "e", countries=["BR"]), user_verdict="nao_sensivel",
             concepts=[conceito])
    mk_linha(s, mk_creative(s, p1, 6, "f", countries=["GLOBAL"]), concepts=[conceito])
    # nicho do conceito: do léxico; sem léxico e sem prefixo, o nicho principal dos criativos
    mk_termo(s, "pink belly", niche="emagrecimento", kind="truque", concept="pinkbelly")
    mk_linha(s, mk_creative(s, p2, 7, "g", countries=["MX"]), concepts=["pinkbelly"],
             primary_niche="diabetes")
    mk_linha(s, mk_creative(s, p2, 8, "h", countries=["MX"]), concepts=["solto"],
             primary_niche="capilar")

    stats = run_rollup_concepts(s, now=AGORA)
    assert stats == {"rows": 4, "deleted": 0}
    rows = {(r.concept, r.country): r for r in s.scalars(select(ConceptMarket))}
    br = rows[(conceito, "BR")]
    assert (br.ads_active, br.creatives, br.pages) == (4, 2, 2)
    assert (br.first_seen, br.last_seen) == (date(2026, 5, 1), date(2026, 10, 19))
    assert br.niche == "emagrecimento"
    us = rows[(conceito, "US")]
    assert (us.ads_active, us.creatives, us.pages) == (1, 2, 2)
    assert us.first_seen == date(2026, 4, 1)
    assert rows[("pinkbelly", "MX")].niche == "emagrecimento"
    assert rows[("solto", "MX")].niche == "capilar"

    # de novo, sem mudança: mesmo resultado; o que sumiu é apagado
    depois = AGORA + timedelta(days=1)
    assert run_rollup_concepts(s, now=depois) == {"rows": 4, "deleted": 0}
    for c in (c2, c3):
        s.delete(s.get(CreativeSensitive, c.id))
    s.flush()
    stats = run_rollup_concepts(s, now=depois + timedelta(days=1))
    assert stats == {"rows": 3, "deleted": 1}
    s.expire_all()
    restantes = {(r.concept, r.country) for r in s.scalars(select(ConceptMarket))}
    assert (conceito, "US") not in restantes
    assert s.scalar(select(ConceptMarket.ads_active).where(
        ConceptMarket.concept == conceito, ConceptMarket.country == "BR")) == 3
