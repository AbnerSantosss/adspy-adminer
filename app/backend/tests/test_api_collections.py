"""API de coleções: cadastro, itens, lote, capas e exportação das fichas."""

from __future__ import annotations

from pathlib import Path

import pytest

from adspy.config import settings
from adspy.models import CollectionItem, MediaAsset
from tests.test_api_creatives import make_creative


def new(client, name="Ideias", **extra):
    resp = client.post("/api/collections", json={"name": name, **extra})
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_lista_vazia(client):
    assert client.get("/api/collections").json() == {"items": [], "total": 0}


def test_cria_lista_e_conta(client, db_session):
    a = new(client, "  Ganchos bons  ", notes="para revisar")
    assert a["name"] == "Ganchos bons" and a["notes"] == "para revisar"
    assert a["count"] == 0 and a["covers"] == []
    b = new(client, "Outra")

    c1, c2 = make_creative(db_session), make_creative(db_session)
    db_session.commit()
    client.put(f"/api/collections/{a['id']}/items/{c1.id}")
    client.put(f"/api/collections/{a['id']}/items/{c2.id}")

    lista = client.get("/api/collections").json()
    assert lista["total"] == 2
    assert [i["name"] for i in lista["items"]] == ["Outra", "Ganchos bons"]  # mais nova primeiro
    assert {i["id"]: i["count"] for i in lista["items"]} == {a["id"]: 2, b["id"]: 0}


def test_nome_vazio_422_e_repetido_409(client):
    assert client.post("/api/collections", json={"name": "  "}).status_code == 422
    assert client.post("/api/collections", json={}).status_code == 422
    new(client, "Ideias")
    dup = client.post("/api/collections", json={"name": "ideias"})
    assert dup.status_code == 409
    assert dup.json()["detail"] == "Já existe uma coleção com esse nome."


def test_patch_nome_e_notas(client):
    a = new(client, "A")
    b = new(client, "B")
    ok = client.patch(f"/api/collections/{a['id']}", json={"name": "A2", "notes": "nota"})
    assert ok.status_code == 200
    assert ok.json()["name"] == "A2" and ok.json()["notes"] == "nota"
    # só as notas: nome não muda; limpar notas
    r = client.patch(f"/api/collections/{a['id']}", json={"notes": None})
    assert r.json()["name"] == "A2" and r.json()["notes"] is None
    # mesmo nome da própria coleção não conflita; de outra, sim
    assert client.patch(f"/api/collections/{a['id']}", json={"name": "a2"}).status_code == 200
    assert client.patch(f"/api/collections/{a['id']}", json={"name": "B"}).status_code == 409
    assert client.patch(f"/api/collections/{b['id']}", json={"name": " "}).status_code == 422
    assert client.patch("/api/collections/9999", json={"name": "x"}).status_code == 404


def test_delete_remove_itens_mas_nao_criativos(client, db_session):
    a = new(client)
    c = make_creative(db_session)
    db_session.commit()
    client.put(f"/api/collections/{a['id']}/items/{c.id}")
    assert client.delete(f"/api/collections/{a['id']}").status_code == 204
    assert client.get(f"/api/collections/{a['id']}").status_code == 404
    db_session.expire_all()
    assert db_session.query(CollectionItem).count() == 0
    assert client.get(f"/api/creatives/{c.id}").status_code == 200
    assert client.delete(f"/api/collections/{a['id']}").status_code == 404


def test_item_idempotente_com_nota_e_remocao(client, db_session):
    a = new(client)
    c = make_creative(db_session)
    db_session.commit()
    url = f"/api/collections/{a['id']}/items/{c.id}"

    assert client.put(url).json() == {"ok": True}
    assert client.put(url).json() == {"ok": True}  # de novo: sem erro, sem duplicar
    assert client.get(f"/api/collections/{a['id']}").json()["count"] == 1

    assert client.put(url, json={"note": "abrir com a dor"}).status_code == 200
    item = client.get(f"/api/collections/{a['id']}").json()["items"][0]
    assert item["note"] == "abrir com a dor" and item["creative"]["id"] == c.id

    # PUT sem corpo não apaga a nota; com note nulo, apaga
    client.put(url)
    assert client.get(f"/api/collections/{a['id']}").json()["items"][0]["note"] == "abrir com a dor"
    client.put(url, json={"note": None})
    assert client.get(f"/api/collections/{a['id']}").json()["items"][0]["note"] is None

    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 204  # idempotente
    assert client.get(f"/api/collections/{a['id']}").json()["count"] == 0


