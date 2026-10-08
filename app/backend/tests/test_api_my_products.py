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
        "price": None, "proof": None, "notes": None,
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
