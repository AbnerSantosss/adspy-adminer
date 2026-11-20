"""Classificação de nicho sensível por regra (plano v5, N1): nota, funil e bandeiras.

Nada aqui abre banco: o léxico vem da semente em memória (`adspy.lexicon.static`). O conjunto
rotulado `fixtures/sensitive_cases.jsonl` (150 casos em pt, es e en, com disfarces, funis,
páginas, OCR e negativos) mede a precisão e a cobertura pedidas no plano (≥ 0,90 e ≥ 0,85).
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import pytest

from adspy.ingest.destination import classify_destination
from adspy.ingest.language import detect_language
from adspy.lexicon.classify import (
    DUVIDOSO,
    FORA,
    SENSIVEL,
    classify_sensitive,
    merged_cfg,
    status_for,
    term_hit_counts,
)
from adspy.lexicon.funnel import FUNNEL_ORDER, UNKNOWN, detect_funnel
from adspy.lexicon.risk import DESVIO_MIN_CHARS, DO_NOT_MODEL, flag_level, max_level, risk_flags
from adspy.lexicon.static import static_lexicon
from adspy.lexicon.tasks import (
    _text_norm,
    creative_fields,
    domain_text,
    funnel_destination,
    landing_dict,
    track_candidate,
    tracks_sensitive,
)
from adspy.modeling.compliance import GRAVE_FLAGS

CASOS = Path(__file__).parent / "fixtures" / "sensitive_cases.jsonl"
PRIORITARIOS = ("desempenho_masculino", "calvicie", "emagrecimento")


@pytest.fixture(scope="module")
def lex():
    return static_lexicon()


@pytest.fixture(scope="module")
def cfg():
    return merged_cfg(None)


def classificar(campos, lex, cfg, lang="pt"):
    return classify_sensitive(campos, lex, cfg, lang=lang)


# --------------------------------------------------------------------------- conjunto rotulado
_LANDING_VAZIA = {
    "first_url": None, "final_url": None, "domain": None, "path_norm": None, "title": None,
    "checkout": None, "info_platform": None, "vsl_player": None, "store_platform": None,
    "text_excerpt": None, "cloaker_suspect": False, "sens_niches": [],
}


def avaliar(caso, lex, cfg):
    """Classifica um caso como a tarefa faz: (resultado, funil, bandeiras)."""
    lp = None
    if caso["landing"]:
        lp = SimpleNamespace(**{**_LANDING_VAZIA, **caso["landing"]})
        so_pagina = classify_sensitive(
            {
                "landing": "\n".join(x for x in (lp.title, lp.text_excerpt) if x),
                "domain": domain_text(lp.domain, lp.path_norm),
            },
            lex, cfg,
        )
        lp.sens_niches = list(so_pagina.niches) if so_pagina.status == SENSIVEL else []
    criativo = SimpleNamespace(
        body_text=caso["body_text"], title=caso["title"],
        link_description=caso["link_description"], caption=caso["caption"],
        link_url=caso["link_url"],
    )
    campos = creative_fields(criativo, caso["page_name"], caso["page_categories"], lp, caso["ocr"])
    idioma = detect_language(caso["body_text"], caso["title"], caso["link_description"])
    res = classify_sensitive(campos, lex, cfg, lang=idioma)
    destino = funnel_destination(classify_destination(caso["link_url"]), caso["link_url"])
    pagina = landing_dict(lp, caso["link_url"])
    funil, _sinais = detect_funnel(destino, pagina, None, lex, hits=res.hits)
    risco = risk_flags(res, funil, pagina, _text_norm(campos), lex)
    return res, funil, risco


@pytest.fixture(scope="module")
def avaliados(lex, cfg):
    casos = [json.loads(linha) for linha in CASOS.read_text(encoding="utf-8").splitlines() if linha]
    return [(caso, *avaliar(caso, lex, cfg)) for caso in casos]


def _metricas(itens):
    esperados = previstos = acertos = 0
    for caso, res, _f, _r in itens:
        esperado = caso["expect"]["niche"]
        previsto = res.primary_niche if res.status == SENSIVEL else None
        esperados += esperado is not None
        previstos += previsto is not None
        acertos += esperado is not None and previsto == esperado
    return esperados, previstos, acertos


def test_conjunto_rotulado_tem_os_tres_idiomas_e_negativos(avaliados):
    assert len(avaliados) >= 150
    idiomas = Counter(caso["lang"] for caso, *_ in avaliados)
    assert set(idiomas) == {"pt", "es", "en"}
    negativos = [caso for caso, *_ in avaliados if caso["expect"]["niche"] is None]
    assert len(negativos) >= 30
    nichos = Counter(caso["expect"]["niche"] for caso, *_ in avaliados if caso["expect"]["niche"])
    assert all(nichos[n] >= 12 for n in PRIORITARIOS)
    assert len(nichos) >= 20  # os prioritários e quase todos os outros nichos


def test_precisao_e_cobertura_gerais(avaliados):
    esperados, previstos, acertos = _metricas(avaliados)
    assert acertos / previstos >= 0.90
    assert acertos / esperados >= 0.85


@pytest.mark.parametrize("idioma", ["pt", "es", "en"])
def test_precisao_e_cobertura_por_idioma(avaliados, idioma):
    esperados, previstos, acertos = _metricas([a for a in avaliados if a[0]["lang"] == idioma])
    assert acertos / previstos >= 0.90
    assert acertos / esperados >= 0.85


@pytest.mark.parametrize("nicho", PRIORITARIOS)
def test_cobertura_dos_nichos_prioritarios(avaliados, nicho):
    do_nicho = [a for a in avaliados if a[0]["expect"]["niche"] == nicho]
    _esperados, _previstos, acertos = _metricas(do_nicho)
    assert acertos / len(do_nicho) >= 0.85


def test_negativos_nao_viram_sensivel(avaliados):
    errados = [
        (caso["id"], res.primary_niche, res.score)
        for caso, res, _f, _r in avaliados
        if caso["expect"]["niche"] is None and res.status == SENSIVEL
    ]
    assert errados == []


def test_disfarces_do_conjunto_marcam_obfuscated(avaliados):
    disfarces = [
        (caso["id"], res.obfuscated)
        for caso, res, _f, _r in avaliados
        if "disfarce" in caso["tags"] and res.status == SENSIVEL
    ]
    assert disfarces and all(obf for _id, obf in disfarces)


def test_funis_esperados(avaliados):
    errados = [
        (caso["id"], caso["expect"]["funnel"], funil)
        for caso, _res, funil, _r in avaliados
        if caso["expect"].get("funnel") and caso["expect"]["funnel"] != funil
    ]
    assert errados == []
    tipos = {caso["expect"]["funnel"] for caso, *_ in avaliados if caso["expect"].get("funnel")}
    assert len(tipos) >= 9  # quase todos os tipos de funil têm caso


def test_bandeiras_esperadas(avaliados):
    faltando = [
        (caso["id"], f)
        for caso, _res, _f, risco in avaliados
        for f in caso["expect"].get("flags") or []
        if f not in risco["flags"]
    ]
    assert faltando == []


# --------------------------------------------------------------------------- nota e status
def test_status_pelos_limiares():
    c = merged_cfg(None)
    assert status_for(1.0, c) == SENSIVEL
    assert status_for(0.7, c) == SENSIVEL
    assert status_for(0.69, c) == DUVIDOSO
    assert status_for(0.35, c) == DUVIDOSO
    assert status_for(0.34, c) == FORA
    assert status_for(0.6, merged_cfg({"min_score": 0.5})) == SENSIVEL


def test_merged_cfg_soma_pesos_de_campo_sem_trocar_o_resto():
    c = merged_cfg({"field_weights": {"ad": 0.9}, "min_score": 0.8})
    assert c["field_weights"]["ad"] == 0.9
    assert c["field_weights"]["landing"] == 0.7  # padrão mantido
    assert c["min_score"] == 0.8 and c["ai_low"] == 0.35


def test_termo_forte_no_anuncio_e_sensivel(lex, cfg):
    res = classificar({"ad": "Acabe com a disfunção erétil de vez."}, lex, cfg)
    assert res.status == SENSIVEL
    assert res.niches == ["desempenho_masculino"]
    assert res.primary_niche == "desempenho_masculino"
    assert res.primary_subniche == "disfuncao_eretil"
    assert res.score == 1.0 and res.scores == {"desempenho_masculino": 1.0}
    assert res.has_text
    item = next(m for m in res.matched if m["dimension"] == "nicho")
    assert item["field"] == "ad" and item["niche"] == "desempenho_masculino"


def test_termo_medio_sozinho_fica_duvidoso(lex, cfg):
    # "perdeu 15 quilos" virou forte no N1b (na base real é sempre emagrecimento)
    res = classificar({"ad": "Aprenda a controlar o apetite"}, lex, cfg)
    assert res.status == DUVIDOSO
    assert res.niches == ["emagrecimento"] and res.score == 0.6


def test_peso_do_campo_conta(lex, cfg):
    """O mesmo termo vale menos na categoria da página que no texto do anúncio."""
    no_anuncio = classificar({"ad": "disfunção erétil"}, lex, cfg)
    na_categoria = classificar({"page_category": "disfunção erétil"}, lex, cfg, lang=None)
    assert no_anuncio.score == 1.0
    assert na_categoria.score == 0.5 and na_categoria.status == DUVIDOSO


def test_negativo_derruba_a_nota(lex, cfg):
    res = classificar({"ad": "Ração premium para cachorro com 15 kg em promoção"}, lex, cfg)
    assert res.status == FORA and res.niches == []
    assert any(m["kind"] == "negativo" for m in res.matched)


def test_negativos_do_espanhol_aceitam_plural(lex, cfg):
    res = classificar(
        {"ad": "Alimento para mascotas: croquetas de 20 kilos para perros grandes"}, lex, cfg,
        lang="es",
    )
    assert res.status == FORA


def test_emoji_sozinho_nao_pontua(lex, cfg):
    res = classificar({"ad": "🍆💦🔥"}, lex, cfg)
    assert res.status == FORA and res.scores == {}


def test_disfarce_marca_obfuscated(lex, cfg):
    res = classificar({"ad": "3magr3cer sem dieta: secar a barriga em 30 dias"}, lex, cfg)
    assert res.status == SENSIVEL and res.primary_niche == "emagrecimento"
    assert res.obfuscated is True
    assert res.primary_subniche == "gordura_localizada"
    assert "rapidez" in res.hooks


def test_numero_colado_na_unidade_de_peso(lex, cfg):
    colado = classificar({"ad": "Perdi 12kg em 2 meses sem academia"}, lex, cfg)
    separado = classificar({"ad": "Perdi 12 kg em 2 meses sem academia"}, lex, cfg)
    assert colado.status == separado.status == SENSIVEL
    assert colado.scores == separado.scores
    assert any(m["term"] == "kg em" for m in colado.matched)


def test_ad_scores_e_ad_chars_so_com_o_texto_do_anunciante(lex, cfg):
    campos = {
        "ad": "Receita de bolo de cenoura fofinho para o café da tarde",
        "landing": "Tratamento para disfunção erétil: volte a ter ereção firme",
    }
    res = classificar(campos, lex, cfg)
    assert res.scores.get("desempenho_masculino", 0) > 0  # a página conta na nota geral
    assert res.ad_scores == {}  # mas não no que o anunciante escreveu
    assert res.ad_chars == len(campos["ad"])


def test_sem_texto(lex, cfg):
    res = classificar({"ad": None, "link_description": "  "}, lex, cfg)
    assert res.status == FORA and not res.has_text and res.ad_chars == 0 and res.hits == []


def test_row_tem_as_colunas_da_tabela(lex, cfg):
    linha = classificar({"ad": "Queda de cabelo? Shampoo antiqueda"}, lex, cfg).row()
    assert set(linha) == {
        "niches", "subniches", "primary_niche", "primary_subniche", "score", "scores", "status",
        "formats", "ingredients", "concepts", "hooks", "offer_flags", "audience", "obfuscated",
        "matched",
    }
    assert linha["niches"] == ["calvicie"] and "shampoo" in linha["formats"]


def test_term_hit_counts_soma_por_criativo():
    a = SimpleNamespace(term_ids=[1, 2])
    b = SimpleNamespace(term_ids=[2, 3])
    assert term_hit_counts([a, b]) == Counter({2: 2, 1: 1, 3: 1})


# --------------------------------------------------------------------------- funil
def test_ordem_dos_funis():
    assert FUNNEL_ORDER[0] == "telemedicina" and FUNNEL_ORDER[-1] == UNKNOWN
    assert FUNNEL_ORDER.index("whatsapp") < FUNNEL_ORDER.index("cod_form")
    assert FUNNEL_ORDER.index("advertorial") < FUNNEL_ORDER.index("presell")
    assert FUNNEL_ORDER.index("vsl") < FUNNEL_ORDER.index("loja")


@pytest.mark.parametrize(
    ("destino", "pagina", "esperado"),
    [
        (None, None, UNKNOWN),
        ("whatsapp", None, "whatsapp"),
        ("lead_form", None, "lead_form"),
        # telemedicina vence o WhatsApp
        ("whatsapp", {"final_url": "https://forhims.com/ed"}, "telemedicina"),
        # WhatsApp vence a loja
        ("whatsapp", {"domain": "x.com", "store_platform": "shopify"}, "whatsapp"),
        (None, {"domain": "x.com", "checkout": "Logzz"}, "cod_form"),
        (None, {"final_url": "https://quiz.exemplo.com/q1"}, "quiz"),
        (None, {"domain": "x.com", "path_norm": "/quiz/emagrecer"}, "quiz"),
        # caminho de notícia vence a marca de presell
        (None, {"domain": "x.com", "path_norm": "/noticias/presell-1"}, "advertorial"),
        (None, {"domain": "x.com", "path_norm": "/presell/oferta"}, "presell"),
        (None, {"final_url": "https://hop.clickbank.net/?x=1"}, "presell"),
        (None, {"domain": "x.com", "vsl_player": "vturb", "store_platform": "shopify"}, "vsl"),
        # player comum com loja = loja
        (None, {"domain": "x.com", "vsl_player": "youtube", "store_platform": "shopify"}, "loja"),
        (None, {"domain": "x.com", "vsl_player": "youtube", "text_excerpt": "curto"}, "vsl"),
        (None, {"domain": "x.com", "info_platform": "hotmart"}, "infoproduto"),
        (None, {"domain": "x.com", "info_platform": "hotmart", "store_platform": "shopify"},
         "loja"),
        (None, {"domain": "x.com", "store_platform": "shopify"}, "loja"),
        (None, {"url": "https://x.com/produto"}, UNKNOWN),
    ],
)
def test_funil_pelo_destino_e_pela_pagina(lex, destino, pagina, esperado):
    funil, sinais = detect_funnel(destino, pagina, None, lex)
    assert funil == esperado
    if esperado != UNKNOWN:
        assert sinais[esperado]


def test_funil_pelo_texto_forte(lex, cfg):
    res = classificar({"ad": "Pague na entrega! Kit para emagrecer"}, lex, cfg)
    funil, sinais = detect_funnel(None, None, None, lex, hits=res.hits)
    assert funil == "cod_form" and any("texto" in m for m in sinais["cod_form"])
    # sem acertos prontos, casa o texto normalizado
    funil2, _ = detect_funnel(None, None, "pague na entrega", lex)
    assert funil2 == "cod_form"


def test_funnel_destination_formulario_da_meta():
    assert funnel_destination("social", "https://fb.me/abc") == "lead_form"
    assert funnel_destination("social", "https://instagram.com/x") == "social"
    assert funnel_destination("whatsapp", "https://wa.me/55") == "whatsapp"


# --------------------------------------------------------------------------- bandeiras
def test_do_not_model_igual_as_bandeiras_graves_da_modelagem():
    assert DO_NOT_MODEL == frozenset(GRAVE_FLAGS)


def test_niveis():
    assert flag_level([]) == "baixo"
    assert flag_level(["antes_depois"]) == "medio"
    assert flag_level(["antes_depois", "glp1"]) == "alto"
    assert max_level("baixo", None, "medio") == "medio"


def test_remedio_sem_receita_e_controlado(lex, cfg):
    res = classificar({"ad": "Minoxidil oral sem receita, entrega rápida para queda de cabelo"},
                      lex, cfg)
    risco = risk_flags(res, "desconhecido", None, None, lex)
    assert risco["flags"] == ["remedio_controlado"]
    assert risco["do_not_model"] is True and risco["reg_risk"] == "alto"


@pytest.mark.parametrize(
    ("funil", "esperado"),
    [
        ("telemedicina", ["prescricao_online"]),
        ("loja", ["remedio_controlado"]),
        ("whatsapp", ["remedio_controlado"]),
        ("vsl", []),
    ],
)
def test_remedio_conforme_o_funil(lex, cfg, funil, esperado):
    res = classificar({"ad": "Tadalafila para disfunção erétil"}, lex, cfg)
    assert risk_flags(res, funil, None, None, lex)["flags"] == esperado


def test_glp1(lex, cfg):
    res = classificar({"ad": "Ozempic natural: seque 10 kg sem caneta"}, lex, cfg)
    risco = risk_flags(res, "vsl", None, None, lex)
    assert "glp1" in risco["flags"] and "remedio_controlado" in risco["flags"]
    assert risco["reg_risk"] == "alto"


def test_noticia_falsa_e_celebridade(lex, cfg):
    res = classificar({"ad": "Urgente: G1 revela o segredo de Drauzio Varella para emagrecer"},
                      lex, cfg)
    risco = risk_flags(res, None, None, None, lex)
    assert risco["flags"] == ["noticia_falsa", "celebridade"]
    assert risco["do_not_model"] is True
    assert len(risco["reasons"]) == 2


def test_promessa_de_cura_e_selo(lex, cfg):
    res = classificar({"ad": "Cura da calvície em 7 dias, aprovado pela Anvisa"}, lex, cfg)
    risco = risk_flags(res, None, None, None, lex)
    assert {"promessa_cura", "selo_orgao"} <= set(risco["flags"])


def test_antes_e_depois_so_em_emagrecimento(lex, cfg):
    em = classificar({"ad": "Antes e depois: perdi a barriga com o chá"}, lex, cfg)
    assert "antes_depois" in risk_flags(em, None, None, None, lex)["flags"]
    outro = classificar({"ad": "Antes e depois da queda de cabelo"}, lex, cfg)
    assert "antes_depois" not in risk_flags(outro, None, None, None, lex)["flags"]


def test_bandeira_da_pagina_pelo_texto_longo_nao_sai(lex, cfg):
    """O texto da página de venda não gera bandeira de texto (só funil, cloaker e desvio)."""
    res = classificar({"ad": "Kit para queda de cabelo",
                       "landing": "Cura definitiva, aprovado pela Anvisa"}, lex, cfg)
    assert risk_flags(res, None, None, None, lex)["flags"] == []


def test_cloaker(lex, cfg):
    res = classificar({"ad": "Queda de cabelo? Shampoo antiqueda"}, lex, cfg)
    risco = risk_flags(res, "loja", {"cloaker_suspect": True}, None, lex)
    assert risco["flags"] == ["cloaking_suspeito"] and risco["do_not_model"] is True


def test_desvio_de_pagina(lex, cfg):
    pagina = {"sens_niches": ["desempenho_masculino"]}
    # a página diz o nicho com sobra: três conceitos fortes (N1b, `PAGE_ONLY_STRONG`)
    texto_pagina = (
        "Disfunção erétil tem solução. Homens com disfunção erétil e impotência sexual "
        "estão recuperando ereções firmes."
    )

    def com_pagina(anuncio: str):
        return classificar({"ad": anuncio, "landing": texto_pagina}, lex, cfg)

    bolo = com_pagina("Receita de bolo de cenoura fofinho para o café da tarde")
    assert bolo.ad_chars >= DESVIO_MIN_CHARS
    risco = risk_flags(bolo, "vsl", pagina, None, lex)
    assert risco["flags"] == ["desvio_pagina"] and risco["do_not_model"] is True
    assert "outro assunto" in risco["reasons"][0]
    # anúncio curto demais: não dá para dizer que desvia
    curto = com_pagina("Veja o vídeo")
    assert risk_flags(curto, "vsl", pagina, None, lex)["flags"] == []
    # anúncio do mesmo nicho da página: não desvia
    mesmo = com_pagina("Acabe com a disfunção erétil, veja o vídeo completo agora")
    assert "desvio_pagina" not in risk_flags(mesmo, "vsl", pagina, None, lex)["flags"]
    # anúncio de outro nicho sensível: desvia e diz qual
    outro = com_pagina("Queda de cabelo nunca mais, shampoo antiqueda em promoção")
    risco = risk_flags(outro, "vsl", pagina, None, lex)
    assert "desvio_pagina" in risco["flags"] and "calvicie" in risco["reasons"][-1]


def test_desvio_exige_pagina_com_sinal_de_sobra(lex, cfg):
    """N1b: página que cita o nicho de passagem (loja com vários produtos, texto longo) atrás de
    anúncio de outro assunto não é isca; na base real eram 26% das linhas com a bandeira."""
    pagina = {"sens_niches": ["desempenho_masculino"]}
    anuncio = "Receita de bolo de cenoura fofinho para o café da tarde"
    fraca = classificar({"ad": anuncio, "landing": "Tratamento para disfunção erétil"}, lex, cfg)
    assert risk_flags(fraca, "vsl", pagina, None, lex)["flags"] == []
    # sem o texto da página na classificação não há como medir: não marca
    sem_texto = classificar({"ad": anuncio}, lex, cfg)
    assert risk_flags(sem_texto, "vsl", pagina, None, lex)["flags"] == []
    # nicho que não está em `sens_niches` da página não conta, mesmo com o texto forte
    texto = "Disfunção erétil, impotência sexual e ereções firmes"
    forte = classificar({"ad": anuncio, "landing": texto}, lex, cfg)
    assert risk_flags(forte, "vsl", {"sens_niches": []}, None, lex)["flags"] == []
    assert risk_flags(forte, "vsl", pagina, None, lex)["flags"] == ["desvio_pagina"]


def test_keep_mantem_deepfake(lex, cfg):
    res = classificar({"ad": "Queda de cabelo? Shampoo antiqueda"}, lex, cfg)
    risco = risk_flags(res, None, None, None, lex, keep=["deepfake_suspeito"])
    assert risco["flags"] == ["deepfake_suspeito"]
    assert risco["do_not_model"] is True and risco["reg_risk"] == "alto"


def test_regra_da_anvisa_entra_no_nivel(lex, cfg):
    res = classificar({"ad": "Queda de cabelo? Shampoo antiqueda"}, lex, cfg)
    risco = risk_flags(res, None, None, "emagrece 10 kg e cura a diabetes", lex)
    assert risco["flags"] == []
    assert risco["reg_risk"] in ("medio", "alto")
    assert any("ANVISA" in m for m in risco["reasons"])


# --------------------------------------------------------------------------- acompanhamento
@pytest.mark.parametrize(
    ("destino", "url", "formato", "qualificado", "esperado"),
    [
        ("whatsapp", "https://wa.me/5511", "IMAGE", False, True),
        ("sem_link", None, "VIDEO", False, True),
        ("social", "https://m.me/pagina", "IMAGE", False, True),
        ("social", "https://instagram.com/x", "IMAGE", False, False),
        ("whatsapp", "https://wa.me/5511", "DPA", False, False),
        ("whatsapp", "https://wa.me/5511", "IMAGE", True, False),  # já qualificado
        ("landing", "https://loja.com/p", "IMAGE", False, False),
    ],
)
def test_track_candidate(destino, url, formato, qualificado, esperado):
    assert track_candidate(destino, url, formato, qualificado, {}) is esperado


def test_tracks_sensitive_respeita_nota_e_config():
    c = merged_cfg(None)
    assert tracks_sensitive("whatsapp", None, "IMAGE", False, 0.7, c, None) is True
    assert tracks_sensitive("whatsapp", None, "IMAGE", False, 0.69, c, None) is False
    assert tracks_sensitive("whatsapp", None, "IMAGE", False, 1.0, c,
                            {"track_whatsapp": False}) is False


def test_domain_text():
    assert domain_text("www.emagrecer-ja.com.br", "/kit_3") == "emagrecer ja kit 3"
    assert domain_text(None) == ""


def test_dicionario_por_nicho_do_conjunto(avaliados):
    """Nenhum nicho do conjunto fica com precisão abaixo de 0,90."""
    por_nicho: dict[str, Counter] = defaultdict(Counter)
    for caso, res, _f, _r in avaliados:
        if res.status == SENSIVEL:
            por_nicho[res.primary_niche]["previstos"] += 1
            por_nicho[res.primary_niche]["acertos"] += res.primary_niche == caso["expect"]["niche"]
    ruins = {n: dict(c) for n, c in por_nicho.items() if c["acertos"] / c["previstos"] < 0.90}
    assert ruins == {}
