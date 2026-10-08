from __future__ import annotations


def test_health_ok(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["status"] == "ok"
    assert corpo["db"] is True


def test_rota_inexistente_da_api_devolve_detail_em_portugues(client):
    resp = client.get("/api/nao-existe")
    assert resp.status_code == 404
    assert "detail" in resp.json()
    assert "não encontrada" in resp.json()["detail"].lower()


def test_raiz_responde_sem_interface_compilada(client):
    resp = client.get("/")
    assert resp.status_code == 200
