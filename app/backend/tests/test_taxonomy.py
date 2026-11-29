"""Taxonomia de produto e ruído (`adspy.taxonomy.classify`, plano v4 T1)."""

from __future__ import annotations

import pytest

from adspy.taxonomy import (
    CATEGORIES,
    NOISE_CATEGORIES,
    OUTROS,
    PRODUCT_CATEGORIES,
    classify,
    info_platform_of,
    is_junk_url,
    is_product_link,
    is_root_url,
    normalize,
)

LOJA = "https://loja.com/products/item"

MINIMAS = (
    "desempenho_masculino", "calvicie", "emagrecimento", "beleza_skincare",
    "saude_dor_articular", "casa_utilidades", "pet", "fitness", "infantil",
    "eletronicos_gadgets", "moda_acessorios", "sono_ansiedade", "diabetes_glicemia",
    "visao_audicao", "outros",
)


# ------------------------------------------------------------------ estrutura


def test_categorias_minimas_existem():
    for chave in MINIMAS:
        assert chave in PRODUCT_CATEGORIES
    assert set(NOISE_CATEGORIES) == {"infoproduto", "servico_local", "imoveis", "financas_apostas"}
    assert not set(NOISE_CATEGORIES) & set(PRODUCT_CATEGORIES)


def test_toda_categoria_tem_rotulo_e_termos():
    for chave, spec in CATEGORIES.items():
        assert spec["label"], chave
        assert spec["strong"], chave


def test_normalize_tira_acento_e_pontuacao():
    assert normalize("Calvície?! QUEDA-de-Cabelo") == "calvicie queda de cabelo"
    assert normalize("Ação  ÇÃO\nñ") == "acao cao n"
    assert normalize(None) == ""


# ------------------------------------------------------------------ casamento


def test_calvicie_com_acento_e_maiusculas():
    r = classify("Acabe com a CALVÍCIE e a queda de cabelo em 30 dias", url=LOJA)
    assert r["category"] == "calvicie"
    assert "calvicie" in r["matched"] and "queda de cabelo" in r["matched"]
    assert r["score"] > 0.7
    assert r["is_noise"] is False and r["noise_reason"] is None


def test_palavra_inteira_calvo_dentro_de_outra_palavra_nao_casa():
    assert classify("Descalvo calvorama escalvos", url=LOJA)["category"] == OUTROS
    assert classify("Homem calvo, nunca mais", url=LOJA)["category"] == "calvicie"


def test_prefixo_com_asterisco_casa_variações():
    for texto in ("Emagrecer rápido", "emagrecimento saudável", "EMAGRECEDOR natural"):
        r = classify(texto, url=LOJA)
        assert r["category"] == "emagrecimento", texto
        assert "emagrec*" in r["matched"]


def test_termo_de_varias_palavras_nao_atravessa_campos():
    # "queda" no fim de um campo e "de cabelo" no começo do outro não formam o termo
    r = classify(["Promoção de queda", "de cabelo liso"], url=LOJA)
    assert "queda de cabelo" not in r["matched"]


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Gel retardante para ejaculação precoce, mais vigor masculino", "desempenho_masculino"),
        ("Tadalafila natural? Conheça o estimulante que aumenta a libido", "desempenho_masculino"),
        ("Minoxidil em espuma: crescimento capilar visível", "calvicie"),
        ("Hair loss? Our serum stops thinning hair", "calvicie"),
        ("Chá secante que acaba com a gordura abdominal", "emagrecimento"),
        ("Quemador de grasa para bajar de peso", "emagrecimento"),
        ("Sérum facial com ácido hialurônico contra rugas", "beleza_skincare"),
        ("Joelheira de compressão para dor no joelho e artrose", "saude_dor_articular"),
        ("Corrector de postura para el dolor de espalda", "saude_dor_articular"),
        ("Organizador de cozinha, panela antiaderente e escorredor", "casa_utilidades"),
        ("Aspiradora inalámbrica para limpieza del hogar", "casa_utilidades"),
        ("Coleira antipulgas para cachorro e gato", "pet"),
        ("Your dog will love this puppy toy", "pet"),
        ("Elástico de treino para glúteos e musculação em casa", "fitness"),
        ("Brinquedo montessori para bebês e crianças", "infantil"),
        ("Fone de ouvido bluetooth sem fio com carregador", "eletronicos_gadgets"),
        ("Smartwatch à prova d'água com power bank", "eletronicos_gadgets"),
        ("Bolsa de couro feminina e sandália de salto", "moda_acessorios"),
        ("Zapatillas y mochila de moda", "moda_acessorios"),
        ("Melatonina para dormir melhor e acabar com a insônia", "sono_ansiedade"),
        ("Controle a glicemia e o açúcar no sangue: diabetes tipo 2", "diabetes_glicemia"),
        ("Zumbido no ouvido? Tinnitus tem solução", "visao_audicao"),
        ("Gafas de lectura para la vista cansada", "visao_audicao"),
    ],
)
def test_categorias_pt_es_en(texto, esperado):
    r = classify(texto, url=LOJA)
    assert r["category"] == esperado, (texto, r)
    assert r["is_noise"] is False, (texto, r)


