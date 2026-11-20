"""API de criativos: filtros, ordenação, paginação, dossiê e PATCH. Dados inseridos direto."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from adspy.api.routes.creatives import today
from adspy.models import (
    Ad,
    Creative,
    CreativeSnapshot,
    LandingPage,
    MediaAsset,
    Page,
    Product,
)

_seq = {"n": 0}


def make_page(db, name="Loja A", page_id=None) -> Page:
    _seq["n"] += 1
    page = Page(page_id=page_id or f"p{_seq['n']}", name=name)
    db.add(page)
    db.flush()
    return page


def make_creative(db, page=None, **kw) -> Creative:
    _seq["n"] += 1
    page = page or make_page(db)
    dados = {
        "creative_key": f"key{_seq['n']}",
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


def ids(resp) -> list[int]:
    assert resp.status_code == 200, resp.text
    return [i["id"] for i in resp.json()["items"]]


# ------------------------------------------------------------------ lista


def test_lista_vazia(client):
    resp = client.get("/api/creatives")
    assert resp.status_code == 200
    assert resp.json() == {"items": [], "total": 0, "page": 1, "page_size": 40}


def test_padrao_so_qualificados_e_ativos(client, db_session):
    ok = make_creative(db_session)
    make_creative(db_session, qualified=False, destination="whatsapp")
    make_creative(db_session, is_active=False)
    db_session.commit()
    assert ids(client.get("/api/creatives")) == [ok.id]


def test_include_unqualified_e_destino(client, db_session):
    site = make_creative(db_session)
    zap = make_creative(db_session, qualified=False, destination="whatsapp")
    social = make_creative(db_session, qualified=False, destination="social")
    db_session.commit()
    todos = ids(client.get("/api/creatives?include_unqualified=true"))
    assert sorted(todos) == sorted([site.id, zap.id, social.id])
    assert ids(client.get("/api/creatives?include_unqualified=true&destination=whatsapp")) == [
        zap.id
    ]
    # "all" (o que a interface manda) equivale a não filtrar
    assert len(ids(client.get("/api/creatives?include_unqualified=true&destination=all"))) == 3


def test_status_active_inactive_all(client, db_session):
    a = make_creative(db_session)
    b = make_creative(db_session, is_active=False)
    db_session.commit()
    assert ids(client.get("/api/creatives?status=inactive")) == [b.id]
    assert sorted(ids(client.get("/api/creatives?status=all"))) == sorted([a.id, b.id])
    assert client.get("/api/creatives?status=xyz").status_code == 422


def test_busca_texto_sem_diferenciar_maiusculas_e_com_varias_palavras(client, db_session):
    a = make_creative(db_session, body_text="Frete GRÁTIS para todo o Brasil", title="Tênis")
    b = make_creative(db_session, body_text="Pague na entrega", title="Relógio frete")
    c = make_creative(db_session, body_text="Desconto de 50% hoje")
    db_session.commit()
    assert sorted(ids(client.get("/api/creatives?q=frete"))) == sorted([a.id, b.id])
    assert ids(client.get("/api/creatives?q=FRETE grátis")) == [a.id]
    # % e _ valem como texto, não como curinga
    assert ids(client.get("/api/creatives?q=50%25")) == [c.id]
    assert ids(client.get("/api/creatives?q=%25")) == [c.id]
    assert ids(client.get("/api/creatives?q=zzz")) == []


def test_filtro_pais_formato_selo_e_pagina(client, db_session):
    pagina = make_page(db_session, "Loja X")
    a = make_creative(db_session, pagina, countries=["BR", "PT"], display_format="VIDEO",
                      badge="campeao")
    b = make_creative(db_session, countries=["US"], display_format="image", badge="teste")
    c = make_creative(db_session, countries=["MX"], display_format="carousel", badge="validado")
    db_session.commit()
    assert ids(client.get("/api/creatives?country=pt")) == [a.id]
    assert sorted(ids(client.get("/api/creatives?country=US&country=MX"))) == sorted([b.id, c.id])
    assert sorted(ids(client.get("/api/creatives?country=US,MX"))) == sorted([b.id, c.id])
    assert len(ids(client.get("/api/creatives?country=ALL"))) == 3
    assert ids(client.get("/api/creatives?format=video")) == [a.id]
    assert sorted(ids(client.get("/api/creatives?format=image&format=carousel"))) == sorted(
        [b.id, c.id]
    )
    assert ids(client.get("/api/creatives?badge=campeao")) == [a.id]
    assert sorted(ids(client.get("/api/creatives?badge=teste&badge=validado"))) == sorted(
        [b.id, c.id]
    )
    assert ids(client.get(f"/api/creatives?page_id={pagina.id}")) == [a.id]


def test_filtros_numericos(client, db_session):
    antigo = make_creative(db_session, start_date=today() - timedelta(days=40), active_ads=5,
                           replicas=3, favorite=True)
    medio = make_creative(db_session, start_date=today() - timedelta(days=10), active_ads=2)
    novo = make_creative(db_session, start_date=today() - timedelta(days=2), active_ads=1)
    db_session.commit()
    assert ids(client.get("/api/creatives?min_days=30")) == [antigo.id]
    assert sorted(ids(client.get("/api/creatives?max_days=10"))) == sorted([medio.id, novo.id])
    assert sorted(ids(client.get("/api/creatives?min_active_ads=2"))) == sorted(
        [antigo.id, medio.id]
    )
    assert sorted(ids(client.get("/api/creatives?min_ads=2"))) == sorted([antigo.id, medio.id])
    assert ids(client.get("/api/creatives?min_replicas=2")) == [antigo.id]
    assert ids(client.get("/api/creatives?favorite=true")) == [antigo.id]
    assert client.get("/api/creatives?min_days=-1").status_code == 422


def test_ordenacao(client, db_session):
    a = make_creative(db_session, score=50, start_date=today() - timedelta(days=30),
                      active_ads=1, replicas=9)
    b = make_creative(db_session, score=90, start_date=today() - timedelta(days=5),
                      active_ads=7, replicas=1)
    c = make_creative(db_session, score=70, start_date=today() - timedelta(days=15),
                      active_ads=3, replicas=4)
    sem_data = make_creative(db_session, score=10, start_date=None, active_ads=2, replicas=2)
    db_session.commit()

    def ordem(sort):
        return ids(client.get(f"/api/creatives?sort={sort}"))

    assert ordem("score") == [b.id, c.id, a.id, sem_data.id]
    assert ordem("newest") == [b.id, c.id, a.id, sem_data.id]  # sem data vai para o fim
    assert ordem("days") == [a.id, c.id, b.id, sem_data.id]
    assert ordem("active_ads") == [b.id, c.id, sem_data.id, a.id]
    assert ordem("replicas") == [a.id, c.id, sem_data.id, b.id]
    assert ordem("growth") == ordem("score")  # ainda sem série de crescimento
    assert client.get("/api/creatives").json()["items"][0]["id"] == b.id  # padrão: score
    assert client.get("/api/creatives?sort=banana").status_code == 422


def test_paginacao(client, db_session):
    criados = [make_creative(db_session, score=s) for s in (10, 20, 30, 40, 50)]
    db_session.commit()
    esperado = [c.id for c in sorted(criados, key=lambda c: -c.score)]
    p1 = client.get("/api/creatives?page_size=2&page=1").json()
    p3 = client.get("/api/creatives?page_size=2&page=3").json()
    p9 = client.get("/api/creatives?page_size=2&page=9").json()
    assert (p1["total"], p1["page"], p1["page_size"]) == (5, 1, 2)
    assert [i["id"] for i in p1["items"]] == esperado[:2]
    assert [i["id"] for i in p3["items"]] == esperado[4:]
    assert p9["items"] == [] and p9["total"] == 5


def test_limites_de_paginacao_devolvem_422_em_portugues(client):
    for qs in ("page_size=101", "page_size=0", "page=0"):
        resp = client.get(f"/api/creatives?{qs}")
        assert resp.status_code == 422
        assert resp.json()["detail"].startswith("Dados inválidos")
    assert client.get("/api/creatives?page_size=100").status_code == 200


def test_campos_do_cartao(client, db_session):
    pagina = make_page(db_session, "Varejo Original", page_id="12345")
    produto = Product(product_key="loja.com/p/x", domain="loja.com.br", title="Óculos",
                      price=99.9, currency="BRL")
    db_session.add(produto)
    db_session.flush()
    funil = LandingPage(url_key="loja.com.br/p/x", first_url="https://loja.com.br/p/x",
                        domain="loja.com.br", checkout="Yampi")
    db_session.add(funil)
    db_session.flush()
    c = make_creative(
        db_session, pagina, product_id=produto.id, landing_page_id=funil.id,
        link_url="https://checkout.loja.com.br/p/x?utm=1", title="Título", cta_text="Comprar",
        start_date=today() - timedelta(days=21), score=77.5, badge="campeao",
        confidence="alta", active_ads=4, peak_active_ads=6, replicas=3, countries=["BR", "PT"],
        favorite=True,
    )
    db_session.commit()

    item = client.get("/api/creatives").json()["items"][0]
    assert item["id"] == c.id
    assert item["page"] == {"id": pagina.id, "page_id": "12345", "name": "Varejo Original",
                            "like_count": None, "categories": []}
    assert item["product"] == {"id": produto.id, "title": "Óculos", "domain": "loja.com.br",
                               "price": 99.9, "currency": "BRL", "checkout": "Yampi",
                               "temperature": 0.0, "image_url": None}
    assert item["domain"] == "loja.com.br"  # domínio registrável, sem subdomínio
    assert item["days_active"] == 21
    assert item["start_date"] == (today() - timedelta(days=21)).isoformat()
    assert item["score"] == 77.5 and isinstance(item["score"], float)
    assert (item["badge"], item["confidence"]) == ("campeao", "alta")
    assert (item["active_ads"], item["peak_active_ads"], item["replicas"]) == (4, 6, 3)
    assert item["countries"] == ["BR", "PT"]
    assert item["qualified"] is True and item["is_active"] is True
    assert item["favorite"] is True and item["not_champion"] is False
    assert item["creative_key"] == c.creative_key
    assert item["destination"] == "site"
    for campo in ("body_text", "title", "cta_text", "link_url", "display_format", "media_status",
                  "first_seen_at", "last_seen_at", "thumb_url"):
        assert campo in item


def test_dias_ativos_sem_data_de_inicio_e_sem_link(client, db_session):
    make_creative(db_session, start_date=None, link_url=None, destination="sem_link",
                  qualified=False)
    db_session.commit()
    item = client.get("/api/creatives?include_unqualified=true").json()["items"][0]
    assert item["days_active"] is None
    assert item["domain"] is None
    assert item["product"] is None


def test_thumb_url_so_quando_a_miniatura_esta_pronta(client, db_session):
    pronta = make_creative(db_session, score=3)
    pendente = make_creative(db_session, score=2)
    expirada = make_creative(db_session, score=1)
    db_session.add_all([
        MediaAsset(creative_id=pronta.id, kind="thumb", position=0, status="ok",
                   path=f"thumbs/{pronta.id}.webp"),
        MediaAsset(creative_id=pendente.id, kind="thumb", position=0, status="pending",
                   source_url="https://x/y.jpg"),
        MediaAsset(creative_id=expirada.id, kind="thumb", position=0, status="expired",
                   source_url="https://x/z.jpg"),
        # outra mídia do mesmo criativo não vira miniatura
        MediaAsset(creative_id=pendente.id, kind="video", position=0, status="ok",
                   path="v/1.mp4"),
    ])
    db_session.commit()
    por_id = {i["id"]: i for i in client.get("/api/creatives").json()["items"]}
    assert por_id[pronta.id]["thumb_url"] == f"/media/thumbs/{pronta.id}.webp"
    assert por_id[pendente.id]["thumb_url"] is None
    assert por_id[expirada.id]["thumb_url"] is None
    assert client.get("/api/creatives").json()["total"] == 3  # o join não duplica linhas


# ------------------------------------------------------------------ dossiê


def test_dossie_traz_todos_os_blocos(client, db_session):
    pagina = make_page(db_session, "Loja Dossiê")
    outra_pagina = make_page(db_session, "Copiadora")
    produto = Product(product_key="d.com/p/y", domain="d.com", title="Produto Y", price=10)
    db_session.add(produto)
    db_session.flush()
    funil = LandingPage(url_key="d.com/p/y", first_url="https://d.com/p/y", domain="d.com",
                        checkout="Kiwify", store_platform="Shopify")
    db_session.add(funil)
    db_session.flush()
    c = make_creative(db_session, pagina, product_id=produto.id, landing_page_id=funil.id,
                      media_cluster_id=500, score_breakdown={"longevity": 20}, score=60,
                      link_description="desc", caption="d.com", platforms=["FACEBOOK"])
    irmao = make_creative(db_session, pagina, score=40)
    replica = make_creative(db_session, outra_pagina, media_cluster_id=500, score=30)
    estranho = make_creative(db_session, outra_pagina, score=20)
    hoje = today()
    db_session.add_all([
        MediaAsset(creative_id=c.id, kind="thumb", position=0, status="ok",
                   path=f"thumbs/{c.id}.webp", width=480, height=270, bytes=1234),
        MediaAsset(creative_id=c.id, kind="video", position=0, status="pending",
                   source_url="https://cdn/v.mp4"),
        CreativeSnapshot(creative_id=c.id, day=hoje, is_active=True, active_ads=3),
        CreativeSnapshot(creative_id=c.id, day=hoje - timedelta(days=1), is_active=True,
                         active_ads=2),
        Ad(ad_archive_id="A1", creative_id=c.id, page_id=pagina.id, is_active=True,
           start_date=hoje - timedelta(days=5), raw={}),
        Ad(ad_archive_id="A2", creative_id=c.id, page_id=pagina.id, is_active=False,
           start_date=hoje - timedelta(days=9), end_date=hoje - timedelta(days=1), raw={}),
    ])
    db_session.commit()

    resp = client.get(f"/api/creatives/{c.id}")
    assert resp.status_code == 200, resp.text
    d = resp.json()
    assert set(d) == {"creative", "page", "product", "landing_page", "media", "snapshots",
                      "analysis", "siblings", "replicas", "collections", "ads", "reach",
                      "sensitive"}
    assert d["sensitive"] is None  # plano v5: sem classificação dos nichos sensíveis
    assert d["creative"]["id"] == c.id
    assert d["creative"]["score_breakdown"] == {"longevity": 20}
    assert d["creative"]["caption"] == "d.com" and d["creative"]["platforms"] == ["FACEBOOK"]
    assert d["page"]["name"] == "Loja Dossiê"
    assert d["product"]["title"] == "Produto Y"
    assert d["landing_page"]["checkout"] == "Kiwify"
    media = {m["kind"]: m for m in d["media"]}
    assert media["thumb"]["url"] == f"/media/thumbs/{c.id}.webp"
    assert media["thumb"]["width"] == 480
    assert media["video"]["url"] is None and media["video"]["status"] == "pending"
    assert [s["day"] for s in d["snapshots"]] == [
        (hoje - timedelta(days=1)).isoformat(), hoje.isoformat()
    ]
    assert d["analysis"] is None
    assert [s["id"] for s in d["siblings"]] == [irmao.id]  # mesma página, sem o próprio
    assert [r["id"] for r in d["replicas"]] == [replica.id]  # mesmo cluster, sem o próprio
    assert estranho.id not in {r["id"] for r in d["replicas"] + d["siblings"]}
    assert d["collections"] == []
    assert [a["ad_archive_id"] for a in d["ads"]] == ["A1", "A2"]  # mais recente primeiro
    assert d["ads"][1]["end_date"] == (hoje - timedelta(days=1)).isoformat()
    assert set(d["ads"][0]) == {"ad_archive_id", "start_date", "end_date", "is_active",
                                "impressions_text", "total_active_time_s", "target_countries"}


def test_dossie_de_criativo_simples_tem_blocos_vazios(client, db_session):
    c = make_creative(db_session)
    db_session.commit()
    d = client.get(f"/api/creatives/{c.id}").json()
    assert d["product"] is None and d["landing_page"] is None and d["analysis"] is None
    assert d["media"] == d["snapshots"] == d["siblings"] == d["replicas"] == d["ads"] == []


def test_dossie_limita_irmaos_a_24(client, db_session):
    pagina = make_page(db_session)
    c = make_creative(db_session, pagina)
    for _ in range(30):
        make_creative(db_session, pagina)
    db_session.commit()
    assert len(client.get(f"/api/creatives/{c.id}").json()["siblings"]) == 24


def test_dossie_inexistente_404_em_portugues(client):
    resp = client.get("/api/creatives/999")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Criativo não encontrado."}
    assert client.get("/api/creatives/abc").status_code == 422


# ------------------------------------------------------------------ PATCH


def test_patch_favorito_e_nao_campeao(client, db_session):
    c = make_creative(db_session)
    db_session.commit()
    r1 = client.patch(f"/api/creatives/{c.id}", json={"favorite": True})
    assert r1.status_code == 200
    assert r1.json()["favorite"] is True and r1.json()["not_champion"] is False
    r2 = client.patch(f"/api/creatives/{c.id}", json={"not_champion": True, "favorite": False})
    assert r2.json()["favorite"] is False and r2.json()["not_champion"] is True
    db_session.refresh(c)
    assert c.favorite is False and c.not_champion is True


def test_patch_erros(client, db_session):
    c = make_creative(db_session)
    db_session.commit()
    vazio = client.patch(f"/api/creatives/{c.id}", json={})
    assert vazio.status_code == 422 and "favorite" in vazio.json()["detail"]
    assert client.patch("/api/creatives/999", json={"favorite": True}).status_code == 404
    assert client.patch(f"/api/creatives/{c.id}", json={"favorite": "talvez"}).status_code == 422


@pytest.mark.parametrize("campo", ["score", "badge", "qualified"])
def test_patch_ignora_campos_que_nao_sao_editaveis(client, db_session, campo):
    c = make_creative(db_session, score=10, badge="teste")
    db_session.commit()
    resp = client.patch(f"/api/creatives/{c.id}", json={"favorite": True, campo: 99})
    assert resp.status_code == 200
    db_session.refresh(c)
    assert float(c.score) == 10 and c.badge == "teste" and c.qualified is True


def test_datas_saem_em_iso_8601(client, db_session):
    c = make_creative(db_session)
    db_session.commit()
    item = client.get("/api/creatives").json()["items"][0]
    datetime.fromisoformat(item["first_seen_at"])
    assert item["id"] == c.id
