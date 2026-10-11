"""Criativos: filtros de funil, campos novos do cartão, dossiê completo e ações."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from adspy.api.routes.creatives import today
from adspy.models import Competitor, Creative, Job, LandingPage, MediaAsset, Page, Product

_seq = {"n": 0}


def make_page(db, name="Loja", **kw) -> Page:
    _seq["n"] += 1
    p = Page(page_id=f"fp{_seq['n']}", name=name, **kw)
    db.add(p)
    db.flush()
    return p


def make_landing(db, **kw) -> LandingPage:
    _seq["n"] += 1
    dados = {
        "url_key": f"funil{_seq['n']}.com/p",
        "first_url": f"https://funil{_seq['n']}.com/p",
        "domain": f"funil{_seq['n']}.com",
    }
    dados.update(kw)
    lp = LandingPage(**dados)
    db.add(lp)
    db.flush()
    return lp


def make_creative(db, page=None, **kw) -> Creative:
    _seq["n"] += 1
    page = page or make_page(db)
    dados = {
        "creative_key": f"fk{_seq['n']}",
        "page_id": page.id,
        "display_format": "video",
        "destination": "site",
        "qualified": True,
        "countries": ["BR"],
        "start_date": today() - timedelta(days=10),
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def ids(resp) -> list[int]:
    assert resp.status_code == 200, resp.text
    return [i["id"] for i in resp.json()["items"]]


# ------------------------------------------------------------------ cartão


def test_cartao_traz_funil_temperatura_e_imagem_do_produto(client, db_session):
    lp = make_landing(db_session, checkout="Yampi", info_platform="Hotmart",
                      store_platform="Shopify", vsl_player="VTurb", cloaker_suspect=True)
    prod = Product(product_key="funil.com/p/1", domain="funil.com", temperature=66.5,
                   image_path="landing/7.webp")
    db_session.add(prod)
    db_session.flush()
    c = make_creative(db_session, product_id=prod.id, landing_page_id=lp.id, media_status="full")
    db_session.commit()
    item = client.get("/api/creatives").json()["items"][0]
    assert item["id"] == c.id
    assert item["funnel"] == {
        "checkout": "Yampi", "info_platform": "Hotmart", "store_platform": "Shopify",
        "vsl_player": "VTurb", "cloaker_suspect": True,
    }
    assert item["has_video"] is True
    assert item["product"]["temperature"] == 66.5
    assert item["product"]["image_url"] == "/media/landing/7.webp"
    assert item["product"]["checkout"] == "Yampi"


def test_cartao_sem_pagina_de_venda(client, db_session):
    make_creative(db_session)
    db_session.commit()
    item = client.get("/api/creatives").json()["items"][0]
    assert item["funnel"] is None and item["has_video"] is False and item["product"] is None


# ------------------------------------------------------------------ filtros


def test_filtros_de_funil_na_grade(client, db_session):
    lp1 = make_landing(db_session, checkout="Yampi", info_platform="Hotmart",
                       store_platform="Shopify", vsl_player="VTurb")
    lp2 = make_landing(db_session, checkout="Kiwify", info_platform="Kiwify",
                       store_platform="Nuvemshop", vsl_player="Panda")
    a = make_creative(db_session, landing_page_id=lp1.id)
    b = make_creative(db_session, landing_page_id=lp2.id)
    make_creative(db_session)  # sem página de venda
    db_session.commit()
    assert ids(client.get("/api/creatives", params={"checkout": "yampi"})) == [a.id]
    assert ids(client.get("/api/creatives", params={"info_platform": "KIWIFY"})) == [b.id]
    assert ids(client.get("/api/creatives", params={"store_platform": "Shopify"})) == [a.id]
    assert ids(client.get("/api/creatives", params={"vsl_player": "Panda"})) == [b.id]
    r = client.get("/api/creatives?checkout=Yampi&checkout=Kiwify")
    assert set(ids(r)) == {a.id, b.id} and r.json()["total"] == 2  # total conta com o join
    assert ids(client.get("/api/creatives", params={"checkout": "Yampi,Kiwify"})) != []


def test_filtro_por_produto_e_concorrente_e_inicio(client, db_session):
    prod = Product(product_key="funil.com/p/2", domain="funil.com")
    conc = Competitor(name="Rival")
    db_session.add_all([prod, conc])
    db_session.flush()
    pg_rival = make_page(db_session, competitor_id=conc.id)
    a = make_creative(db_session, product_id=prod.id)
    b = make_creative(db_session, pg_rival, start_date=today() - timedelta(days=2))
    c = make_creative(db_session, start_date=today() - timedelta(days=30))
    db_session.commit()
    assert ids(client.get("/api/creatives", params={"product_id": prod.id})) == [a.id]
    r = client.get("/api/creatives", params={"competitor_id": conc.id})
    assert ids(r) == [b.id] and r.json()["total"] == 1
    desde = (today() - timedelta(days=5)).isoformat()
    # a começou há 10 dias, c há 30: só b entra
    assert ids(client.get("/api/creatives", params={"started_after": desde})) == [b.id]
    assert {a.id, c.id} <= set(ids(client.get("/api/creatives")))


def test_filtro_video_arquivado(client, db_session):
    com = make_creative(db_session, media_status="full")
    sem = make_creative(db_session, media_status="thumb")
    db_session.commit()
    assert ids(client.get("/api/creatives", params={"has_video_archived": "true"})) == [com.id]
    assert ids(client.get("/api/creatives", params={"has_video_archived": "false"})) == [sem.id]


# ------------------------------------------------------------------ dossiê


def test_dossie_completo(client, db_session):
    lp = make_landing(db_session, checkout="Yampi", final_url="https://funil.com/final",
                      title="Pagina", text_excerpt="Compre já", screenshot_path="landing/3.webp",
                      http_status=200, status="ok", pixels={"meta": "1"})
    prod = Product(product_key="funil.com/p/3", domain="funil.com", temperature=70)
    db_session.add(prod)
    db_session.flush()
    pg1, pg2 = make_page(db_session, "Um"), make_page(db_session, "Dois")
    c = make_creative(db_session, pg1, product_id=prod.id, landing_page_id=lp.id)
    outro_produto = make_creative(db_session, pg2, product_id=prod.id)
    mesma_pagina = make_creative(db_session, pg1)
    estranho = make_creative(db_session)
    for kind, pos, path in (
        ("thumb", 0, "1/1/thumb-0.webp"),
        ("video", 0, "1/1/video-0.mp4"),
        ("storyboard", 0, "1/1/storyboard-0.webp"),
        ("storyboard", 1, "1/1/storyboard-1.webp"),
        ("card", 1, None),
    ):
        db_session.add(MediaAsset(creative_id=c.id, kind=kind, position=pos, path=path,
                                  source_url=f"https://cdn/{kind}{pos}", time_s=pos * 1.5,
                                  status="ok" if path else "pending"))
    db_session.commit()

    d = client.get(f"/api/creatives/{c.id}").json()
    lpd = d["landing_page"]
    assert lpd["checkout"] == "Yampi" and lpd["final_url"] == "https://funil.com/final"
    assert lpd["screenshot_url"] == "/media/landing/3.webp"
    assert lpd["text_excerpt"] == "Compre já" and lpd["http_status"] == 200
    assert lpd["pixels"] == {"meta": "1"} and lpd["status"] == "ok"
    kinds = [(m["kind"], m["position"]) for m in d["media"]]
    assert set(kinds) == {("thumb", 0), ("video", 0), ("storyboard", 0), ("storyboard", 1),
                          ("card", 1)}
    por_tipo = {(m["kind"], m["position"]): m for m in d["media"]}
    assert por_tipo[("video", 0)]["url"] == "/media/1/1/video-0.mp4"
    assert por_tipo[("video", 0)]["source_url"] == "https://cdn/video0"
    assert por_tipo[("storyboard", 1)]["time_s"] == 1.5
    assert por_tipo[("card", 1)]["url"] is None  # ainda não baixado
    sib = {s["id"] for s in d["siblings"]}
    assert sib == {outro_produto.id, mesma_pagina.id}  # mesmo produto OU mesma página
    assert estranho.id not in sib and c.id not in sib
    assert d["product"]["temperature"] == 70.0


# ------------------------------------------------------------------ ações


def _jobs(db, kind):
    return list(db.execute(select(Job).where(Job.kind == kind).order_by(Job.id)).scalars())


def test_archive_enfileira_na_fila_media_sem_duplicar(client, db_session):
    c = make_creative(db_session)
    db_session.commit()
    r1 = client.post(f"/api/creatives/{c.id}/archive").json()
    assert r1["queued"] is True
    r2 = client.post(f"/api/creatives/{c.id}/archive").json()
    assert r2 == {"queued": False, "job_id": r1["job_id"]}
    (job,) = _jobs(db_session, "fetch_media")
    assert job.queue == "media"
    assert job.payload == {"creative_id": c.id, "manual": True}
    assert job.dedupe_key == f"fetch_media:{c.id}"


def test_archive_adianta_o_download_automatico_que_ainda_espera(client, db_session):
    from adspy.jobs.queue import enqueue

    c = make_creative(db_session)
    auto = enqueue(db_session, "media", "fetch_media", {"creative_id": c.id},
                   dedupe_key=f"fetch_media:{c.id}", priority=30)
    db_session.commit()
    r = client.post(f"/api/creatives/{c.id}/archive").json()
    assert r == {"queued": False, "job_id": auto.id}
    db_session.refresh(auto)
    assert auto.priority == 10
    assert auto.payload == {"creative_id": c.id, "manual": True}


def test_enrich_do_criativo(client, db_session):
    lp = make_landing(db_session)
    c = make_creative(db_session, landing_page_id=lp.id)
    db_session.commit()
    assert client.post(f"/api/creatives/{c.id}/enrich").json()["queued"] is True
    (job,) = _jobs(db_session, "enrich_landing")
    assert job.queue == "enrich" and job.payload == {"landing_page_id": lp.id, "force": True}


@pytest.mark.parametrize("acao", ["archive", "enrich"])
def test_acoes_do_criativo_inexistente_404(client, acao):
    r = client.post(f"/api/creatives/9999/{acao}")
    assert r.status_code == 404 and r.json() == {"detail": "Criativo não encontrado."}


def test_enrich_sem_pagina_de_venda_409(client, db_session):
    c = make_creative(db_session)
    db_session.commit()
    r = client.post(f"/api/creatives/{c.id}/enrich")
    assert r.status_code == 409
    assert r.json() == {"detail": "Este criativo ainda não tem página de venda para analisar."}
