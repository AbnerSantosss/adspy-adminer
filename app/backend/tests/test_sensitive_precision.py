"""Precisão da classificação sensível na base real (plano v5, N1b).

A amostra `fixtures/sensitive_real_sample.jsonl` tem 323 criativos da base real, sorteados por
estrato (nicho previsto e status antes do N1b) e rotulados à mão (`expect_niches`: os nichos
aceitos; vazio = não é de nicho sensível). As metas do N1b: precisão de pelo menos 90% em
disfunção/desempenho, calvície e emagrecimento entre os marcados como sensíveis, e 85% no geral.
Os outros testes cobrem as regras que levaram até lá.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest

from adspy.api.routes._sensitive_query import TREE_NICHES
from adspy.lexicon import tasks as st
from adspy.lexicon.classify import (
    DUVIDOSO,
    LEAD_WORDS,
    LONE_CONCEPT_MAX_CHARS,
    PAGE_ONLY_STRONG,
    SENSIVEL,
    _pick,
    ad_text_chars,
    classify_sensitive,
    merged_cfg,
    niche_support,
    page_negative_exempt,
)
from adspy.lexicon.static import static_lexicon
from adspy.seeds import lexicon_sensitive as ls

AMOSTRA = Path(__file__).parent / "fixtures" / "sensitive_real_sample.jsonl"
PRIORITARIOS = ("desempenho_masculino", "calvicie", "emagrecimento")


@pytest.fixture(scope="module")
def lex():
    return static_lexicon()


@pytest.fixture(scope="module")
def cfg():
    return merged_cfg(None)


def classificar(campos, lex, cfg, lang="pt"):
    return classify_sensitive(campos, lex, cfg, lang=lang)


def _classifica_item(k: dict, lex, cfg):
    """O mesmo caminho da tarefa (`adspy.lexicon.tasks`), sem banco."""
    lp = None
    if k["landing"]:
        d = {"first_url": None, "final_url": None, "domain": None, "path_norm": None,
             "title": None, "checkout": None, "info_platform": None, "vsl_player": None,
             "store_platform": None, "text_excerpt": None, "cloaker_suspect": False}
        d.update(k["landing"])
        lp = SimpleNamespace(**d)
        rl = classify_sensitive({"landing": st._join(lp.title, lp.text_excerpt),
                                 "domain": st.domain_text(lp.domain, lp.path_norm) or None},
                                lex, cfg)
        lp.sens_niches = list(rl.niches) if rl.status == SENSIVEL else []
    link_url = ("https://" + k["link_host"] + (k["link_path"] or "")) if k["link_host"] else None
    cr = SimpleNamespace(body_text=k["body_text"], title=k["title"],
                         link_description=k["link_description"], caption=k["caption"],
                         link_url=link_url)
    campos = st.creative_fields(cr, k["page_name"], k["page_categories"], lp, None)
    return classify_sensitive(campos, lex, cfg, lang=k["lang"])


@pytest.fixture(scope="module")
def amostra(lex, cfg):
    itens = [json.loads(x) for x in AMOSTRA.read_text(encoding="utf-8").splitlines() if x]
    return [(k, set(k["expect_niches"]), _classifica_item(k, lex, cfg)) for k in itens]


def _precisao(amostra, nicho: str | None = None) -> tuple[int, int]:
    marcados = [
        (rotulo, res)
        for _k, rotulo, res in amostra
        if res.status == SENSIVEL and (nicho is None or res.primary_niche == nicho)
    ]
    return sum(res.primary_niche in rotulo for rotulo, res in marcados), len(marcados)


def test_amostra_tem_positivos_e_negativos(amostra):
    assert len(amostra) == 323
    positivos = [r for _k, r, _res in amostra if r]
    assert len(positivos) >= 190 and len(amostra) - len(positivos) >= 100


@pytest.mark.parametrize("nicho", PRIORITARIOS)
def test_precisao_dos_nichos_prioritarios_na_base_real(amostra, nicho):
    acertos, marcados = _precisao(amostra, nicho)
    assert marcados >= 15
    assert acertos / marcados >= 0.90


def test_precisao_geral_na_base_real(amostra):
    acertos, marcados = _precisao(amostra)
    assert marcados >= 100
    assert acertos / marcados >= 0.85


def test_cobertura_na_base_real_nao_cai(amostra):
    """Precisão não pode vir de largar tudo: os positivos rotulados seguem achados no nicho certo
    (sensíveis, ou duvidosos que a IA e a revisão resolvem). Medido no N1b: 62% e 83%; depois do
    N2 (plano v6): 80% e 95%."""
    positivos = [(r, res) for _k, r, res in amostra if r]
    sensivel = sum(res.status == SENSIVEL and res.primary_niche in r for r, res in positivos)
    com_duvida = sum(
        res.status in (SENSIVEL, DUVIDOSO) and res.primary_niche in r for r, res in positivos
    )
    assert sensivel / len(positivos) >= 0.76
    assert com_duvida / len(positivos) >= 0.91


def test_falsos_positivos_por_nicho(amostra):
    """Nenhum nicho junta mais de 3 erros entre os sensíveis da amostra."""
    erros = Counter(
        res.primary_niche
        for _k, r, res in amostra
        if res.status == SENSIVEL and res.primary_niche not in r
    )
    assert max(erros.values(), default=0) <= 3, erros


# --------------------------------------------------------------------------- regras do N1b


def test_um_sinal_medio_so_nao_basta_e_dois_distintos_bastam(lex, cfg):
    um = classificar({"ad": "Aprenda a controlar o apetite"}, lex, cfg)
    assert um.status == DUVIDOSO
    dois = classificar({"ad": "Aprenda a controlar o apetite e perder medidas"}, lex, cfg)
    assert dois.status == SENSIVEL and dois.primary_niche == "emagrecimento"


def test_mencao_de_passagem_em_anuncio_longo_fica_duvidosa(lex, cfg):
    curto = "Pós-graduação para personal: módulo de emagrecimento incluso."
    assert classificar({"ad": curto}, lex, cfg).status == SENSIVEL
    longo = ("Pós-graduação em treinamento de força para personal trainers. " * 12) + curto
    assert len(longo) >= LONE_CONCEPT_MAX_CHARS
    res = classificar({"ad": longo}, lex, cfg)
    assert res.status == DUVIDOSO and res.niches == ["emagrecimento"]


def test_pagina_sozinha_atras_de_anuncio_de_outro_assunto(lex, cfg):
    bolo = "Receita de bolo de cenoura fofinho para o café da tarde"
    loja = "Tratamento para disfunção erétil. Volte a ter ereção firme."
    isca = (
        "Disfunção erétil tem solução. Homens com disfunção erétil e impotência sexual estão "
        "recuperando ereções firmes."
    )
    # página que cita o nicho sem sobra, atrás de anúncio com texto próprio: duvidoso
    assert classificar({"ad": bolo, "landing": loja}, lex, cfg).status == DUVIDOSO
    # página com `PAGE_ONLY_STRONG` conceitos fortes: isca, sensível (e `desvio_pagina`)
    res = classificar({"ad": bolo, "landing": isca}, lex, cfg)
    apoio = niche_support(h for h in res.hits if h.field == "landing")
    assert apoio["desempenho_masculino"][0] >= PAGE_ONLY_STRONG
    assert res.status == SENSIVEL and res.primary_niche == "desempenho_masculino"
    # anúncio sem texto próprio: a página decide
    assert classificar({"ad": "Veja", "landing": loja}, lex, cfg).status == SENSIVEL


def test_negativo_so_vale_no_proprio_idioma(lex, cfg):
    """O "auto" (carro) do espanhol não derruba o "auto-renews" de um anúncio em inglês."""
    texto = "Semaglutide weight loss program shipped to your door, auto-renews monthly"
    assert classificar({"ad": texto}, lex, cfg, lang="en").status == SENSIVEL
    em_es = classificar({"ad": texto}, lex, cfg, lang="es")
    assert any(m["kind"] == "negativo" for m in em_es.matched)


def test_nicho_principal_pelo_texto_do_anuncio():
    notas = {"calvicie": 1.0, "desempenho_masculino": 0.9}
    ordem = ["desempenho_masculino", "calvicie"]
    assert _pick(notas, {}, ordem) == "calvicie"
    assert _pick(notas, {}, ordem, corpo={"desempenho_masculino": 0.6}) == "desempenho_masculino"


def test_campos_de_catalogo_nao_contam_como_texto_do_anunciante():
    assert ad_text_chars({"ad": "{{product.name}} {{product.brand}}",
                          "link_description": "{{product.description}}"}) == 0
    assert ad_text_chars({"ad": "Oferta {{product.name}}"}) == len("Oferta")


def test_mesmo_conceito_em_varios_idiomas_conta_uma_vez(lex, cfg):
    res = classificar({"ad": "Finasterida, finasteride e finasterid"}, lex, cfg)
    assert niche_support(res.hits)["calvicie"][:2] == (1, 1)


# --------------------------------------------------------------------------- regras do N2 (v6)

ENCHE = "Pós-graduação em treinamento de força para personal trainers. "


def test_anuncio_longo_que_abre_com_o_problema_e_sensivel(lex, cfg):
    """Conceito forte na abertura diz do que o anúncio trata; no meio do texto é só menção."""
    abre = "Emagrecimento de verdade começa aqui. " + ENCHE * 12
    assert len(abre) >= LONE_CONCEPT_MAX_CHARS
    res = classificar({"ad": abre}, lex, cfg)
    assert res.status == SENSIVEL and res.primary_niche == "emagrecimento"
    forte = next(h for h in res.hits if h.niche == "emagrecimento" and h.kind == "forte")
    assert 0 <= forte.pos < LEAD_WORDS
    # o mesmo termo depois da abertura: duvidoso (a esteira que cita "bajar de peso" lá no meio)
    meio = ENCHE * 6 + "Módulo de emagrecimento incluso. " + ENCHE * 6
    res = classificar({"ad": meio}, lex, cfg)
    assert res.status == DUVIDOSO
    forte = next(h for h in res.hits if h.niche == "emagrecimento" and h.kind == "forte")
    assert forte.pos >= LEAD_WORDS


def test_conceito_forte_no_texto_do_link_sustenta_anuncio_longo(lex, cfg):
    longo = ENCHE * 12
    res = classificar({"ad": longo, "link_description": "Programa de emagrecimento"}, lex, cfg)
    assert res.status == SENSIVEL and res.primary_niche == "emagrecimento"


def test_negativo_so_da_pagina_nao_desconta_de_nicho_bem_sustentado(lex, cfg):
    """Página de loja cita "secador" em algum canto; isso não derruba anúncio de queda de cabelo."""
    pagina = "Queda de cabelo e calvície têm solução. Leve também o secador."
    res = classificar({"ad": "Tratamento para queda de cabelo", "landing": pagina}, lex, cfg)
    assert any(h.kind == "negativo" and h.niche == "calvicie" for h in res.hits)
    assert res.status == SENSIVEL and res.primary_niche == "calvicie"
    # negativo no texto do próprio anunciante continua valendo
    res = classificar({"ad": "Secador para quem tem queda de cabelo", "landing": pagina}, lex, cfg)
    assert res.status == DUVIDOSO


def test_quando_o_negativo_da_pagina_deixa_de_descontar():
    # anunciante cita um conceito forte do nicho
    assert page_negative_exempt({"x": (2, 2, True)}, {"x": 1}, 200) == {"x"}
    # anúncio sem texto próprio: a página decide
    assert page_negative_exempt({"x": (2, 2, False)}, {}, 10) == {"x"}
    assert page_negative_exempt({"x": (2, 2, False)}, {}, None) == {"x"}
    # página com sinal de sobra
    assert page_negative_exempt({"x": (PAGE_ONLY_STRONG, 3, False)}, {}, 200) == {"x"}
    # dois fortes só na página, atrás de anúncio com texto próprio: o negativo vale
    assert page_negative_exempt({"x": (2, 2, False)}, {}, 200) == set()
    # um forte só não basta
    assert page_negative_exempt({"x": (1, 3, True)}, {"x": 1}, 200) == set()


def test_nicho_com_conceito_forte_passa_na_frente_de_sinais_medios():
    notas = {"a": 0.9, "b": 0.9}
    assert _pick(notas, {}, ["a", "b"], {}, fortes={"b": 1}) == "b"
    # o corpo do anúncio continua mandando
    assert _pick(notas, {}, ["a", "b"], {"a": 1.0}, fortes={"b": 1}) == "a"


def test_contexto_veterinario_nao_e_desempenho_masculino(lex, cfg):
    texto = "Nutrição animal: suplemento para aumentar testosterona e libido de galos reprodutores"
    res = classificar({"ad": texto}, lex, cfg)
    assert any(h.kind == "negativo" and h.niche == "desempenho_masculino" for h in res.hits)
    assert res.status != SENSIVEL


def test_subnicho_pes_e_calcanhar(lex, cfg):
    res = classificar({"ad": "Palmilha para fascite plantar e esporão de calcâneo"}, lex, cfg)
    assert res.status == SENSIVEL and res.primary_niche == "dor_articulacoes"
    assert res.primary_subniche == "pes_calcanhar"
    assert "pes_calcanhar" in TREE_NICHES["dor_articulacoes"]


def test_carro_nao_e_negativo_de_emagrecimento(lex, cfg):
    """ "No carro", "in the car" e "auto" aparecem em qualquer história longa."""
    casos = [
        ("Emagrecimento sem dieta maluca: voltei a caber no banco do carro", "pt"),
        ("Weight loss program: I cried in the car after seeing the scale", "en"),
    ]
    for texto, idioma in casos:
        res = classificar({"ad": texto}, lex, cfg, lang=idioma)
        assert not any(h.kind == "negativo" and h.niche == "emagrecimento" for h in res.hits)
        assert res.status == SENSIVEL and res.primary_niche == "emagrecimento"


# --------------------------------------------------------------------------- conceitos da semente


def _conceitos(termo: str, nicho: str) -> set[str | None]:
    return {r["concept"] for r in ls.seed_rows() if r["term"] == termo and r["niche"] == nicho}


def test_grupos_de_traducao_existem_na_semente():
    assert ls.seed_translation_misses() == []


@pytest.mark.parametrize(
    ("nicho", "termos"),
    [
        ("calvicie", ("finasterida", "finasteride", "finasterid")),
        ("diabetes_glicemia", ("metformina", "metformin")),
        # grupo manual (a grafia muda demais entre os idiomas)
        ("desempenho_masculino", ("feno grego", "fenugreek", "fenogreco")),
        ("calvicie", ("oleo de alecrim", "rosemary oil", "aceite de romero", "tonico de romero")),
    ],
)
def test_traducoes_do_mesmo_termo_tem_o_mesmo_conceito(nicho, termos):
    conceitos = set().union(*(_conceitos(t, nicho) for t in termos))
    assert len(conceitos) == 1 and None not in conceitos


def test_ingrediente_sem_traducao_fica_sem_conceito():
    assert _conceitos("cavalinha", "emagrecimento") == {None}
