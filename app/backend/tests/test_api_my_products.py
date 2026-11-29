"""API de meus produtos (CRUD)."""

from __future__ import annotations

from adspy.models import MyProduct


def test_lista_vazia(client):
    resp = client.get("/api/my-products")
    assert resp.status_code == 200
    assert resp.json() == {"items": [], "total": 0}


def test_cria_com_so_o_nome_e_com_todos_os_campos(client, db_session):
    r1 = client.post("/api/my-products", json={"name": "  Escova  "})
    assert r1.status_code == 201
    assert r1.json() == {
        "id": r1.json()["id"], "name": "Escova", "audience": None, "promise": None,
        "price": None, "proof": None, "notes": None, "appearance": None, "image_url": None,
    }
    r2 = client.post(
        "/api/my-products",
        json={"name": "Kit", "audience": "mães", "promise": "rápido", "price": "R$ 50",
              "proof": "mil vendas", "notes": "teste"},
    )
    assert r2.status_code == 201
    assert r2.json()["audience"] == "mães" and r2.json()["notes"] == "teste"
    # campos além do nome ficam em `data`
    row = db_session.get(MyProduct, r2.json()["id"])
    assert row.name == "Kit"
    assert row.data == {"audience": "mães", "promise": "rápido", "price": "R$ 50",
                        "proof": "mil vendas", "notes": "teste"}

    lista = client.get("/api/my-products").json()
    assert lista["total"] == 2
    assert [i["name"] for i in lista["items"]] == ["Escova", "Kit"]


def test_aparencia_e_link_da_foto(client, db_session):
    """Campos da E1: como é o produto e o link da foto real (só http ou https)."""
    foto = "https://exemplo.com.br/fotos/escova.jpg"
    criado = client.post(
        "/api/my-products",
        json={"name": "Escova", "appearance": "azul, cabo branco", "image_url": f"  {foto} "},
    )
    assert criado.status_code == 201
    corpo = criado.json()
    assert corpo["appearance"] == "azul, cabo branco" and corpo["image_url"] == foto
    row = db_session.get(MyProduct, corpo["id"])
    assert row.data == {"appearance": "azul, cabo branco", "image_url": foto}

    # link vazio vira nada; link que não é http(s) é recusado (a tela valida antes e explica)
    vazio = client.post("/api/my-products", json={"name": "Kit", "image_url": "  "})
    assert vazio.status_code == 201 and vazio.json()["image_url"] is None
    longo = "https://a.com/" + "x" * 2000
    for ruim in ("foto.jpg", "javascript:alert(1)", "https://a.com/a b.jpg", longo):
        resp = client.post("/api/my-products", json={"name": "Kit", "image_url": ruim})
        assert resp.status_code == 422, ruim
    assert resp.json()["detail"] == "Dados inválidos: image_url."

    url = f"/api/my-products/{corpo['id']}"
    assert client.patch(url, json={"image_url": "ftp://a.com/x.jpg"}).status_code == 422
    limpo = client.patch(url, json={"image_url": None, "appearance": "verde"})
    assert limpo.json()["image_url"] is None and limpo.json()["appearance"] == "verde"
    db_session.refresh(row)
    assert row.data == {"appearance": "verde"}


def test_nome_obrigatorio(client):
    assert client.post("/api/my-products", json={}).status_code == 422
    assert client.post("/api/my-products", json={"name": "   "}).status_code == 422


def test_patch_altera_e_limpa_campos(client):
    criado = client.post("/api/my-products", json={"name": "A", "promise": "x", "price": "1"})
    pid = criado.json()["id"]
    resp = client.patch(
        f"/api/my-products/{pid}", json={"name": "B", "promise": None, "audience": "y"}
    )
    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["name"] == "B" and corpo["promise"] is None
    assert corpo["audience"] == "y" and corpo["price"] == "1"  # não mexido
    assert client.patch(f"/api/my-products/{pid}", json={"name": " "}).status_code == 422


def test_delete_e_404(client):
    pid = client.post("/api/my-products", json={"name": "A"}).json()["id"]
    assert client.delete(f"/api/my-products/{pid}").status_code == 204
    assert client.get("/api/my-products").json()["total"] == 0
    for resp in (
        client.delete(f"/api/my-products/{pid}"),
        client.patch(f"/api/my-products/{pid}", json={"name": "x"}),
    ):
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Produto não encontrado."