def test_sem_termo_vira_outros_com_score_zero():
    r = classify("Promoção imperdível só hoje, compre já", url=LOJA)
    assert r == {
        "category": OUTROS, "score": 0.0, "matched": [], "is_noise": False,
        "noise_reason": None, "candidates": [],
    }


def test_texto_vazio_ou_none():
    assert classify(None)["category"] == OUTROS
    assert classify([None, ""])["category"] == OUTROS


def test_um_termo_fraco_sozinho_nao_basta():
    r = classify("Para toda a família", url=LOJA)  # "familia" é fraco em infantil
    assert r["category"] == OUTROS
    assert r["candidates"] and r["candidates"][0]["category"] == "infantil"


def test_dois_termos_fracos_bastam():
    assert classify("Escola e família", url=LOJA)["category"] == "infantil"


def test_mais_termos_dao_score_maior():
    um = classify("Coleira para cachorro", url=LOJA)["score"]
    tres = classify("Coleira e petisco para cachorro e gato com pulgas", url=LOJA)["score"]
    assert 0 < um < tres <= 1


def test_disputa_entre_categorias_baixa_o_score():
    so_pet = classify("Coleira para cachorro", url=LOJA)
    disputa = classify("Coleira para cachorro e fone bluetooth", url=LOJA)
    assert disputa["score"] < so_pet["score"]
    assert len(disputa["candidates"]) == 2


def test_texto_extra_vale_menos_que_o_do_anuncio():
    principal = classify("Fralda e mamadeira", url=LOJA)
    extra = classify("", url=LOJA, extra_text="Fralda e mamadeira")
    assert principal["category"] == extra["category"] == "infantil"
    assert extra["score"] < principal["score"]


def test_menu_da_loja_no_texto_extra_nao_vence_o_anuncio():
    r = classify(
        "Kit de pincéis de maquiagem com batom",
        url=LOJA,
        extra_text="Início Catálogo Cozinha Pet Moda Eletrônicos Contato",
    )
    assert r["category"] == "beleza_skincare"


# ------------------------------------------------------------------ termos negativos


def test_negativo_peso_liquido_nao_vira_emagrecimento():
    r = classify("Peso líquido 500 g, peso bruto 600 g", url=LOJA)
    assert r["category"] == OUTROS


def test_negativo_gato_hidraulico_e_hot_dog_nao_viram_pet():
    assert classify("Gato hidráulico 2 toneladas", url=LOJA)["category"] != "pet"
    assert classify("Máquina de hot dog profissional", url=LOJA)["category"] != "pet"


def test_negativo_bolsa_de_valores_nao_vira_moda():
    assert classify("Aprenda a investir na bolsa de valores", url=LOJA)["category"] != (
        "moda_acessorios"
    )


def test_negativo_impotencia_emocional():
    r = classify("Aquela sensação de impotência diante do problema", url=LOJA)
    assert r["category"] != "desempenho_masculino"


def test_negativo_sem_cirurgia_nao_vira_servico_local():
    r = classify("Elimine a calvície sem cirurgia com minoxidil", url=LOJA)
    assert r["category"] == "calvicie" and r["is_noise"] is False


# ------------------------------------------------------------------ categoria da página


def test_categoria_da_pagina_reforca():
    sem = classify("Kit com 3 peças", url=LOJA)
    com = classify("Kit com 3 peças, coleira", ["Pet Supplies"], LOJA)
    assert sem["category"] == OUTROS
    assert com["category"] == "pet"
    assert "pagina:Pet Supplies" in com["matched"]


def test_pagina_sozinha_nao_basta_para_categoria():
    r = classify("Oferta do dia", ["Electronics"], LOJA)
    assert r["category"] == OUTROS


