"""Chave da IA pela tela: gravar, mascarar, testar, remover e prioridade sobre o .env."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from adspy.jobs.scheduler import get_setting
from adspy.modeling import llm

CHAVE = "sk-chave-de-teste-0000"
CHAVE_ENV = "sk-chave-do-env-99999"


@pytest.fixture(autouse=True)
def sem_chave_no_env(monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")


def test_sem_chave_em_lugar_nenhum(client):
    d = client.get("/api/settings/ai-key").json()
    assert d == {"configured": False, "source": None, "masked": None, "model": llm.model_name()}
    assert client.get("/api/health").json()["ai"]["enabled"] is False


def test_gravar_pela_tela_liga_a_ia_e_nunca_devolve_a_chave(client, db_session):
    r = client.put("/api/settings/ai-key", json={"key": f"  {CHAVE}  "})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["configured"] is True and d["source"] == "app" and d["masked"] == "sk-c…0000"
    assert CHAVE not in r.text
    assert get_setting(db_session, llm.API_KEY_SETTING) == CHAVE

    saude = client.get("/api/health")
    assert saude.json()["ai"]["enabled"] is True
    assert saude.json()["ai"]["key_source"] == "app"
    assert CHAVE not in saude.text
    assert CHAVE not in client.get("/api/settings/ai-key").text

    llm.check_available(db_session)  # não levanta
    assert llm.resolved_key() == CHAVE


def test_chave_invalida_da_422(client):
    r = client.put("/api/settings/ai-key", json={"key": "xxx"})
    assert r.status_code == 422
    assert "não parece válida" in r.json()["detail"]
    assert client.get("/api/settings/ai-key").json()["configured"] is False


def test_chave_da_tela_tem_prioridade_sobre_o_env(client, db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", CHAVE_ENV)
    assert client.get("/api/settings/ai-key").json() == {
        "configured": True, "source": "env", "masked": "sk-c…9999", "model": llm.model_name(),
    }
    client.put("/api/settings/ai-key", json={"key": CHAVE})
    assert llm.resolved_key(db_session) == CHAVE
    assert client.get("/api/settings/ai-key").json()["source"] == "app"

    # remover a da tela: volta a valer a do .env
    d = client.delete("/api/settings/ai-key").json()
    assert d["source"] == "env" and d["masked"] == "sk-c…9999"
    assert llm.resolved_key(db_session) == CHAVE_ENV
    assert get_setting(db_session, llm.API_KEY_SETTING) is None


def test_chave_vazia_no_put_remove(client, db_session):
    client.put("/api/settings/ai-key", json={"key": CHAVE})
    d = client.put("/api/settings/ai-key", json={"key": ""}).json()
    assert d["configured"] is False and d["source"] is None
    assert llm.is_enabled(db_session) is False


def test_cliente_padrao_usa_a_chave_da_tela(client, db_session, monkeypatch):
    vistas = []
    monkeypatch.setattr(llm, "build_client", lambda key: vistas.append(key) or object())
    client.put("/api/settings/ai-key", json={"key": CHAVE})
    llm.check_available(db_session)
    llm._default_client_factory()
    assert vistas == [CHAVE]


def test_testar_chave_aceita(client, monkeypatch):
    class Cliente:
        models = SimpleNamespace(
            list=lambda: SimpleNamespace(data=[SimpleNamespace(id=llm.model_name())])
        )

    monkeypatch.setattr(llm, "build_client", lambda key: Cliente())
    r = client.post("/api/settings/ai-key/test", json={"key": CHAVE})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ok"] is True and d["model_available"] is True
    assert d["message"] == f"Chave aceita. Modelo {llm.model_name()} disponível."


def test_testar_sem_corpo_usa_a_chave_gravada(client, monkeypatch):
    usadas = []

    class Cliente:
        models = SimpleNamespace(list=lambda: SimpleNamespace(data=[]))

    monkeypatch.setattr(llm, "build_client", lambda key: usadas.append(key) or Cliente())
    assert client.post("/api/settings/ai-key/test").status_code == 409
    client.put("/api/settings/ai-key", json={"key": CHAVE})
    r = client.post("/api/settings/ai-key/test")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert usadas == [CHAVE]


def test_testar_chave_recusada_e_fornecedor_fora(client, monkeypatch):
    class AuthenticationError(Exception):
        pass

    def recusa(key):
        raise AuthenticationError("401 invalid api key")

    monkeypatch.setattr(llm, "build_client", recusa)
    r = client.post("/api/settings/ai-key/test", json={"key": CHAVE})
    assert r.status_code == 400 and "recusou a chave" in r.json()["detail"]

    def fora(key):
        raise ConnectionError("sem internet")

    monkeypatch.setattr(llm, "build_client", fora)
    r = client.post("/api/settings/ai-key/test", json={"key": CHAVE})
    assert r.status_code == 502 and "sem internet" in r.json()["detail"]


def test_mask_key():
    assert llm.mask_key("") is None
    assert llm.mask_key("sk-abcdef123456") == "sk-a…3456"
    assert llm.mask_key("0123456789abcdef0123456789abcdef") == "01…cdef"


def test_rotas_da_chave_no_openapi(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths["/api/settings/ai-key"]) == {"get", "put", "delete"}
    assert "post" in paths["/api/settings/ai-key/test"]
