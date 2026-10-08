"""API de concorrentes: CRUD, ligação de páginas, diff e série diária."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from adspy.jobs.scheduler import local_day
from adspy.models import Competitor, Creative, CreativeSnapshot, Job, Page, PageDailyStat

_seq = {"n": 0}


def _page(db, competitor_id=None, tracking="none", name="Loja", **kw) -> Page:
    _seq["n"] += 1
    p = Page(
        page_id=kw.pop("page_id", f"ap{_seq['n']}"), name=name, tracking=tracking,
        competitor_id=competitor_id, **kw,
    )
    db.add(p)
    db.flush()
    return p


def _creative(db, page, **kw) -> Creative:
    _seq["n"] += 1
    dados = {
        "creative_key": f"ak{_seq['n']}",
        "page_id": page.id,
        "display_format": "video",
        "destination": "site",
        "first_seen_at": datetime.now(UTC) - timedelta(days=30),
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def _novo(client, name="Concorrente X", **kw) -> dict:
    resp = client.post("/api/competitors", json={"name": name, **kw})
    assert resp.status_code == 201, resp.text
    return resp.json()


# --------------------------------------------------------------------------- CRUD


def test_lista_vazia(client):
    assert client.get("/api/competitors").json() == {"items": [], "total": 0}


def test_cria_e_lista(client):
    c = _novo(client, "  Varejo   Original ", notes=" observação ")
    assert (c["name"], c["notes"]) == ("Varejo Original", "observação")
    assert c["pages"] == [] and (c["active_creatives"], c["new_7d"], c["paused_7d"]) == (0, 0, 0)
    data = client.get("/api/competitors").json()
    assert data["total"] == 1 and data["items"][0]["id"] == c["id"]


def test_cria_com_nome_vazio_da_422_em_portugues(client):
    for corpo in ({"name": ""}, {"name": "   "}, {}):
        resp = client.post("/api/competitors", json=corpo)
        assert resp.status_code == 422
        assert "detail" in resp.json()


def test_patch_nome_e_notas(client):
    c = _novo(client, notes="a")
    r = client.patch(f"/api/competitors/{c['id']}", json={"name": "Novo nome", "notes": None})
    assert r.status_code == 200
    assert (r.json()["name"], r.json()["notes"]) == ("Novo nome", None)
    assert client.patch(f"/api/competitors/{c['id']}", json={"name": "  "}).status_code == 422
    assert client.patch(f"/api/competitors/{c['id']}", json={"name": None}).status_code == 422


def test_404_em_portugues(client):
    for resp in (
        client.patch("/api/competitors/999", json={"name": "x"}),
        client.delete("/api/competitors/999"),
        client.post("/api/competitors/999/pages", json={"input": "123456789"}),
        client.delete("/api/competitors/999/pages/1"),
        client.get("/api/competitors/999/diff"),
        client.get("/api/competitors/999/stats"),
    ):
        assert resp.status_code == 404
        assert resp.json() == {"detail": "Concorrente não encontrado."}


def test_delete_solta_as_paginas(client, db_session):
    c = _novo(client)
    p = _page(db_session, c["id"], tracking="watch")
    db_session.commit()
    assert client.delete(f"/api/competitors/{c['id']}").status_code == 204
    db_session.refresh(p)
    assert (p.competitor_id, p.tracking) == (None, "none")
    assert db_session.get(Competitor, c["id"]) is None


# --------------------------------------------------------------------------- páginas


def test_liga_pagina_pelo_link_da_biblioteca(client, db_session):
    c = _novo(client)
    link = "https://www.facebook.com/ads/library/?view_all_page_id=998419193365084&country=BR"
    resp = client.post(f"/api/competitors/{c['id']}/pages", json={"input": link})
    assert resp.status_code == 201, resp.text
    p = resp.json()
    assert p["page_id"] == "998419193365084" and p["tracking"] == "watch"
    assert p["active_creatives"] == 0 and p["last_complete_collect_at"] is None
    job = db_session.execute(select(Job)).scalar_one()
    assert job.kind == "collect_page" and job.payload == {"page_id": p["id"], "manual": True}

    lista = client.get("/api/competitors").json()["items"][0]
    assert [x["page_id"] for x in lista["pages"]] == ["998419193365084"]


def test_liga_pagina_ja_existente_mantem_o_nome(client, db_session):
    c = _novo(client)
    existente = _page(db_session, None, "auto", "Varejo Original", page_id="998419193365084")
    _creative(db_session, existente, is_active=True)
    db_session.commit()
    resp = client.post(f"/api/competitors/{c['id']}/pages", json={"url_or_id": "998419193365084"})
    assert resp.status_code == 201
    assert resp.json()["id"] == existente.id
    assert resp.json()["name"] == "Varejo Original"
    assert resp.json()["active_creatives"] == 1


def test_link_so_com_nome_da_422_pedindo_numero(client):
    c = _novo(client)
    resp = client.post(
        f"/api/competitors/{c['id']}/pages",
        json={"input": "https://www.facebook.com/VarejoOriginal"},
    )
    assert resp.status_code == 422
    detalhe = resp.json()["detail"]
    assert "número" in detalhe and "Biblioteca de Anúncios" in detalhe


def test_entrada_vazia_da_422(client):
    c = _novo(client)
    assert client.post(f"/api/competitors/{c['id']}/pages", json={}).status_code == 422
    assert client.post(f"/api/competitors/{c['id']}/pages", json={"input": " "}).status_code == 422


def test_desliga_pagina_por_id_interno_e_por_numero(client, db_session):
    c = _novo(client)
    a = _page(db_session, c["id"], "watch", page_id="111111")
    b = _page(db_session, c["id"], "watch", page_id="222222")
    outra = _page(db_session, None, "auto", page_id="333333")
    db_session.commit()

    assert client.delete(f"/api/competitors/{c['id']}/pages/{a.id}").status_code == 204
    assert client.delete(f"/api/competitors/{c['id']}/pages/222222").status_code == 204
    for p in (a, b):
        db_session.refresh(p)
        assert (p.competitor_id, p.tracking) == (None, "none")
    r = client.delete(f"/api/competitors/{c['id']}/pages/{outra.id}")
    assert r.status_code == 404
    assert r.json()["detail"] == "Essa página não está ligada a esse concorrente."
    db_session.refresh(outra)
    assert outra.tracking == "auto"


# --------------------------------------------------------------------------- lista com contadores


def test_lista_traz_contadores(client, db_session):
    c = _novo(client)
    p = _page(db_session, c["id"], "watch", name="Loja A")
    q = _page(db_session, c["id"], "watch", name="Loja B")
    hoje = local_day()
    _creative(db_session, p)  # ativo antigo
    _creative(db_session, p, first_seen_at=datetime.now(UTC) - timedelta(days=1))  # novo 7d, ativo
    _creative(db_session, q, is_active=False, inactive_since=hoje - timedelta(days=2))  # pausado
    _creative(db_session, q, is_active=False, inactive_since=hoje - timedelta(days=30))  # velho
    db_session.commit()

    item = client.get("/api/competitors").json()["items"][0]
    assert (item["active_creatives"], item["new_7d"], item["paused_7d"]) == (2, 1, 1)
    por_nome = {x["name"]: x for x in item["pages"]}
    assert por_nome["Loja A"]["active_creatives"] == 2
    assert por_nome["Loja B"]["active_creatives"] == 0


# --------------------------------------------------------------------------- diff e stats


def test_diff_pela_api(client, db_session):
    c = _novo(client)
    p = _page(db_session, c["id"], "watch")
    hoje = local_day()
    ontem = hoje - timedelta(days=1)
    novo = _creative(db_session, p, first_seen_at=datetime.now(UTC) - timedelta(hours=2))
    pausado = _creative(db_session, p, is_active=False, inactive_since=hoje)
    escalado = _creative(db_session, p, active_ads=6)
    db_session.add_all([
        CreativeSnapshot(creative_id=escalado.id, day=ontem, is_active=True, active_ads=2),
        CreativeSnapshot(creative_id=escalado.id, day=hoje, is_active=True, active_ads=6),
    ])
    db_session.commit()

    resp = client.get(f"/api/competitors/{c['id']}/diff?days=1")
    assert resp.status_code == 200, resp.text
    d = resp.json()
    assert d["days"] == 1 and d["since"] == ontem.isoformat()
    assert [x["id"] for x in d["new"]] == [novo.id]
    assert [x["id"] for x in d["paused"]] == [pausado.id]
    assert [x["id"] for x in d["scaled"]] == [escalado.id]
    esc = d["scaled"][0]
    assert (esc["from_active_ads"], esc["to_active_ads"], esc["delta"]) == (2, 6, 4)
    assert "creative_key" in esc and "page" in esc  # formato de cartão de criativo

    assert client.get(f"/api/competitors/{c['id']}/diff").json()["days"] == 7  # padrão
    r = client.get(f"/api/competitors/{c['id']}/diff?days=3")
    assert r.status_code == 422 and "1 ou 7" in r.json()["detail"]


def test_stats_soma_as_paginas_do_concorrente(client, db_session):
    c = _novo(client)
    p = _page(db_session, c["id"], "watch")
    q = _page(db_session, c["id"], "watch")
    fora = _page(db_session, None)
    hoje = local_day()
    ontem = hoje - timedelta(days=1)
    velho = hoje - timedelta(days=40)

    def stat(page, dia, a, b, n, z):
        db_session.add(PageDailyStat(
            page_id=page.id, day=dia, active_creatives=a, active_ads=b,
            new_creatives=n, paused_creatives=z,
        ))

    stat(p, ontem, 2, 5, 1, 0)
    stat(q, ontem, 1, 1, 0, 1)
    stat(p, hoje, 3, 8, 1, 0)
    stat(fora, hoje, 99, 99, 99, 99)
    stat(p, velho, 7, 7, 7, 7)
    db_session.commit()

    r = client.get(f"/api/competitors/{c['id']}/stats?days=30")
    assert r.status_code == 200
    assert r.json()["series"] == [
        {"day": ontem.isoformat(), "active_creatives": 3, "active_ads": 6,
         "new_creatives": 1, "paused_creatives": 1},
        {"day": hoje.isoformat(), "active_creatives": 3, "active_ads": 8,
         "new_creatives": 1, "paused_creatives": 0},
    ]
    assert len(client.get(f"/api/competitors/{c['id']}/stats?days=365").json()["series"]) == 3
    assert client.get(f"/api/competitors/{c['id']}/stats?days=0").status_code == 422