def test_pagina_health_beauty_ajuda_beleza():
    r = classify("Creme para o rosto", ["Health/beauty"], LOJA)
    assert r["category"] == "beleza_skincare"


# ------------------------------------------------------------------ ruído forte


def test_catalogo_dinamico_e_ruido_sempre():
    r = classify("{{product.brand}} {{product.name}}", ["Shopping"], LOJA)
    assert r["is_noise"] is True and "Catálogo" in r["noise_reason"]
    r = classify(["Colchão ortopédico", "{{ product.price }}"], url=LOJA)
    assert r["is_noise"] is True
    assert r["category"] == "casa_utilidades"  # a categoria continua informada


@pytest.mark.parametrize(
    "url",
    [
        "https://www.clickbank.com/start",
        "https://loja.com/account/login",
        "https://loja.com/login",
        "https://site.com.br/minha-conta/",
        "https://app.site.com/signin?next=/",
        "https://site.com/wp-login.php",
    ],
)
def test_url_lixo_e_ruido(url):
    assert is_junk_url(url)
    r = classify("Coleira para cachorro e gato", url=url)
    assert r["is_noise"] is True and "Link" in r["noise_reason"]


@pytest.mark.parametrize(
    "url", ["https://loja.com/products/login-kit", "https://loja.com/account-book", None, ""]
)
def test_url_boa_nao_e_lixo(url):
    assert not is_junk_url(url)


# ------------------------------------------------------------------ ruído por disputa


@pytest.mark.parametrize(
    ("texto", "trecho"),
    [
        ("Clínica odontológica: agende sua consulta com nosso dentista", "Serviço local"),
        ("Escritório de advocacia, fale com um advogado trabalhista", "Serviço local"),
        ("Apartamento à venda, 3 quartos, imobiliária com financiamento imobiliário", "Imóveis"),
        ("Departamento en venta en Polanco, inmobiliaria", "Imóveis"),
        ("Empréstimo consignado com nome sujo, libere seu crédito", "Finanças"),
        ("Consórcio de moto sem juros", "Finanças"),
        ("Aposte no tigrinho e ganhe no cassino, bet365", "Finanças"),
        ("Curso online com certificado: mentoria de marketing digital", "Infoproduto"),
        ("Ebook grátis: renda extra trabalhando em casa", "Infoproduto"),
    ],
)
def test_ruido_por_categoria(texto, trecho):
    r = classify(texto, url=LOJA)
    assert r["is_noise"] is True, (texto, r)
    assert trecho in r["noise_reason"], (texto, r)


def test_produto_forte_vence_mencao_de_ruido():
    # anúncio de produto que cita "curso" de passagem continua produto
    r = classify(
        "Fone de ouvido bluetooth sem fio, carregador e power bank. Bônus: curso", url=LOJA
    )
    assert r["category"] == "eletronicos_gadgets" and r["is_noise"] is False


def test_um_termo_medio_de_ruido_nao_basta():
    r = classify("Entrega por delivery, consulta grátis do frete", url=LOJA)
    assert r["is_noise"] is False


def test_cartao_de_credito_nao_e_financas():
    r = classify("Parcele no cartão de crédito em até 12x. Coleira para cachorro", url=LOJA)
    assert r["is_noise"] is False and r["category"] == "pet"
    assert classify("Aceitamos cartão de crédito", url=LOJA)["is_noise"] is False


def test_link_de_hotmart_e_infoproduto():
    assert info_platform_of("https://pay.hotmart.com/X123?off=1") == "hotmart.com"
    assert info_platform_of("https://loja.com/hotmart") is None
    r = classify("Descubra o segredo do sucesso", url="https://pay.hotmart.com/X123")
    assert r["is_noise"] is True and "Infoproduto" in r["noise_reason"]


# ------------------------------------------------------------------ ruído fraco


@pytest.mark.parametrize(
    "pagina",
    ["Real Estate", "Doctor", "Medical Service", "Education", "Financial Service", "Lawyer"],
)
def test_pagina_de_servico_sem_produto_e_ruido(pagina):
    r = classify("Conheça nosso trabalho e fale com a equipe", [pagina], LOJA)
    assert r["is_noise"] is True and pagina in r["noise_reason"]


def test_pagina_doctor_que_vende_produto_continua_produto():
    r = classify(
        "Tadalafila e disfunção erétil: o estimulante natural para ereção", ["Doctor"], LOJA
    )
    assert r["category"] == "desempenho_masculino"
    assert r["is_noise"] is False


