"""Léxico de nichos sensíveis (plano v5, N0): normalizador, casamento e ligações estáticas.

Nada aqui abre banco: o léxico vem da semente em memória (`adspy.lexicon.static`).
"""

from __future__ import annotations

import time

import pytest
from sqlalchemy.dialects import postgresql

from adspy.lexicon import compile_lexicon, deobfuscate, match_text, normalize_plain, normalize_term
from adspy.lexicon.static import (
    CATEGORY_LEXICON,
    EXCLUDED_TERMS,
    category_terms,
    static_lexicon,
    static_rows,
    subject_terms,
    with_lexicon,
)


@pytest.fixture(scope="module")
def lex():
    return static_lexicon()


def _niche_hits(hits, niche=None):
    return [
        h for h in hits
        if h.dimension == "nicho" and h.kind != "negativo" and (niche is None or h.niche == niche)
    ]


# --------------------------------------------------------------------------- normalizador
def test_normalize_term_sem_acento_minusculo():
    assert normalize_term("Disfunção Erétil") == "disfuncao eretil"
    assert normalize_term("  ÓLEO de Alecrim ") == "oleo de alecrim"
    assert normalize_term("") == ""
    assert normalize_term(None) == ""


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("3magrecer", "emagrecer"),
        ("emagr3cer", "emagrecer"),
        ("em@grecer", "emagrecer"),
        ("imp0tência", "impotencia"),
        ("1mpotencia", "impotencia"),
        ("c4lvície", "calvicie"),
        ("calv1cie", "calvicie"),
        ("e.m.a.g.r.e.c.e.r", "emagrecer"),
        ("e m a g r e c e r", "emagrecer"),
        ("e-m-a-g-r-e-c-e-r", "emagrecer"),
        ("dis-função eré-til", "disfuncao eretil"),
        ("disfun.ção", "disfuncao"),
        ("emаgrecer", "emagrecer"),  # "а" cirílico
        ("рróstata", "prostata"),  # "р" cirílico
        ("ema​grecer", "emagrecer"),  # caractere de largura zero
        ("𝐞𝐦𝐚𝐠𝐫𝐞𝐜𝐞𝐫", "emagrecer"),
        ("ｅｍａｇｒｅｃｅｒ", "emagrecer"),
        ("ⓔⓜⓐⓖⓡⓔⓒⓔⓡ", "emagrecer"),
        ("emagreceeeer", "emagrecer"),
        ("brochaaaar", "brochar"),
        ("ere*ção", "erecao"),
        ("pr0st@ta", "prostata"),
    ],
)
def test_disfarces_obrigatorios_do_dicionario(lex, entrada, esperado):
    """Dicionário §10: cada disfarce volta à palavra do léxico e marca disfarce."""
    texto, disfarce = deobfuscate(entrada, lex.vocab)
    assert texto == esperado
    assert disfarce is True


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("50+", "50+"),
        ("3 potes", "3 potes"),
        ("kit 2x1", "kit 2x1"),
        ("R$ 197", "r 197"),
        ("COVID-19", "covid 19"),
        ("a e i o u", "a e i o u"),
        ("vendedor", "vendedor"),
        ("editora", "editora"),
    ],
)
def test_numeros_e_letras_soltas_ficam_intactos(lex, entrada, esperado):
    texto, disfarce = deobfuscate(entrada, lex.vocab)
    assert texto == esperado
    assert disfarce is False


def test_normalize_plain_nao_desfaz_disfarce():
    assert normalize_plain("3magrecer JÁ") == "3magrecer ja"
    assert normalize_plain("") == ""


def test_texto_sem_disfarce_nao_marca(lex):
    assert deobfuscate("Emagrecer com saúde em 30 dias", lex.vocab) == (
        "emagrecer com saude em 30 dias",
        False,
    )


# --------------------------------------------------------------------------- casamento
def test_palavra_inteira(lex):
    """"dor" não casa "vendedor"; "ed" não casa "editora"."""
    for texto in ("vendedor de carros", "editora de livros", "need pills"):
        hits, _ = match_text(texto, lex, lang="pt")
        assert not _niche_hits(hits), texto


def test_acerto_com_disfarce_marca_via_deobfuscation(lex):
    hits, disfarce = match_text("D1sfunç@o erét1l nunca mais", lex, lang="pt")
    assert disfarce is True
    alvo = [h for h in _niche_hits(hits, "desempenho_masculino") if h.term == "disfuncao eretil"]
    assert alvo and alvo[0].via_deobfuscation is True

    hits, disfarce = match_text("Disfunção erétil nunca mais", lex, lang="pt")
    assert disfarce is False
    alvo = [h for h in _niche_hits(hits, "desempenho_masculino") if h.term == "disfuncao eretil"]
    assert alvo and alvo[0].via_deobfuscation is False
    assert alvo[0].key == "disfuncao_eretil" and alvo[0].kind == "forte"


