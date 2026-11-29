"""Aba "Para modelar" (`GET /modelable`): elegibilidade, nota, um por produto, filtros e ordem."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from adspy.api.routes.creatives import today
from adspy.models import (
    Creative,
    CreativeAnalysis,
    CreativeSensitive,
    LandingPage,
    Page,
    Product,
)

_seq = {"n": 0}

TEXTO_LONGO = "Texto do anúncio com mais de quarenta letras para contar ponto"


def make_page(db, name="Loja A") -> Page:
    _seq["n"] += 1
    page = Page(page_id=f"p{_seq['n']}", name=name)
    db.add(page)
    db.flush()
    return page


def make_landing(db, **kw) -> LandingPage:
    _seq["n"] += 1
    n = _seq["n"]
    dados = {
        "url_key": f"loja{n}.com/p",
        "first_url": f"https://loja{n}.com/p",
        "domain": f"loja{n}.com",
    }
    dados.update(kw)
    lp = LandingPage(**dados)
    db.add(lp)
    db.flush()
    return lp


def make_product(db, **kw) -> Product:
    _seq["n"] += 1
    n = _seq["n"]
    dados = {"product_key": f"prod{n}", "domain": f"loja{n}.com", "title": f"Produto {n}"}
    dados.update(kw)
    p = Product(**dados)
    db.add(p)
    db.flush()
    return p


def make_creative(db, page=None, **kw) -> Creative:
    _seq["n"] += 1
    page = page or make_page(db)
    dados = {
        "creative_key": f"key{_seq['n']}",
        "page_id": page.id,
        "display_format": "VIDEO",  # como a Meta grava (maiúsculo)
        "destination": "site",
        "qualified": True,
        "countries": ["BR"],
        "start_date": today() - timedelta(days=10),
        "body_text": "Texto curto",
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def make_analysis(db, creative, transcript="fala do vídeo", anatomy=None) -> CreativeAnalysis:
    a = CreativeAnalysis(creative_id=creative.id, transcript=transcript, anatomy=anatomy)
    db.add(a)
    db.flush()
    return a


def completo(db, **kw) -> Creative:
    """Criativo com tudo na mão: campeão, crescendo, copiado, vídeo arquivado, transcrito, página
    de venda lida."""
    lp = make_landing(db, status="ok", price=97, currency="BRL", store_platform="shopify")
    dados = {
        "score": 80,
        "badge": "campeao",
        "replicas": 3,
        "growth_72h_delta": 2,
        "media_status": "full",
        "body_text": TEXTO_LONGO,
        "landing_page_id": lp.id,
    }
    dados.update(kw)
    c = make_creative(db, **dados)
    make_analysis(db, c, anatomy={"hook": "x"})
    return c


def ids(resp) -> list[int]:
    assert resp.status_code == 200, resp.text
    return [i["id"] for i in resp.json()["items"]]


# --------------------------------------------------------------------------- lista


def test_lista_vazia(client):
    resp = client.get("/api/modelable")
    assert resp.status_code == 200
    assert resp.json() == {
        "items": [], "total": 0, "ready_total": 0, "page": 1, "page_size": 24, "blocked_hidden": 0,
        "seen_days": 7, "unconfirmed_total": 0,
    }


def test_so_ativo_qualificado_e_nao_descartado(client, db_session):
    bom = make_creative(db_session)
    make_creative(db_session, is_active=False)
    make_creative(db_session, qualified=False)
    make_creative(db_session, not_champion=True)
    db_session.commit()

    assert ids(client.get("/api/modelable")) == [bom.id]


# --------------------------------------------------------------------------- nota


def test_nota_maxima_com_tudo_na_mao(client, db_session):
    c = completo(db_session)
    db_session.commit()

    item = client.get("/api/modelable").json()["items"][0]
    assert item["id"] == c.id
    # vende: 80×0,35 = 28 + campeão 15 + crescendo 5 + réplicas 5 = 53
    # modelar: vídeo 8 + arquivado 8 + transcrito 6 + anatomia 4 + página 5 + preço 3
    #          + funil 4 + texto 2 = 40
    assert item["modeling_score"] == 93
    assert item["modeling_breakdown"]["sale"] == 53
    assert item["modeling_breakdown"]["modeling"] == 40
    assert item["modeling_breakdown"]["missing"] == []
    assert "vídeo arquivado" in item["modeling_breakdown"]["reasons"]
    assert "selo campeão" in item["modeling_breakdown"]["reasons"]
    assert item["ready"] is True
    assert item["has_transcript"] is True
    assert item["has_analysis"] is True


def test_nota_minima_e_o_que_falta(client, db_session):
    c = make_creative(db_session, display_format="IMAGE", body_text="curto")
    db_session.commit()

    item = client.get("/api/modelable").json()["items"][0]
    assert item["id"] == c.id
    assert item["modeling_score"] == 4  # só o formato imagem
    assert item["modeling_breakdown"] == {
        "sale": 0,
        "modeling": 4,
        "reasons": [],
        "missing": ["analisar com a IA", "ler a página de venda"],
    }
    assert item["ready"] is False


def test_video_sem_arquivo_pede_arquivar_e_transcrever(client, db_session):
    make_creative(db_session, display_format="video")
    db_session.commit()

    item = client.get("/api/modelable").json()["items"][0]
    assert item["modeling_breakdown"]["missing"][:2] == ["arquivar o vídeo", "transcrever"]
    assert item["modeling_breakdown"]["reasons"] == ["é vídeo"]


def test_nota_em_sql_e_em_python_batem(client, db_session):
    """A ordem vem da conta em SQL; o número do cartão vem da conta em Python. Têm de ser iguais."""
    completo(db_session)
    completo(db_session, badge="ascensao", replicas=1, media_status="none")
    make_creative(db_session, score=55.5, badge="validado", growth_7d_pct=12.5)
    make_creative(db_session, display_format="image", body_text=TEXTO_LONGO)
    db_session.commit()

    itens = client.get("/api/modelable?sort=modeling").json()["items"]
    notas = [i["modeling_score"] for i in itens]
    assert notas == sorted(notas, reverse=True)
    for i in itens:
        assert i["modeling_score"] == min(
            100, i["modeling_breakdown"]["sale"] + i["modeling_breakdown"]["modeling"]
        )
    resp = client.get("/api/modelable?min_score=90")
    assert [i["modeling_score"] for i in resp.json()["items"]] == [93]


# --------------------------------------------------------------------------- um por produto


def test_um_criativo_por_produto_fica_o_de_maior_nota(client, db_session):
    prod = make_product(db_session)
    fraco = make_creative(db_session, product_id=prod.id, score=10)
    forte = make_creative(db_session, product_id=prod.id, score=70)
    solto = make_creative(db_session, score=5)
    db_session.commit()

    resp = client.get("/api/modelable")
    assert ids(resp) == [forte.id, solto.id]
    assert resp.json()["total"] == 2
    assert fraco.id not in ids(resp)


# --------------------------------------------------------------------------- filtros


def test_prontos_agora_e_contagem(client, db_session):
    pronto = completo(db_session)
    make_creative(db_session, media_status="full")  # sem transcrição
    make_creative(db_session)
    db_session.commit()

    tudo = client.get("/api/modelable").json()
    assert (tudo["total"], tudo["ready_total"]) == (3, 1)
    so_prontos = client.get("/api/modelable?ready=true").json()
    assert [i["id"] for i in so_prontos["items"]] == [pronto.id]
    assert (so_prontos["total"], so_prontos["ready_total"]) == (1, 1)


def test_filtro_de_mercado_formato_texto_e_dias(client, db_session):
    br = make_creative(db_session, countries=["BR"], body_text="Cinta modeladora")
    us = make_creative(db_session, countries=["US"], display_format="image")
    antigo = make_creative(
        db_session, countries=["BR"], start_date=today() - timedelta(days=40)
    )
    db_session.commit()

    assert set(ids(client.get("/api/modelable?country=BR"))) == {br.id, antigo.id}
    assert ids(client.get("/api/modelable?country=US")) == [us.id]
    assert ids(client.get("/api/modelable?format=image")) == [us.id]
    assert set(ids(client.get("/api/modelable?format=IMAGE,video"))) == {us.id, br.id, antigo.id}
    assert ids(client.get("/api/modelable?q=cinta")) == [br.id]
    assert ids(client.get("/api/modelable?min_days=30")) == [antigo.id]


def test_filtro_por_tipo_de_oferta(client, db_session):
    loja = make_landing(db_session, status="ok", store_platform="shopify")
    info = make_landing(db_session, status="ok", info_platform="hotmart")
    drop = make_creative(db_session, landing_page_id=loja.id)
    infoprod = make_creative(db_session, landing_page_id=info.id)
    sem_pagina = make_creative(db_session)
    db_session.commit()

    assert ids(client.get("/api/modelable?offer_type=dropshipping")) == [drop.id]
    assert ids(client.get("/api/modelable?offer_type=infoproduto")) == [infoprod.id]
    assert ids(client.get("/api/modelable?offer_type=outros")) == [sem_pagina.id]


def test_ordenacoes_e_paginacao(client, db_session):
    a = make_creative(db_session, score=30, start_date=today() - timedelta(days=60))
    b = make_creative(db_session, score=90, start_date=today() - timedelta(days=2))
    db_session.commit()

    assert ids(client.get("/api/modelable?sort=score")) == [b.id, a.id]
    assert ids(client.get("/api/modelable?sort=days")) == [a.id, b.id]
    assert ids(client.get("/api/modelable?sort=newest")) == [b.id, a.id]
    pagina = client.get("/api/modelable?page=2&page_size=1").json()
    assert (pagina["total"], len(pagina["items"]), pagina["page"]) == (2, 1, 2)
    assert client.get("/api/modelable?sort=x").status_code == 422
    assert client.get("/api/modelable?page_size=101").status_code == 422


# --------------------------------------------------------------------------- veredito


def classificar(db, creative, **kw) -> CreativeSensitive:
    """Linha de `creative_sensitive` do criativo (o que a regra dos nichos sensíveis gravou)."""
    dados = {
        "creative_id": creative.id,
        "niches": ["desempenho_masculino"],
        "subniches": [],
        "primary_niche": "desempenho_masculino",
        "score": 0.9,
        "status": "sensivel",
        "lexicon_version": 1,
    }
    dados.update(kw)
    cs = CreativeSensitive(**dados)
    db.add(cs)
    db.flush()
    return cs


def vereditos(resp) -> dict[int, dict]:
    assert resp.status_code == 200, resp.text
    return {i["id"]: i["verdict"] for i in resp.json()["items"]}


def test_nao_modelar_aparece_com_o_selo(client, db_session):
    """Nada fica escondido: a lista mostra todo tipo de anúncio e o filtro é opcional."""
    limpo = completo(db_session)
    bloqueado = completo(db_session)
    classificar(
        db_session, bloqueado, do_not_model=True, reg_risk="alto", risk_flags=["promessa_cura"]
    )

    resp = client.get("/api/modelable")
    assert sorted(ids(resp)) == sorted([limpo.id, bloqueado.id])
    corpo = resp.json()
    assert (corpo["total"], corpo["ready_total"], corpo["blocked_hidden"]) == (2, 2, 0)

    todos = client.get("/api/modelable", params={"verdict": "todos"})  # valor antigo: igual
    assert sorted(ids(todos)) == sorted([limpo.id, bloqueado.id])
    assert todos.json()["blocked_hidden"] == 0
    assert todos.json()["total"] == 2
    assert vereditos(resp)[bloqueado.id] == {
        "level": "nao", "label": "Não modelar", "reasons": ["promessa de cura"],
    }

    so_bloqueados = client.get("/api/modelable", params={"verdict": "nao"})
    assert ids(so_bloqueados) == [bloqueado.id]
    assert so_bloqueados.json()["blocked_hidden"] == 0
    assert ids(client.get("/api/modelable", params={"verdict": "pode"})) == [limpo.id]


def test_filtro_de_veredito_escolhe_o_melhor_criativo_do_nivel(client, db_session):
    """Sem filtro vale o melhor criativo do produto; com filtro, o melhor daquele nível."""
    produto = make_product(db_session)
    melhor = completo(db_session, product_id=produto.id, score=95)
    segundo = completo(db_session, product_id=produto.id, score=40)
    classificar(db_session, melhor, do_not_model=True, risk_flags=["desvio_pagina"])

    assert ids(client.get("/api/modelable")) == [melhor.id]
    assert ids(client.get("/api/modelable", params={"verdict": "pode"})) == [segundo.id]
    assert ids(client.get("/api/modelable", params={"verdict": "nao"})) == [melhor.id]


def test_niveis_e_motivos_no_cartao(client, db_session):
    sem_linha = completo(db_session)
    baixo = completo(db_session)
    classificar(db_session, baixo, reg_risk="baixo", funnel_type="loja")
    medio = completo(db_session)
    classificar(db_session, medio, reg_risk="medio", status="duvidoso")
    alto = completo(db_session)
    classificar(db_session, alto, reg_risk="alto", risk_flags=["glp1"])
    consulta = completo(db_session)
    classificar(db_session, consulta, reg_risk="baixo", funnel_type="telemedicina")
    remedio = completo(db_session, product_id=make_product(db_session, reg_risk="alto").id)

    v = vereditos(client.get("/api/modelable"))
    assert v[sem_linha.id] == {"level": "pode", "label": "Dá para modelar", "reasons": []}
    assert v[baixo.id]["level"] == "pode"
    # risco regulatório médio ou alto não muda mais o veredito, nem o do produto
    sem_motivo = {"level": "pode", "label": "Dá para modelar", "reasons": []}
    assert v[medio.id] == sem_motivo
    assert v[alto.id] == sem_motivo
    assert v[remedio.id] == sem_motivo
    assert v[consulta.id]["level"] == "cuidado"
    assert "telemedicina" in v[consulta.id]["reasons"][0]

    pode = client.get("/api/modelable", params={"verdict": "pode"})
    assert sorted(ids(pode)) == sorted([sem_linha.id, baixo.id, medio.id, alto.id, remedio.id])
    assert pode.json()["total"] == 5
    cuidado = client.get("/api/modelable", params={"verdict": "cuidado"})
    assert ids(cuidado) == [consulta.id]
    assert {x["level"] for x in vereditos(cuidado).values()} == {"cuidado"}


def test_prontos_agora_conta_o_nao_modelar(client, db_session):
    completo(db_session)
    bloqueado = completo(db_session)
    classificar(db_session, bloqueado, do_not_model=True)
    make_creative(db_session, score=50)  # não pronto

    corpo = client.get("/api/modelable").json()
    assert (corpo["total"], corpo["ready_total"], corpo["blocked_hidden"]) == (3, 2, 0)
    so_prontos = client.get("/api/modelable", params={"ready": "true"}).json()
    assert (so_prontos["total"], so_prontos["ready_total"]) == (2, 2)


def test_nada_fica_escondido_com_outros_filtros(client, db_session):
    video = completo(db_session)
    classificar(db_session, video, do_not_model=True)
    imagem = completo(db_session, display_format="IMAGE")
    classificar(db_session, imagem, do_not_model=True)

    tudo = client.get("/api/modelable").json()
    assert (tudo["total"], tudo["blocked_hidden"]) == (2, 0)
    so_imagem = client.get("/api/modelable", params={"format": "image"})
    assert ids(so_imagem) == [imagem.id] and so_imagem.json()["blocked_hidden"] == 0


def test_veredito_vai_nas_outras_grades(client, db_session):
    """A Biblioteca (`GET /creatives`) leva o mesmo veredito, sem esconder ninguém."""
    limpo = completo(db_session)
    bloqueado = completo(db_session)
    classificar(db_session, bloqueado, do_not_model=True, risk_flags=["celebridade"])

    resp = client.get("/api/creatives")
    v = vereditos(resp)
    assert v[limpo.id]["level"] == "pode"
    assert v[bloqueado.id] == {
        "level": "nao", "label": "Não modelar", "reasons": ["uso de pessoa pública"],
    }


def test_texto_conta_letras_e_nao_bytes(client, db_session):
    """39 letras com acento passam de 40 bytes e mesmo assim não pontuam; a nota do banco bate
    com a do cartão nos dois lados do corte e num texto bem longo."""
    curto = make_creative(db_session, score=50, body_text="ã" * 39)
    no_corte = make_creative(db_session, score=50, body_text="ã" * 40)
    longo = make_creative(db_session, score=50, body_text="texto " * 400)

    resp = client.get("/api/modelable", params={"min_score": 28})
    assert sorted(ids(resp)) == sorted([no_corte.id, longo.id])
    notas = {i["id"]: i["modeling_score"] for i in client.get("/api/modelable").json()["items"]}
    assert (notas[curto.id], notas[no_corte.id], notas[longo.id]) == (26, 28, 28)


# --------------------------------------------------------------------------- ativo confirmado


def test_so_entra_o_que_a_coleta_viu_nos_ultimos_dias(client, db_session):
    agora = datetime.now(UTC)
    visto = make_creative(db_session)
    semana = make_creative(db_session, last_seen_at=agora - timedelta(days=5))
    velho = make_creative(db_session, last_seen_at=agora - timedelta(days=20))
    db_session.commit()

    padrao = client.get("/api/modelable")
    assert sorted(ids(padrao)) == sorted([visto.id, semana.id])
    corpo = padrao.json()
    assert (corpo["total"], corpo["seen_days"], corpo["unconfirmed_total"]) == (2, 7, 1)

    dois = client.get("/api/modelable", params={"seen_days": 2})
    assert ids(dois) == [visto.id]
    assert dois.json()["unconfirmed_total"] == 2

    todos = client.get("/api/modelable", params={"seen_days": 0})
    assert sorted(ids(todos)) == sorted([visto.id, semana.id, velho.id])
    assert (todos.json()["seen_days"], todos.json()["unconfirmed_total"]) == (0, 0)
