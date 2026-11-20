"""Mineração do léxico (plano v5, N4): `suggest_terms` e `feedback_suggestions`, sem banco."""

from __future__ import annotations

from adspy.lexicon.match import compile_lexicon
from adspy.lexicon.mine import (
    FEEDBACK,
    MINERACAO,
    PRODUTO,
    MineDoc,
    Suggestion,
    feedback_suggestions,
    suggest_terms,
)
from adspy.lexicon.mine_tasks import in_lexicon

LEXICO = [
    {"term": "mounjaro", "display": "Mounjaro", "dimension": "nicho", "niche": "emagrecimento",
     "key": "canetas", "kind": "forte", "weight": 1.0, "lang": "*"},
    {"term": "vibrador", "display": "vibrador", "dimension": "nicho", "niche": "sexual",
     "key": "brinquedos", "kind": "forte", "weight": 1.0, "lang": "pt"},
]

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


def lexico(extra=()):
    return compile_lexicon([*LEXICO, *extra], version=1)


def sens_docs(textos, *, paginas=3, niche="diabetes", key="chas", **kw):
    return [
        MineDoc(id=i + 1, text=t, page=i % paginas, countries=("BR",), niche=niche, key=key, **kw)
        for i, t in enumerate(textos)
    ]


def fundo_docs(n=60, extra=()):
    docs = [MineDoc(id=1000 + i, text=FUNDO[i % len(FUNDO)], page=900 + i % 7) for i in range(n)]
    for j, t in enumerate(extra):
        docs.append(MineDoc(id=5000 + j, text=t, page=950))
    return docs


def termos(sugs):
    return {s.term: s for s in sugs}


# --------------------------------------------------------------------------- suggest_terms


def test_sugere_termo_tipico_dos_sensiveis():
    sugs = suggest_terms(sens_docs(JAMBOLAO), fundo_docs(), lexico(), lang="pt")
    t = termos(sugs)
    assert "cha de jambolao" in t
    s = t["cha de jambolao"]
    assert isinstance(s, Suggestion)
    assert s.display == "chá de jambolão"
    assert (s.support, s.pages) == (6, 3)
    assert s.lang == "pt"
    assert (s.niche_guess, s.key_guess) == ("diabetes", "chas")
    assert s.origin == MINERACAO
    assert s.lift is not None and s.lift >= 3
    assert s.countries == ["BR"]
    assert 1 <= len(s.examples) <= 5
    # o n-grama menor ("jambolao") fica por conta do maior, que cobre todos os criativos dele
    assert "jambolao" not in t
    assert s.row()["kind_guess"] in ("forte", "medio")


def test_termo_que_o_lexico_ja_pega_nao_e_sugerido():
    lex = lexico([{"term": "jambolao", "dimension": "nicho", "niche": "diabetes",
                   "kind": "forte", "weight": 1.0, "lang": "pt"}])
    t = termos(suggest_terms(sens_docs(JAMBOLAO), fundo_docs(), lex, lang="pt"))
    assert not any("jambolao" in g for g in t)


def test_termo_comum_no_fundo_nao_e_sugerido():
    textos = [f"{t} Frete grátis para todo o Brasil." for t in JAMBOLAO]
    fundo = fundo_docs(extra=["Frete grátis para todo o Brasil."] * 20)
    t = termos(suggest_terms(sens_docs(textos), fundo, lexico(), lang="pt"))
    assert "cha de jambolao" in t
    assert not any("frete" in g or "brasil" in g for g in t)


def test_suporte_baixo_ou_uma_pagina_so_nao_sugere():
    poucos = suggest_terms(sens_docs(JAMBOLAO[:4]), fundo_docs(), lexico(), lang="pt")
    assert not any("jambolao" in s.term for s in poucos)
    uma_pagina = suggest_terms(sens_docs(JAMBOLAO, paginas=1), fundo_docs(), lexico(), lang="pt")
    assert not any("jambolao" in s.term for s in uma_pagina)
    # com o mínimo mais baixo, os 4 criativos bastam
    baixo = suggest_terms(
        sens_docs(JAMBOLAO[:4]), fundo_docs(), lexico(), lang="pt", min_support=3
    )
    assert any("jambolao" in s.term for s in baixo)


def test_sem_fundo_nada_passa_do_lift():
    assert suggest_terms(sens_docs(JAMBOLAO), [], lexico(), lang="pt") == []