def test_guarda_de_termo_curto(lex):
    # sem idioma: só casa escrito como no léxico (maiúsculas)
    hits, _ = match_text("Cure your ED today", lex)
    assert any(h.term == "ed" for h in hits)
    hits, _ = match_text("I was ed by the news", lex)
    assert not any(h.term == "ed" for h in hits)
    # idioma igual ao do termo: passa mesmo minúsculo; idioma diferente: nunca
    hits, _ = match_text("cure your ed fast", lex, lang="en")
    assert any(h.term == "ed" for h in hits)
    hits, _ = match_text("Cure your ED today", lex, lang="pt")
    assert not any(h.term == "ed" for h in hits)
    # "low T" casa; "slow transmission" não
    hits, _ = match_text("Low T? Boost testosterone naturally", lex, lang="en")
    assert any(h.term == "low t" for h in hits)
    hits, _ = match_text("slow transmission fix", lex, lang="en")
    assert not _niche_hits(hits)
    # nome de programa de TV só casa em maiúsculas ("today only" é oferta, não notícia falsa)
    hits, _ = match_text("today only 50% off", lex)
    assert not any(h.dimension == "risco" and h.term == "today" for h in hits)
    hits, _ = match_text("As seen on TODAY", lex)
    assert any(h.dimension == "risco" and h.term == "today" for h in hits)


def test_termo_contido_em_termo_maior_cede(lex):
    hits, _ = match_text("Mounjaro natural: gelatina que emagrece", lex, lang="pt")
    termos = {h.term for h in _niche_hits(hits, "emagrecimento")}
    assert "mounjaro natural" in termos
    assert "mounjaro" not in termos  # coberto pelo termo maior do mesmo nicho
    # a dimensão risco é independente
    assert any(h.dimension == "risco" and h.term == "mounjaro" for h in hits)


def test_negativo_cobre_termo_do_nicho(lex):
    hits, _ = match_text("Aluguel de vibrador de concreto para obra", lex, lang="pt")
    assert not _niche_hits(hits, "produtos_eroticos")
    assert any(h.kind == "negativo" and h.niche == "produtos_eroticos" for h in hits)


def test_prefixo_cede_a_palavra_exata(lex):
    hits, _ = match_text("quero emagrecer logo", lex, lang="pt")
    termos = [h.term for h in _niche_hits(hits, "emagrecimento")]
    assert "emagrecer" in termos and "emagrec" not in termos
    hits, _ = match_text("o segredo emagrecedor", lex, lang="pt")
    assert "emagrec" in [h.term for h in _niche_hits(hits, "emagrecimento")]


def test_mesmo_termo_em_varios_idiomas_vira_um_acerto(lex):
    hits, _ = match_text("la sal azul para hombres", lex, lang="es")
    sal = [h for h in hits if h.term == "sal azul" and h.dimension == "nicho"]
    assert len(sal) == 1 and sal[0].lang == "es" and sal[0].concept == "sal_azul"
    # "sal azul" dentro de "truque do sal azul" cede ao termo maior
    hits, _ = match_text("o truque do sal azul", lex, lang="pt")
    termos = {h.term for h in _niche_hits(hits, "desempenho_masculino")}
    assert "truque do sal azul" in termos and "sal azul" not in termos


def test_emoji_so_soma_peso_baixo(lex):
    hits, _ = match_text("🍆💦", lex)
    assert hits and all(h.kind == "emoji" and h.weight <= 0.3 for h in hits)
    assert {h.niche for h in hits} >= {"desempenho_masculino", "produtos_eroticos"}


def test_dimensoes_gerais(lex):
    hits, _ = match_text("Kit 3 potes com frete grátis, chama no zap", lex, lang="pt")
    pares = {(h.dimension, h.key) for h in hits}
    assert ("oferta", "frete_gratis") in pares
    assert ("funil", "whatsapp") in pares


def test_linha_inativa_fica_de_fora():
    lex = compile_lexicon(
        [
            {"dimension": "nicho", "niche": "x", "lang": "pt", "term": "palavra rara",
             "kind": "forte", "weight": 1.0, "active": False},
            {"dimension": "nicho", "niche": "x", "lang": "pt", "term": "outra rara",
             "kind": "forte", "weight": 1.0},
        ]
    )
    hits, _ = match_text("palavra rara e outra rara", lex, lang="pt")
    assert [h.term for h in hits] == ["outra rara"]
    assert len(lex.terms_for("x")) == 1