def test_pagina_doctor_sem_site_e_ruido_mesmo_com_tema_forte():
    r = classify(
        "Disfunção erétil tem tratamento, agende", ["Doctor"],
        "https://api.whatsapp.com/send?phone=55",
    )
    assert r["category"] == "desempenho_masculino"
    assert r["is_noise"] is True and "Doctor" in r["noise_reason"]


def test_pagina_urologist_reforca_desempenho():
    r = classify("Vida sexual ativa depois dos 40", ["Urologist"], LOJA)
    assert r["category"] == "desempenho_masculino"
    assert "pagina:Urologist" in r["matched"]


def test_raiz_do_dominio_sem_produto_e_ruido():
    assert is_root_url("https://loja.com/") and is_root_url("https://loja.com")
    assert not is_root_url("https://loja.com/products/x")
    assert not is_root_url("https://loja.com/?p=12")
    r = classify("Oferta do dia", url="https://loja.com/")
    assert r["is_noise"] is True and "página inicial" in r["noise_reason"]


def test_raiz_do_dominio_com_categoria_forte_nao_e_ruido():
    r = classify("Coleira, petisco e arranhador para cachorro e gato", url="https://loja.com/")
    assert r["category"] == "pet" and r["is_noise"] is False


def test_link_de_produto():
    assert is_product_link(LOJA)
    assert not is_product_link("https://www.instagram.com/loja")
    assert not is_product_link("https://wa.me/5511999")
    assert not is_product_link(None)


# ------------------------------------------------------------------ casos reais (banco)


@pytest.mark.parametrize(
    ("texto", "pagina", "url", "esperado"),
    [
        (
            "COLCHÃO MAGNÉTICO COM FRETE GRÁTIS PAGAMENTO SOMENTE NA ENTREGA", ["Furniture"],
            "https://api.whatsapp.com/send", "casa_utilidades",
        ),
        (
            "Las plantillas ComfyFeet alivian el dolor de la fascitis plantar y la neuropatía",
            ["Shopping"], "https://serenivida.mx/products/plantillas", "saude_dor_articular",
        ),
        (
            "Thicker-looking hair starts at the scalp. Try Rogaine to reactivate follicles",
            ["Product/service"], "https://www.amazon.com/Rogaine-Minoxidil", "calvicie",
        ),
        (
            "Transforme seu cabelo! Escova alisadora 5 em 1, fios lisos e sem frizz",
            ["Digital Creator"], "https://megacerto.com/products/escova", "beleza_skincare",
        ),
    ],
)
def test_casos_reais(texto, pagina, url, esperado):
    r = classify(texto, pagina, url)
    assert r["category"] == esperado, r
    assert r["is_noise"] is False, r


# ------------------------------------------------------------------ aplicativo é ruído


@pytest.mark.parametrize(
    "url",
    [
        "http://itunes.apple.com/app/id6445905219",
        "https://apps.apple.com/br/app/x/id1",
        "https://play.google.com/store/apps/details?id=a.b",
        "https://api-ua.adapty.io/api/v1/attribution/click",
        "https://w2a.blinkdrama.life/v6/10/fb02.html?x=1",
        "https://huazxc.com/market/goodnovel/1?lpid=64016",
        "https://drama.reelshort.com/es/drama/6aa2",
        "https://www.nuwthlco.com/market/goodreels/t18-12-6/18?lpid=69401",
        "https://fb.netshort.com/netshort-h5-landing-page/wDyzgx.html",
        "https://betterme-pilates.com/es/first-page-generated?flow=2434",
    ],
)
def test_link_de_aplicativo_e_ruido(url):
    r = classify("Emagreça com o plano de dieta", url=url)
    assert r["is_noise"] is True and "Aplicativo" in r["noise_reason"]


def test_titulo_da_loja_de_apps_e_ruido():
    r = classify(["Assista agora", "DramaBox - Stream Drama Shorts App - App Store"])
    assert r["is_noise"] is True and "Aplicativo" in r["noise_reason"]


@pytest.mark.parametrize(
    "url",
    [
        "https://loja.com/products/apple-watch-strap",
        "https://myapplink.com/products/x",
        "https://loja.com/products/suporte?ref=play.google.com",
    ],
)
def test_loja_comum_nao_e_aplicativo(url):
    r = classify("Coleira para cachorro e gato", url=url)
    assert r["is_noise"] is False


def test_texto_que_cita_a_app_store_nao_e_aplicativo():
    r = classify("Balança inteligente para cachorro e gato, com app disponível na App Store e mais")
    assert r["is_noise"] is False