def test_marca_e_nome_da_pagina_ficam_de_fora():
    textos = [f"{t} Compre na Shopee com cupom." for t in JAMBOLAO]
    t = termos(suggest_terms(sens_docs(textos), fundo_docs(), lexico(), lang="pt"))
    assert not any("shopee" in g for g in t)

    docs = [
        MineDoc(id=i + 1, text=f"{txt} Vitaflora Naturais entrega rápida.", page=i % 3,
                niche="diabetes", page_name="Vitaflora Naturais")
        for i, txt in enumerate(JAMBOLAO)
    ]
    t = termos(suggest_terms(docs, fundo_docs(), lexico(), lang="pt"))
    assert not any("vitaflora" in g for g in t)


def test_disfarce_e_desfeito_antes_de_contar():
    # o disfarce só é desfeito quando a palavra é do vocabulário do léxico; aqui ela entra por um
    # negativo, que não pega "chá de jambolão"
    lex = lexico([{"term": "jambolao ornamental", "dimension": "nicho", "niche": "diabetes",
                   "kind": "negativo", "weight": -1.0, "lang": "pt"}])
    textos = [t.replace("jambolão", "j.a.m.b.o.l.a.o") for t in JAMBOLAO[:3]]
    textos += JAMBOLAO[3:]
    assert all("j.a.m.b.o.l.a.o" in x for x in textos[:3])
    t = termos(suggest_terms(sens_docs(textos), fundo_docs(), lex, lang="pt"))
    assert "cha de jambolao" in t
    assert t["cha de jambolao"].support == 6


def test_candidato_a_produto_com_maiuscula_nos_titulos():
    textos = [
        "Conheça o Glicoflex, cápsula natural para a glicose.",
        "Eu tomo Glicoflex todo dia de manhã.",
        "O Glicoflex chegou com frete reduzido.",
        "Resultados reais com o Glicoflex em 30 dias.",
        "Peça seu Glicoflex com desconto hoje.",
    ]
    docs = sens_docs(textos, niche="diabetes")
    for i, d in enumerate(docs):
        d.titles = (f"Glicoflex Original {i}",)
    t = termos(suggest_terms(docs, fundo_docs(), lexico(), lang="pt"))
    assert "glicoflex" in t
    s = t["glicoflex"]
    assert (s.kind_guess, s.origin, s.display) == ("produto", PRODUTO, "Glicoflex")
    assert s.pages == 3
    # o n-grama com o nome do produto não vira outra sugestão
    assert not any("glicoflex" in g for g in t if g != "glicoflex")


def test_palavra_comum_capitalizada_no_titulo_nao_e_produto():
    textos = [f"{t} Garanta já o seu." for t in JAMBOLAO]
    docs = sens_docs(textos)
    for d in docs:
        d.titles = ("Natural e Saudável",)
    sugs = suggest_terms(docs, fundo_docs(), lexico(), lang="pt")
    assert not any(s.origin == PRODUTO for s in sugs)


def test_aceita_dicts():
    docs = [
        {"id": d.id, "text": d.text, "page": d.page, "countries": ["BR"], "niche": "diabetes"}
        for d in sens_docs(JAMBOLAO)
    ]
    bg = [{"id": d.id, "text": d.text, "page": d.page} for d in fundo_docs()]
    assert "cha de jambolao" in termos(suggest_terms(docs, bg, lexico(), lang="pt"))


# --------------------------------------------------------------------------- correções


def hit(term, niche="sexual", kind="forte", weight=1.0, field="ad", key="brinquedos"):
    return {"term": term, "field": field, "weight": weight, "kind": kind,
            "dimension": "nicho", "niche": niche, "key": key}


def test_nao_sensivel_vira_negativo_com_contexto():
    rows = [{
        "id": 1, "verdict": "nao_sensivel", "status": "fora",
        "matched": [hit("vibrador")],
        "fields": {"ad": "Vibrador de concreto profissional para obras pesadas."},
        "page": 10, "countries": ["BR"],
    }]
    sugs = feedback_suggestions(rows, lexico(), lang="pt")
    t = termos(sugs)
    assert "vibrador de concreto" in t
    s = t["vibrador de concreto"]
    assert (s.kind_guess, s.niche_guess, s.origin) == ("negativo", "sexual", FEEDBACK)
    assert s.display == "vibrador de concreto"
    assert s.examples == [1]
    # um criativo só, com contexto: não sugere rebaixar
    assert not any(x.kind_guess == "baixo" for x in sugs)