def test_desempenho_do_casamento(lex):
    textos = [
        "Acabe com a disfunção erétil em 7 dias, pague na entrega",
        "e.m.a.g.r.e.c.e.r rápido com o truque do sal rosa",
        "Ozempic de pobre que o Drauzio Varella indicou",
        "Kit 3 potes + frete grátis, chama no zap",
        "Promoção de tênis esportivo, compre 2 leve 3",
        "Curso de inglês online com certificado",
    ] * 500
    t0 = time.perf_counter()
    for t in textos:
        match_text(t, lex)
    dt = time.perf_counter() - t0
    # meta do plano: classificar 10 mil textos/min com folga; aqui 3 mil em menos de 3 s
    assert dt < 3.0, f"{len(textos)} textos em {dt:.2f}s"


# --------------------------------------------------------------------------- semente
def test_semente_consistente():
    from adspy.seeds.lexicon_sensitive import DIMENSIONS, KIND_WEIGHT

    rows = static_rows()
    assert len(rows) > 2000
    chaves = [(r["dimension"], r["niche"] or "", r["lang"], r["term"], r["kind"]) for r in rows]
    assert len(chaves) == len(set(chaves))
    for r in rows:
        assert r["term"] == normalize_term(r["term"]) or r["kind"] == "emoji", r
        assert r["dimension"] in DIMENSIONS
        assert (r["niche"] is None) == (r["dimension"] != "nicho"), r
        assert r["lang"] in {"pt", "es", "en", "it", "fr", "de", "*"}
        assert r["weight"] == pytest.approx(KIND_WEIGHT[r["kind"]])
        assert r["source"] == "semente"
    coleta = {r["lang"] for r in rows if r["collect"]}
    assert coleta >= {"pt", "es", "en", "it", "fr", "de"}


# --------------------------------------------------------------------------- filtros antigos
def test_subject_terms_soma_o_lexico_ligado():
    from adspy.seeds.data import ADULT_NICHES, HEALTH_NICHES, NICHES

    sem_ligacao = {"terms": ["abc"]}
    assert subject_terms(sem_ligacao) == ["abc"]

    spec = ADULT_NICHES["impotencia"]
    termos = subject_terms(spec)
    assert termos[: len(spec["terms"])] == list(dict.fromkeys(spec["terms"]))
    assert "disfunção erétil" in termos and "disfuncao eretil" in termos
    assert len(termos) == len(set(termos))
    extras = set(termos) - set(spec["terms"])
    assert extras
    for t in extras:
        palavras = t.split()
        assert len(t) >= 5 and len(palavras[0]) > 2 and len(palavras[-1]) > 2, t
        assert normalize_term(t) not in EXCLUDED_TERMS, t

    for d in (ADULT_NICHES, HEALTH_NICHES):
        for chave, s in d.items():
            assert "lexicon" in s, chave
            assert len(subject_terms(s)) >= len(s["terms"])
    assert NICHES["impotencia"]["lexicon"] == ADULT_NICHES["impotencia"]["lexicon"]


def test_filtro_do_nicho_adulto_inclui_termos_do_lexico():
    from adspy.api.routes._creative_filters import adult_niche_condition, health_niche_condition

    sql = str(
        adult_niche_condition(["impotencia"]).compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )
    )
    assert "%brochar%" in sql or "%disfuncao eretil%" in sql
    sql = str(
        health_niche_condition(["emagrecer"]).compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )
    )
    assert "%caneta emagrecedora%" in sql


# --------------------------------------------------------------------------- taxonomia
def test_category_terms():
    ct = category_terms()
    assert set(ct) == set(CATEGORY_LEXICON)
    assert "disfuncao eretil" in ct["desempenho_masculino"]["strong"]
    assert "caneta emagrecedora" in ct["emagrecimento"]["strong"]
    for categoria, termos in ct.items():
        assert not set(termos["strong"]) & set(termos["medium"]), categoria
        for t in termos["strong"] + termos["medium"]:
            assert t.rstrip("*") not in EXCLUDED_TERMS, (categoria, t)
        for t in termos["medium"]:
            assert len(t.split()) >= 2, (categoria, t)


def test_with_lexicon_nao_mexe_no_original():
    from adspy.taxonomy import CATEGORIES

    original = list(CATEGORIES["emagrecimento"]["strong"])
    nova = with_lexicon("emagrecimento", CATEGORIES["emagrecimento"])
    assert CATEGORIES["emagrecimento"]["strong"] == original
    assert len(nova["strong"]) > len(original)
    assert with_lexicon("pet", CATEGORIES["pet"]) is CATEGORIES["pet"]


