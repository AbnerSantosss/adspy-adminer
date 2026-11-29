"""API de Produtos digitais (plano v7): ofertas por país, facetas, status e a tarefa em lotes.

Dados inseridos direto no banco de testes; a classificação vem de `classify_batch` ou é
gravada à mão em `creative_digital`."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select

from adspy.api.routes._shared import today
from adspy.digital import tasks
from adspy.digital.classify import VERSION
from adspy.jobs.scheduler import get_setting
from adspy.models import (
    Creative,
    CreativeDigital,
    CreativeSensitive,
    Job,
    LandingPage,
    Page,
    Product,
)

OFERTAS = "/api/digital/offers"
FACETAS = "/api/digital/facets"

_seq = {"n": 0}


def make_page(db, name="Página A", **kw) -> Page:
    _seq["n"] += 1
    page = Page(page_id=f"dp{_seq['n']}", name=name, **kw)
    db.add(page)
    db.flush()
    return page


def make_creative(db, page=None, **kw) -> Creative:
    _seq["n"] += 1
    page = page or make_page(db)
    dados = {
        "creative_key": f"dkey{_seq['n']}",
        "page_id": page.id,
        "display_format": "image",
        "destination": "site",
        "qualified": True,
        "countries": ["US"],
        "start_date": today() - timedelta(days=20),
        "body_text": "Texto do anúncio",
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def digital(db, creative, **kw) -> CreativeDigital:
    dados = {
        "creative_id": creative.id,
        "origin": "digital",
        "format": "ebook",
        "score": 80.0,
        "ebook_score": 80.0,
        "lang": "en",
        "platform": "Hotmart",
        "signals": ["Checkout na Hotmart"],
        "version": VERSION,
    }
    dados.update(kw)
    d = CreativeDigital(**dados)
    db.add(d)
    db.flush()
    return d


def dig(db, page=None, d=None, **kw) -> Creative:
    """Criativo já classificado como digital (`d` = campos de `creative_digital`)."""
    c = make_creative(db, page, **kw)
    digital(db, c, **(d or {}))
    return c


def make_landing(db, url="https://pay.hotmart.com/A1", **kw) -> LandingPage:
    _seq["n"] += 1
    dados = {"url_key": f"lp{_seq['n']}", "first_url": url, "domain": "pay.hotmart.com"}
    dados.update(kw)
    lp = LandingPage(**dados)
    db.add(lp)
    db.flush()
    return lp


def make_product(db, landing=None, **kw) -> Product:
    _seq["n"] += 1
    dados = {
        "product_key": f"prod{_seq['n']}",
        "domain": "pay.hotmart.com",
        "title": "Ebook 50 Receitas",
        "landing_page_id": landing.id if landing else None,
    }
    dados.update(kw)
    p = Product(**dados)
    db.add(p)
    db.flush()
    return p


# ------------------------------------------------------------------ país é filtro

def test_pais_vazio_ou_invalido_da_422(client, db_session):
    for pais in ("", "USA", "u1", "US,BR"):
        r = client.get(OFERTAS, params={"country": pais})
        assert r.status_code == 422, pais
    assert client.get(FACETAS, params={"country": "Brasil"}).status_code == 422


def test_pais_minusculo_e_aceito_e_vira_maiusculo(client, db_session):
    dig(db_session, countries=["BR"])
    db_session.commit()
    r = client.get(OFERTAS, params={"country": "br"})
    assert r.status_code == 200
    assert r.json()["country"] == "BR"
    assert r.json()["total"] == 1


def test_lista_mostra_so_o_pais_pedido(client, db_session):
    us = dig(db_session, countries=["US"], body_text="Oferta dos EUA")
    dig(db_session, countries=["BR"], body_text="Oferta do Brasil")
    db_session.commit()
    dados = client.get(OFERTAS, params={"country": "US"}).json()
    assert dados["total"] == 1
    assert [o["top_creative_id"] for o in dados["items"]] == [us.id]
    assert client.get(OFERTAS, params={"country": "FR"}).json()["total"] == 0


def test_inativo_e_ebook_score_baixo_ficam_de_fora(client, db_session):
    dig(db_session, is_active=False)
    dig(db_session, d={"ebook_score": 20.0})
    db_session.commit()
    assert client.get(OFERTAS).json()["total"] == 0
    assert client.get(OFERTAS, params={"min_ebook_score": 10}).json()["total"] == 1


# ------------------------------------------------------------------ agrupamento por oferta

def test_agrupa_por_produto_pagina_de_venda_e_anunciante(client, db_session):
    lp_prod = make_landing(db_session, title="Página do produto")
    produto = make_product(db_session, lp_prod, title="Ebook 50 Receitas", price=17,
                           currency="USD")
    pa, pb = make_page(db_session, "Anunciante A"), make_page(db_session, "Anunciante B")
    dig(db_session, pa, product_id=produto.id, landing_page_id=lp_prod.id, active_ads=3)
    dig(db_session, pb, product_id=produto.id, landing_page_id=lp_prod.id, active_ads=2)

    lp = make_landing(db_session, url="https://pay.kiwify.com.br/X", domain="pay.kiwify.com.br",
                      title="Guia do Sono", vsl_player="vturb")
    dig(db_session, landing_page_id=lp.id, d={"format": "guia", "platform": "Kiwify"})
    dig(db_session, landing_page_id=lp.id, d={"format": "guia", "platform": "Kiwify"})

    solto = make_page(db_session, "Página sem link")
    dig(db_session, solto, title="Desafio de 21 dias", d={"format": "desafio", "platform": None})
    db_session.commit()

    dados = client.get(OFERTAS, params={"sort": "ativos"}).json()
    assert dados["total"] == 3
    por_chave = {o["key"]: o for o in dados["items"]}
    assert set(por_chave) == {f"p:{produto.id}", f"l:{lp.id}", f"g:{solto.id}"}

    p = por_chave[f"p:{produto.id}"]
    assert p["title"] == "Ebook 50 Receitas"
    assert p["creatives"] == 2
    assert p["advertisers"] == 2
    assert p["active_ads"] == 5
    assert p["product"]["id"] == produto.id
    assert p["price"] == 17
    assert p["currency"] == "USD"
    assert dados["items"][0]["key"] == f"p:{produto.id}"  # mais anúncios ativos primeiro

    l_ = por_chave[f"l:{lp.id}"]
    assert l_["title"] == "Guia do Sono"
    assert l_["format"] == "guia"
    assert l_["platform"] == "Kiwify"
    assert l_["has_vsl"] is True
    assert l_["landing"]["id"] == lp.id

    g = por_chave[f"g:{solto.id}"]
    assert g["page"]["name"] == "Página sem link"
    assert g["format"] == "desafio"


def test_oferta_traz_pontuacao_velocidade_e_textos(client, db_session):
    pagina = make_page(db_session)
    for _ in range(3):
        dig(db_session, make_page(db_session), d={"format": "receita", "ebook_score": 90.0},
            body_text="Get 50 gelatin recipes to slim down fast. Instant access in PDF.",
            active_ads=8, first_seen_at=func.now() - timedelta(days=2))
    dig(db_session, pagina, d={"format": "receita", "ebook_score": 90.0}, active_ads=8)
    db_session.commit()

    o = client.get(OFERTAS).json()["items"]
    assert len(o) >= 1
    oferta = max(o, key=lambda x: x["model_score"])
    assert 0 <= oferta["model_score"] <= 100
    assert oferta["speed"] in ("rapido", "medio", "dificil")
    assert oferta["ebook_idea"].startswith("Ebook de receitas")
    assert isinstance(oferta["reasons"], list) and oferta["reasons"]
    assert oferta["countries"] == ["US"]
    assert oferta["days_active"] == 20


def test_filtros_de_formato_plataforma_origem_e_busca(client, db_session):
    dig(db_session, d={"format": "guia", "platform": "Kiwify"}, body_text="Guia do sono")
    dig(db_session, d={"format": "receita", "platform": "ClickBank"}, body_text="Keto recipes")
    dig(db_session, d={"origin": "angulo", "format": "receita", "platform": None},
        body_text="Pink salt trick")
    db_session.commit()

    def total(**p):
        return client.get(OFERTAS, params=p).json()["total"]

    assert total(format="guia") == 1
    assert total(format=["guia", "receita"]) == 3
    assert total(platform="ClickBank") == 1
    assert total(origin="angulo") == 1
    assert total(origin="digital") == 2
    assert total(q="keto") == 1
    assert total(lang="en") == 3
    assert total(lang="pt") == 0


def test_preco_maximo_em_reais_mantem_quem_nao_tem_preco(client, db_session):
    barato = make_product(db_session, price=19, currency="BRL", price_brl=19)
    caro = make_product(db_session, price=497, currency="BRL", price_brl=497)
    dig(db_session, product_id=barato.id)
    dig(db_session, product_id=caro.id)
    dig(db_session)  # sem preço conhecido
    db_session.commit()
    dados = client.get(OFERTAS, params={"max_price_brl": 100}).json()
    chaves = {o["key"] for o in dados["items"]}
    assert f"p:{barato.id}" in chaves
    assert f"p:{caro.id}" not in chaves
    assert dados["total"] == 2


def test_paginacao_e_tamanho_maximo(client, db_session):
    for _ in range(5):
        dig(db_session)
    db_session.commit()
    dados = client.get(OFERTAS, params={"page_size": 2, "page": 3}).json()
    assert dados["total"] == 5
    assert len(dados["items"]) == 1
    assert client.get(OFERTAS, params={"page_size": 61}).status_code == 422
    assert client.get(OFERTAS, params={"sort": "outro"}).status_code == 422
    for ordem in ("modelar", "crescimento", "recentes", "anunciantes", "ativos"):
        assert client.get(OFERTAS, params={"sort": ordem}).status_code == 200, ordem


# ------------------------------------------------------------------ facetas

def test_facetas_contam_dentro_do_pais_e_listam_todos_os_paises(client, db_session):
    lp = make_landing(db_session)
    dig(db_session, landing_page_id=lp.id, countries=["US", "GB"], d={"format": "guia"})
    dig(db_session, landing_page_id=lp.id, countries=["US"], d={"format": "guia"})
    dig(db_session, countries=["US"], d={"format": "receita", "platform": "ClickBank"})
    dig(db_session, countries=["BR"], d={"format": "plano", "lang": "pt"})
    dig(db_session, countries=["GLOBAL"], d={"format": "app"})
    db_session.commit()

    f = client.get(FACETAS, params={"country": "US"}).json()
    assert f["country"] == "US"
    assert f["total_creatives"] == 3
    assert f["total_offers"] == 2
    formatos = {v["value"]: v["count"] for v in f["formats"]}
    assert formatos == {"guia": 1, "receita": 1}
    assert {v["value"] for v in f["platforms"]} == {"Hotmart", "ClickBank"}
    assert {v["value"]: v["count"] for v in f["origins"]} == {"digital": 2}
    paises = {c["country"]: c for c in f["countries"]}
    assert set(paises) == {"US", "GB", "BR"}  # GLOBAL não é país
    assert paises["US"]["creatives"] == 3
    assert paises["US"]["offers"] == 2
    assert paises["GB"]["offers"] == 1


def test_facetas_de_nicho_vem_da_classificacao_sensivel(client, db_session):
    c = dig(db_session, d={"origin": "angulo", "format": "receita"})
    db_session.add(CreativeSensitive(
        creative_id=c.id, niches=["emagrecimento"], subniches=[], score=0.9,
        status="sensivel", lexicon_version=1, primary_niche="emagrecimento",
    ))
    db_session.commit()
    f = client.get(FACETAS).json()
    assert f["niches"] == [{"value": "emagrecimento", "count": 1}]
    o = client.get(OFERTAS, params={"niche": "emagrecimento"}).json()
    assert o["total"] == 1
    assert o["items"][0]["niche"] == "emagrecimento"
    assert "secar" in (o["items"][0]["ebook_idea"] or "")


# ------------------------------------------------------------------ status, backfill e tarefa

def test_backfill_enfileira_uma_vez_so(client, db_session):
    r1 = client.post("/api/digital/backfill").json()
    assert r1["enqueued"] is True and r1["job_id"]
    r2 = client.post("/api/digital/backfill", params={"full": "true"}).json()
    assert r2 == {"enqueued": False, "job_id": None}
    jobs = db_session.scalars(select(Job).where(Job.kind == tasks.KIND)).all()
    assert len(jobs) == 1
    assert jobs[0].queue == tasks.QUEUE
    assert jobs[0].payload["after_id"] == 0
    st = client.get("/api/digital/status").json()
    assert st["running"] is True


def test_status_sem_nada_classificado(client, db_session):
    make_creative(db_session)
    db_session.commit()
    st = client.get("/api/digital/status").json()
    assert st == {"classified": 0, "pending": 1, "running": False, "last_run_at": None}


def test_tarefa_classifica_grava_e_apaga_quem_deixou_de_pontuar(db_session):
    lp = make_landing(db_session, title="21-Day Meal Plan", info_platform="Hotmart")
    bom = make_creative(
        db_session, landing_page_id=lp.id, link_url="https://pay.hotmart.com/A1",
        body_text="Get the 21-day meal plan in PDF. Instant access for only $17!",
    )
    ruim = make_creative(db_session, body_text="Filtered shower head. 3 FREE GIFTS today!")
    digital(db_session, ruim)  # linha antiga que não vale mais
    db_session.commit()

    tasks.digital_classify(db_session, {"after_id": 0, "batch": 100, "full": True})
    db_session.commit()

    linhas = {d.creative_id: d for d in db_session.scalars(select(CreativeDigital))}
    assert set(linhas) == {bom.id}
    assert linhas[bom.id].origin == "digital"
    assert linhas[bom.id].platform == "Hotmart"
    assert linhas[bom.id].version == VERSION
    estado = get_setting(db_session, tasks.SETTING_KEY, {})
    assert estado["version"] == VERSION
    assert estado["last_id"] == ruim.id
    assert estado["last_run_at"]
    # lote incompleto: não enfileira o próximo
    assert db_session.scalar(select(func.count()).select_from(Job)) == 0

    st = tasks.digital_status(db_session)
    assert st["classified"] == 1
    assert st["pending"] == 0
    assert st["last_run_at"] is not None


def test_tarefa_em_lote_cheio_enfileira_o_proximo_e_incremental_retoma(db_session):
    for _ in range(3):
        make_creative(db_session, body_text="Ebook with 30 easy recipes. Instant access.")
    db_session.commit()
    ids = sorted(db_session.scalars(select(Creative.id)))

    ultimo, vistos, pontuaram = tasks.classify_batch(db_session, 0, batch=2)
    assert (ultimo, vistos, pontuaram) == (ids[1], 2, 2)

    tasks.digital_classify(db_session, {"after_id": 0, "batch": 100, "full": False})
    db_session.commit()
    assert get_setting(db_session, tasks.SETTING_KEY, {})["last_id"] == ids[-1]

    novo = make_creative(db_session, body_text="Free PDF guide with 20 recipes. Download now.")
    db_session.commit()
    assert tasks.digital_status(db_session)["pending"] == 1
    # incremental: começa depois do último visto e só olha o novo
    tasks.digital_classify(db_session, {"after_id": 0, "batch": 100, "full": False})
    db_session.commit()
    assert get_setting(db_session, tasks.SETTING_KEY, {})["last_id"] == novo.id
    assert db_session.scalar(select(func.count()).select_from(CreativeDigital)) == 4


def test_handler_reenfileira_quando_o_lote_vem_cheio(db_session):
    pagina = make_page(db_session)
    for _ in range(101):  # o lote mínimo é 100
        make_creative(db_session, pagina)
    db_session.commit()
    ids = sorted(db_session.scalars(select(Creative.id)))

    tasks.digital_classify(db_session, {"after_id": 0, "batch": 100, "full": True})
    db_session.commit()
    job = db_session.scalar(select(Job).where(Job.kind == tasks.KIND))
    assert job is not None
    assert job.payload == {"after_id": ids[99], "batch": 100, "full": True}
    assert get_setting(db_session, tasks.SETTING_KEY, {})["last_run_at"] is None


def test_handler_registrado():
    from adspy.jobs.handlers import HANDLERS

    assert tasks.KIND in HANDLERS