def test_mesmo_culpado_em_dois_criativos_sugere_rebaixar():
    rows = [
        {"id": 1, "verdict": "nao_sensivel", "status": "fora", "matched": [hit("vibrador")],
         "fields": {"ad": "Vibrador de concreto para obras."}, "page": 10},
        {"id": 2, "verdict": "nao_sensivel", "status": "fora", "matched": [hit("vibrador")],
         "fields": {"ad": "Placa vibradora e vibrador de imersão em promoção."}, "page": 11},
    ]
    sugs = feedback_suggestions(rows, lexico(), lang="pt")
    baixo = [s for s in sugs if s.kind_guess == "baixo"]
    assert len(baixo) == 1
    assert (baixo[0].term, baixo[0].niche_guess, baixo[0].lang) == ("vibrador", "sexual", "pt")
    assert baixo[0].support == 2
    negativos = {s.term for s in sugs if s.kind_guess == "negativo"}
    assert {"vibrador de concreto", "vibrador de imersao"} <= negativos


def test_negativo_que_ja_existe_nao_volta():
    lex = lexico([{"term": "vibrador de concreto", "dimension": "nicho", "niche": "sexual",
                   "kind": "negativo", "weight": 1.0, "lang": "pt"}])
    rows = [{"id": 1, "verdict": "nao_sensivel", "status": "fora", "matched": [hit("vibrador")],
             "fields": {"ad": "Vibrador de concreto para obras."}, "page": 10}]
    sugs = feedback_suggestions(rows, lex, lang="pt")
    assert not any(s.term == "vibrador de concreto" for s in sugs)


def test_nicho_errado_so_culpa_os_termos_de_outro_nicho():
    rows = [{
        "id": 3, "verdict": "nicho_errado", "status": "sensivel",
        "primary_niche": "emagrecimento", "primary_subniche": "canetas",
        "matched": [hit("vibrador"), hit("mounjaro", niche="emagrecimento", key="canetas")],
        "fields": {"ad": "Mounjaro com vibrador de massagem incluso."}, "page": 12,
    }]
    sugs = feedback_suggestions(rows, lexico(), lang="pt")
    negativos = [s for s in sugs if s.kind_guess == "negativo"]
    assert negativos and all(s.niche_guess == "sexual" for s in negativos)
    assert any(s.term.startswith("vibrador de massagem") for s in negativos)
    # a regra já põe no nicho certo (mounjaro forte): nada de termo novo
    assert not any(s.kind_guess == "medio" for s in sugs)


def test_sensivel_que_a_regra_nao_pegou_vira_termo_novo():
    rows = [{
        "id": 4, "verdict": "certo", "status": "sensivel",
        "primary_niche": "emagrecimento", "primary_subniche": "gelatina",
        "matched": [], "fields": {"ad": "Gelatina mágica seca barriga em sete dias."},
        "page": 13, "countries": ["BR"],
    }]
    sugs = feedback_suggestions(rows, lexico(), lang="pt")
    novos = [s for s in sugs if s.kind_guess == "medio"]
    assert 1 <= len(novos) <= 3
    assert all(s.niche_guess == "emagrecimento" for s in novos)
    assert all(s.key_guess == "gelatina" and s.origin == FEEDBACK for s in novos)
    # sem palavras repetidas entre as sugestões do mesmo criativo
    palavras = [w for s in novos for w in s.term.split()]
    assert len(palavras) == len(set(palavras))


def test_certo_que_a_regra_ja_pega_nao_sugere_nada():
    rows = [{
        "id": 5, "verdict": "certo", "status": "sensivel",
        "primary_niche": "emagrecimento", "primary_subniche": "canetas",
        "matched": [hit("mounjaro", niche="emagrecimento", key="canetas")],
        "fields": {"ad": "Mounjaro natural que seca barriga."}, "page": 14,
    }]
    assert feedback_suggestions(rows, lexico(), lang="pt") == []


def test_acerto_da_ia_nao_e_culpado():
    rows = [{"id": 6, "verdict": "nao_sensivel", "status": "fora",
             "matched": [hit("vibrador", field="ia")],
             "fields": {"ad": "Vibrador de concreto para obras."}, "page": 10}]
    assert feedback_suggestions(rows, lexico(), lang="pt") == []


# --------------------------------------------------------------------------- já no léxico


def test_in_lexicon():
    novo = Suggestion(term="cha de jambolao", display="chá de jambolão", lang="pt")
    assert not in_lexicon(novo, [])
    assert in_lexicon(novo, [("*", "diabetes", "forte", True)])
    assert in_lexicon(novo, [("pt", "diabetes", "medio", False)])  # desligado pelo usuário
    assert not in_lexicon(novo, [("es", "diabetes", "forte", True)])

    neg = Suggestion(term="vibrador de concreto", display="", lang="pt", niche_guess="sexual",
                     kind_guess="negativo", origin=FEEDBACK)
    assert not in_lexicon(neg, [("pt", "outro", "negativo", True)])
    assert in_lexicon(neg, [("pt", "sexual", "negativo", True)])

    baixo = Suggestion(term="vibrador", display="", lang="pt", niche_guess="sexual",
                       kind_guess="baixo", origin=FEEDBACK)
    assert not in_lexicon(baixo, [("pt", "sexual", "forte", True)])
    assert in_lexicon(baixo, [("pt", "sexual", "baixo", True), ("pt", "sexual", "forte", False)])