@pytest.mark.parametrize(
    ("texto", "categoria"),
    [
        ("Tadalafila manipulada com desconto, ereção firme a noite toda", "desempenho_masculino"),
        ("Minoxidil para barba falhada: resultado em 60 dias", "calvicie"),
        ("Gotas de mounjaro natural, perca medidas sem academia", "emagrecimento"),
        ("Zumbido no ouvido? Esse truque caseiro acaba com o problema", "visao_audicao"),
        ("Glicose alta? Faça isso antes de dormir", "diabetes_glicemia"),
    ],
)
def test_taxonomia_usa_o_lexico(texto, categoria):
    from adspy.taxonomy import classify

    assert classify(texto)["category"] == categoria


# --------------------------------------------------------------------------- nicho 18+ (plano v8)
def _chaves_18(hits):
    return {h.key for h in _niche_hits(hits, "produtos_eroticos")}


@pytest.mark.parametrize(
    ("texto", "lang", "chave"),
    [
        ("New drop: sexy lingerie and babydoll sets, ships discreetly", "en", "lingerie"),
        ("Nouvelle collection de lingerie sexy et porte-jarretelles", "fr", "lingerie"),
        ("Pheromone perfume for men: she will notice you", "en", "cosmetico_sensual"),
        ("Bougie de massage et parfum aux phéromones en coffret", "fr", "cosmetico_sensual"),
        ("Tantric massage course for couples, watch at home", "en", "infoproduto_adulto"),
        ("Le guide pour pimenter son couple avec des jeux coquins", "fr", "infoproduto_adulto"),
        ("Casual dating made simple: singles near you tonight", "en", "relacionamento"),
        ("Rencontre coquine et rencontres sans lendemain ce soir", "fr", "relacionamento"),
    ],
)
def test_18_grupos_novos_en_fr(lex, texto, lang, chave):
    hits, _ = match_text(texto, lex, lang=lang)
    assert chave in _chaves_18(hits)
    assert any(h.kind == "forte" for h in _niche_hits(hits, "produtos_eroticos"))


@pytest.mark.parametrize(
    ("texto", "lang"),
    [
        ("Cadeira odontológica com sugador cirúrgico, peça para o seu consultório", "pt"),
        ("Sugador de saliva descartável para dentista, caixa com 40", "pt"),
        ("Nail designer: sugador de pó para unhas de gel", "pt"),
        ("Kit higiene do bebê com sugador nasal e escova", "pt"),
        ("Vibrador para caçamba basculante 24v, 1500 kgf de impacto", "pt"),
        ("Body infantil de algodão e body bebê manga longa", "pt"),
        ("Peine eléctrico succionador de piojos y liendres", "es"),
        ("Flame retardant spray for fabrics and curtains", "en"),
        ("Radiocarbon dating explained: how carbon dating works", "en"),
        ("Spray retardateur de flamme pour textiles", "fr"),
        ("La datation au carbone 14 expliquée simplement", "fr"),
    ],
)
def test_18_falsos_positivos_nao_marcam(lex, texto, lang):
    hits, _ = match_text(texto, lex, lang=lang)
    fortes = [h for h in _niche_hits(hits, "produtos_eroticos") if h.kind == "forte"]
    assert not fortes, [h.term for h in fortes]


def test_18_sugador_sozinho_e_medio(lex):
    hits, _ = match_text("o sugador chegou", lex, lang="pt")
    assert [h.kind for h in _niche_hits(hits, "produtos_eroticos")] == ["medio"]
    hits, _ = match_text("sugador de clitóris com 10 intensidades", lex, lang="pt")
    termos = {h.term: h.kind for h in _niche_hits(hits, "produtos_eroticos")}
    assert termos == {"sugador de clitoris": "forte"}


def test_18_subnichos_da_semente_estao_na_arvore_da_api():
    from adspy.api.routes._sensitive_query import NICHE_GROUPS

    arvore = next(g["produtos_eroticos"] for g in NICHE_GROUPS.values() if "produtos_eroticos" in g)
    chaves = {
        r["key"] for r in static_rows()
        if r["niche"] == "produtos_eroticos" and r["key"] and r["kind"] != "negativo"
    }
    assert chaves == set(arvore)
    assert set(arvore) >= {
        "brinquedos", "geis_lubrificantes", "lingerie", "cosmetico_sensual",
        "infoproduto_adulto", "relacionamento",
    }


def test_18_coleta_eua_e_franca():
    coleta = {
        (r["key"], r["lang"]) for r in static_rows()
        if r["niche"] == "produtos_eroticos" and r["collect"]
    }
    for chave in ("lingerie", "cosmetico_sensual", "infoproduto_adulto", "relacionamento"):
        for lang in ("en", "fr", "pt", "es"):
            assert (chave, lang) in coleta, (chave, lang)
