"""Chave da IA pela tela: gravar, mascarar, testar, remover, prioridade sobre o .env e troca
de fornecedor (DeepSeek direto ou muapi.ai)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from adspy.jobs.scheduler import get_setting
from adspy.modeling import llm

CHAVE = "sk-chave-de-teste-0000"
CHAVE_ENV = "sk-chave-do-env-99999"
CHAVE_MUAPI = "d2" + "3" * 58 + "abcd"  # 64 caracteres hexadecimais, como as do muapi


@pytest.fixture(autouse=True)
def sem_chave_no_env(monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    monkeypatch.setattr(llm.settings, "muapi_api_key", "")
    monkeypatch.setattr(llm.settings, "llm_provider", "deepseek")


def test_sem_chave_em_lugar_nenhum(client):
    d = client.get("/api/settings/ai-key").json()
    assert (d["configured"], d["source"], d["masked"]) == (False, None, None)
    assert d["model"] == llm.model_name() and d["provider"] == "deepseek"
    assert [p["id"] for p in d["providers"]] == ["deepseek", "muapi"]
    muapi = d["providers"][1]
    assert muapi["models"] == ["deepseek-v4-flash", "deepseek-v4-pro"]
    assert muapi["model"] == "deepseek-v4-flash" and muapi["configured"] is False
    saude = client.get("/api/health").json()["ai"]
    assert saude["enabled"] is False and saude["provider"] == "deepseek"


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
    d = client.get("/api/settings/ai-key").json()
    assert (d["configured"], d["source"], d["masked"]) == (True, "env", "sk-c…9999")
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
    monkeypatch.setattr(llm, "build_client", lambda key, prov=None: vistas.append(key) or object())
    client.put("/api/settings/ai-key", json={"key": CHAVE})
    llm.check_available(db_session)
    llm._default_client_factory()
    assert vistas == [CHAVE]


def test_testar_chave_aceita(client, monkeypatch):
    class Cliente:
        models = SimpleNamespace(
            list=lambda: SimpleNamespace(data=[SimpleNamespace(id=llm.model_name())])
        )

    monkeypatch.setattr(llm, "build_client", lambda key, prov=None: Cliente())
    r = client.post("/api/settings/ai-key/test", json={"key": CHAVE})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ok"] is True and d["model_available"] is True
    assert d["message"] == f"Chave aceita. Modelo {llm.model_name()} disponível."


def test_testar_sem_corpo_usa_a_chave_gravada(client, monkeypatch):
    usadas = []

    class Cliente:
        models = SimpleNamespace(list=lambda: SimpleNamespace(data=[]))

    monkeypatch.setattr(llm, "build_client", lambda key, prov=None: usadas.append(key) or Cliente())
    assert client.post("/api/settings/ai-key/test").status_code == 409
    client.put("/api/settings/ai-key", json={"key": CHAVE})
    r = client.post("/api/settings/ai-key/test")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert usadas == [CHAVE]


def test_testar_chave_recusada_e_fornecedor_fora(client, monkeypatch):
    class AuthenticationError(Exception):
        pass

    def recusa(key, prov=None):
        raise AuthenticationError("401 invalid api key")

    monkeypatch.setattr(llm, "build_client", recusa)
    r = client.post("/api/settings/ai-key/test", json={"key": CHAVE})
    assert r.status_code == 400 and "recusou a chave" in r.json()["detail"]

    def fora(key, prov=None):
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
    assert set(paths["/api/settings/ai-provider"]) == {"put"}


# --------------------------------------------------------------------------- fornecedor


def test_trocar_para_o_muapi_e_guardar_a_chave_dele(client, db_session):
    r = client.put("/api/settings/ai-provider", json={"provider": "muapi"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["provider"] == "muapi" and d["configured"] is False
    assert d["model"] == "deepseek-v4-flash"
    assert client.get("/api/health").json()["ai"]["enabled"] is False

    r = client.put("/api/settings/ai-key", json={"key": CHAVE_MUAPI, "provider": "muapi"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["configured"] is True and d["source"] == "app" and d["masked"] == "d2…abcd"
    assert CHAVE_MUAPI not in r.text
    assert get_setting(db_session, llm.MUAPI_API_KEY_SETTING) == CHAVE_MUAPI
    assert get_setting(db_session, llm.API_KEY_SETTING) is None
    saude = client.get("/api/health").json()["ai"]
    assert saude["enabled"] is True and saude["provider"] == "muapi"
    assert saude["model"] == "deepseek-v4-flash"
    assert llm.resolved_key(db_session) == CHAVE_MUAPI
    llm.check_available(db_session)  # não levanta

    # cada fornecedor tem a sua chave: a da DeepSeek continua vazia
    por_id = {p["id"]: p for p in d["providers"]}
    assert por_id["deepseek"]["configured"] is False
    assert por_id["muapi"]["configured"] is True

    # voltar para a DeepSeek: a chave do muapi fica guardada, mas a IA desliga (sem chave DeepSeek)
    d = client.put("/api/settings/ai-provider", json={"provider": "deepseek"}).json()
    assert d["provider"] == "deepseek" and d["configured"] is False
    assert get_setting(db_session, llm.MUAPI_API_KEY_SETTING) == CHAVE_MUAPI


def test_escolher_o_modelo_do_muapi(client, db_session):
    r = client.put(
        "/api/settings/ai-provider", json={"provider": "muapi", "model": "deepseek-v4-pro"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["model"] == "deepseek-v4-pro"
    assert llm.model_name(db_session) == "deepseek-v4-pro"
    assert get_setting(db_session, llm.MODEL_SETTING) == {"muapi": "deepseek-v4-pro"}

    r = client.put("/api/settings/ai-provider", json={"provider": "muapi", "model": "gpt-9"})
    assert r.status_code == 422 and "Modelo desconhecido" in r.json()["detail"]
    assert client.put("/api/settings/ai-provider", json={"provider": "xpto"}).status_code == 422

    # modelo vazio volta ao padrão do fornecedor
    d = client.put("/api/settings/ai-provider", json={"provider": "muapi", "model": ""}).json()
    assert d["model"] == "deepseek-v4-flash"


def test_chave_do_muapi_tem_formato_proprio(client):
    client.put("/api/settings/ai-provider", json={"provider": "muapi"})
    r = client.put("/api/settings/ai-key", json={"key": "xxx"})
    assert r.status_code == 422 and "64 letras" in r.json()["detail"]
    # a chave do muapi não começa com sk-, mas é longa e tem dígitos: aceita
    assert client.put("/api/settings/ai-key", json={"key": CHAVE_MUAPI}).status_code == 200


def test_remover_so_a_chave_de_um_fornecedor(client, db_session):
    client.put("/api/settings/ai-key", json={"key": CHAVE, "provider": "deepseek"})
    client.put("/api/settings/ai-key", json={"key": CHAVE_MUAPI, "provider": "muapi"})
    d = client.delete("/api/settings/ai-key?provider=muapi").json()
    por_id = {p["id"]: p for p in d["providers"]}
    assert por_id["muapi"]["configured"] is False
    assert por_id["deepseek"]["configured"] is True
    assert get_setting(db_session, llm.API_KEY_SETTING) == CHAVE


def test_testar_chave_do_muapi_mostra_o_saldo(client, monkeypatch):
    vistos = []

    class Cliente:
        balance_usd = 5.139

        def __init__(self):
            self.models = SimpleNamespace(
                list=lambda: SimpleNamespace(
                    data=[SimpleNamespace(id=m) for m in llm.MUAPI_MODELS]
                )
            )

    monkeypatch.setattr(
        llm, "build_client", lambda key, prov=None: vistos.append((key, prov)) or Cliente()
    )
    r = client.post("/api/settings/ai-key/test", json={"key": CHAVE_MUAPI, "provider": "muapi"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ok"] is True and d["provider"] == "muapi" and d["balance_usd"] == 5.139
    assert d["message"] == (
        "Chave aceita. Modelo deepseek-v4-flash disponível. Saldo no fornecedor: US$ 5.14."
    )
    assert vistos == [(CHAVE_MUAPI, "muapi")]


def test_cliente_padrao_usa_o_fornecedor_ativo(client, db_session, monkeypatch):
    vistos = []
    monkeypatch.setattr(
        llm, "build_client", lambda key, prov=None: vistos.append((key, prov)) or object()
    )
    client.put("/api/settings/ai-provider", json={"provider": "muapi"})
    client.put("/api/settings/ai-key", json={"key": CHAVE_MUAPI})  # sem provider = o ativo
    llm.check_available(db_session)
    llm._default_client_factory()
    assert vistos == [(CHAVE_MUAPI, "muapi")]