# --------------------------------------------------------------------------- ruído do mundo real


def test_campo_de_catalogo_e_narrativa_nao_viram_sugestao():
    textos = [
        f"{{{{product.brand}}}} {t} Minha vizinha disse que tentei de tudo. I didn't know."
        for t in JAMBOLAO
    ]
    t = termos(suggest_terms(sens_docs(textos), fundo_docs(), lexico(), lang="pt"))
    assert "cha de jambolao" in t
    palavras = {w for g in t for w in g.split()}
    assert not palavras & {"product", "brand", "disse", "tentei", "didn"}


def test_palavra_solta_precisa_de_lift_maior():
    # "colheita" sozinha nos 6 sensíveis e em 14 do fundo: lift (61+14)/(14+1) = 5
    textos = [f"{t} Colheita!" for t in JAMBOLAO]
    fundo = fundo_docs(extra=["Colheita!"] * 14)
    t = termos(suggest_terms(sens_docs(textos), fundo, lexico(), lang="pt"))
    assert "cha de jambolao" in t  # expressão: basta lift 3
    assert "colheita" not in t
    t = termos(suggest_terms(sens_docs(textos), fundo, lexico(), lang="pt", min_word_lift=3))
    assert "colheita" in t
    assert t["colheita"].lift == 5.0


def test_palavra_de_dentro_de_um_termo_do_lexico_so_volta_se_for_forte():
    textos = [f"{t} Colheita!" for t in JAMBOLAO]
    nichos = ["diabetes", "diabetes", "sono"] * 2  # 67% num nicho: não chega a forte
    docs = [
        MineDoc(id=i + 1, text=t, page=i % 3, niche=nichos[i]) for i, t in enumerate(textos)
    ]
    expressao = {"term": "colheita de outono", "dimension": "nicho", "niche": "diabetes",
                 "kind": "medio", "weight": 0.6}
    pt, en = lexico([{**expressao, "lang": "pt"}]), lexico([{**expressao, "lang": "en"}])

    assert "colheita" in termos(suggest_terms(docs, fundo_docs(), lexico(), lang="pt"))
    t = termos(suggest_terms(docs, fundo_docs(), pt, lang="pt"))
    assert "colheita" not in t
    assert "cha de jambolao" in t
    # termo de outro idioma não conta
    assert "colheita" in termos(suggest_terms(docs, fundo_docs(), en, lang="pt"))
    # forte (lift alto, um nicho só, 3 páginas) volta mesmo dentro de um termo
    t = termos(suggest_terms(sens_docs(textos), fundo_docs(), pt, lang="pt"))
    assert t["colheita"].kind_guess == "forte"


def test_palavra_espalhada_por_varios_nichos_sai_como_baixo():
    nichos = ["diabetes", "calvicie", "sono"] * 2
    docs = [
        MineDoc(id=i + 1, text=f"{t} Vitalidade!", page=i % 3, niche=nichos[i])
        for i, t in enumerate(JAMBOLAO)
    ]
    t = termos(suggest_terms(docs, fundo_docs(), lexico(), lang="pt"))
    assert t["vitalidade"].kind_guess == "baixo"
    assert "33% em" in t["vitalidade"].reason
    # expressão não vira baixo; a nota cai pela metade e um terço com o nicho incerto
    assert t["cha de jambolao"].kind_guess == "medio"
    puro = termos(suggest_terms(sens_docs(JAMBOLAO), fundo_docs(), lexico(), lang="pt"))
    assert "100% em diabetes" in puro["cha de jambolao"].reason
    razao = t["cha de jambolao"].score / puro["cha de jambolao"].score
    assert abs(razao - (0.5 + 0.5 / 3)) < 1e-9


def test_maiuscula_depois_de_emoji_nao_e_nome_proprio():
    textos = [f"🔥 Novidade: {t}" for t in JAMBOLAO]
    docs = sens_docs(textos)
    for d in docs:
        d.titles = ("Novidade da semana",)
    sugs = suggest_terms(docs, fundo_docs(), lexico(), lang="pt")
    assert not any(s.origin == PRODUTO for s in sugs)