def test_item_404(client, db_session):
    a = new(client)
    c = make_creative(db_session)
    db_session.commit()
    r1 = client.put(f"/api/collections/9999/items/{c.id}")
    assert r1.status_code == 404 and r1.json()["detail"] == "Coleção não encontrada."
    r2 = client.put(f"/api/collections/{a['id']}/items/9999")
    assert r2.status_code == 404 and r2.json()["detail"] == "Criativo não encontrado."
    assert client.delete(f"/api/collections/9999/items/{c.id}").status_code == 404


def test_detalhe_traz_cartoes_do_mais_novo_para_o_mais_antigo(client, db_session):
    a = new(client)
    c1, c2 = make_creative(db_session), make_creative(db_session)
    db_session.commit()
    client.put(f"/api/collections/{a['id']}/items/{c1.id}")
    client.put(f"/api/collections/{a['id']}/items/{c2.id}")
    det = client.get(f"/api/collections/{a['id']}").json()
    assert det["name"] == "Ideias" and det["count"] == 2
    assert [i["creative"]["id"] for i in det["items"]] == [c2.id, c1.id]
    cartao = det["items"][0]["creative"]
    assert {"id", "badge", "score", "display_format"} <= set(cartao)
    assert client.get("/api/collections/9999").status_code == 404


def test_lote_ignora_repetidos_inexistentes_e_ja_na_colecao(client, db_session):
    a = new(client)
    c1, c2, c3 = (make_creative(db_session) for _ in range(3))
    db_session.commit()
    url = f"/api/collections/{a['id']}/items"
    assert client.post(url, json={"creative_ids": [c1.id]}).json() == {"added": 1}
    r = client.post(url, json={"creative_ids": [c1.id, c2.id, c2.id, c3.id, 9999]})
    assert r.json() == {"added": 2}
    assert client.post(url, json={"creative_ids": []}).json() == {"added": 0}
    assert client.post(url, json={"creative_ids": [9999]}).json() == {"added": 0}
    assert client.get(f"/api/collections/{a['id']}").json()["count"] == 3
    assert client.post("/api/collections/9999/items", json={"creative_ids": [1]}).status_code == 404
    assert client.post(url, json={}).status_code == 422


def test_capas_ate_quatro_miniaturas_dos_mais_recentes(client, db_session):
    a = new(client)
    criativos = [make_creative(db_session) for _ in range(5)]
    for c in criativos[:4] + [criativos[4]]:
        db_session.add(MediaAsset(creative_id=c.id, kind="thumb", position=0, status="ok",
                                  path=f"{c.id % 1000}/{c.id}/thumb-0.jpg"))
    # sem arquivo (status pendente) não vira capa
    sem = make_creative(db_session)
    db_session.add(MediaAsset(creative_id=sem.id, kind="thumb", position=0, status="pending"))
    db_session.commit()
    for c in criativos + [sem]:
        client.put(f"/api/collections/{a['id']}/items/{c.id}")

    item = client.get("/api/collections").json()["items"][0]
    assert item["count"] == 6
    assert len(item["covers"]) == 4
    esperado = [f"/media/{c.id % 1000}/{c.id}/thumb-0.jpg" for c in reversed(criativos)][:4]
    assert item["covers"] == esperado


def test_exportar_colecao(client, db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "export_dir", tmp_path / "export")
    monkeypatch.setattr(settings, "media_dir", tmp_path / "media")
    a = new(client, "Teste de exportação")
    vazia = client.post(f"/api/collections/{a['id']}/export")
    assert vazia.status_code == 200 and vazia.json() == {"paths": [], "count": 0}

    c1 = make_creative(db_session, title="Primeiro")
    c2 = make_creative(db_session, title="Segundo")
    db_session.commit()
    client.post(f"/api/collections/{a['id']}/items", json={"creative_ids": [c1.id, c2.id]})
    resp = client.post(f"/api/collections/{a['id']}/export")
    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["count"] == 2 and len(corpo["paths"]) == 2
    for caminho in corpo["paths"]:
        assert (tmp_path / "export") in Path(caminho).parents
    nomes = {p.name for p in (tmp_path / "export").rglob("*.md")}
    assert nomes == {f"{c1.id}-primeiro.md", f"{c2.id}-segundo.md"}
    assert client.post("/api/collections/9999/export").status_code == 404


@pytest.mark.parametrize("metodo", ["get", "delete"])
def test_colecao_inexistente_404(client, metodo):
    resp = getattr(client, metodo)("/api/collections/9999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Coleção não encontrada."

