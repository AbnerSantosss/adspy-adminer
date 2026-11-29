"""Fornecedores de IA plugáveis, erros claros e segurança da chave (plano v4 T2).

Nenhum teste usa internet: os clientes são falsos. As chaves daqui são inventadas.
"""

from __future__ import annotations

import logging
from types import SimpleNamespace

import pytest

from adspy.jobs.scheduler import get_setting, set_setting
from adspy.modeling import llm
from adspy.settings_meta import AI_ROUTE_OPTIONS

CHAVE = "sk-chave-secreta-de-teste-7777"
CHAVE_COMPAT = "sk-proj-compat-de-teste-abcdef123456"


@pytest.fixture(autouse=True)
def _sem_chave_no_env(monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    monkeypatch.setattr(llm.settings, "muapi_api_key", "")
    monkeypatch.setattr(llm.settings, "llm_provider", "deepseek")
    yield
    llm.set_client_factory(None)


class ErroHTTP(Exception):
    def __init__(self, status_code: int, msg: str = "erro") -> None:
        super().__init__(msg)
        self.status_code = status_code


class APITimeoutError(Exception):
    pass


# ------------------------------------------------------------------ erros


@pytest.mark.parametrize(
    ("erro", "classe", "ai_error"),
    [
        (ErroHTTP(401, "invalid api key"), llm.LLMAuthError, "chave"),
        (ErroHTTP(403, "forbidden"), llm.LLMAuthError, "chave"),
        (ErroHTTP(402, "Insufficient Balance"), llm.LLMCreditError, "saldo"),
        (ErroHTTP(429, "insufficient_quota"), llm.LLMCreditError, "saldo"),
        (APITimeoutError("Request timed out."), llm.LLMNetworkError, "rede"),
        (ConnectionError("recusada"), llm.LLMNetworkError, "rede"),
        (ErroHTTP(500, "boom"), llm.LLMError, "outro"),
    ],
)
def test_classify_error(erro, classe, ai_error):
    r = llm.classify_error(erro)
    assert type(r) is classe and r.ai_error == ai_error


def test_ollama_fora_do_ar_tem_mensagem_propria():
    r = llm.classify_error(ConnectionError("x"), local=True, base_url="http://localhost:11434/v1")
    assert isinstance(r, llm.LLMLocalDownError) and r.ai_error == "rede"
    assert "Abra o Ollama" in str(r) and "http://localhost:11434/v1" in str(r)
    sem_modelo = llm.classify_error(ErroHTTP(404, "model not found"), local=True)
    assert "ollama pull" in str(sem_modelo)


def test_classify_error_tira_a_chave_da_mensagem():
    r = llm.classify_error(ErroHTTP(500, f"falhou com {CHAVE}"), secrets=[CHAVE])
    assert CHAVE not in str(r) and "***" in str(r)
    assert CHAVE not in llm.classify_error(ErroHTTP(500, f"x {CHAVE}")).args[0]  # cara de chave


def test_erros_que_nao_repetem():
    assert llm.LLMAuthError in llm.NO_RETRY_ERRORS and llm.LLMCreditError in llm.NO_RETRY_ERRORS
    assert llm.LLMNetworkError not in llm.NO_RETRY_ERRORS  # rede: vale tentar de novo


# ------------------------------------------------------------------ fornecedores e roteamento


def test_cinco_fornecedores_e_opcoes_de_roteamento():
    assert list(llm.PROVIDERS) == ["deepseek", "muapi", "openrouter", "openai_compat", "ollama"]
    assert AI_ROUTE_OPTIONS == ("padrao", *llm.PROVIDERS)
    assert llm.PROVIDERS["ollama"].needs_key is False and llm.PROVIDERS["ollama"].paid is False
    assert set(llm.TASKS) == {
        "anatomy", "translate_adapt", "opportunity_verdict", "executive_summary", "vision",
    }


def test_ollama_nao_precisa_de_chave_e_nao_conta_no_teto(db_session):
    set_setting(db_session, llm.PROVIDER_SETTING, "ollama")
    set_setting(db_session, llm.CAP_SETTING, 0)
    db_session.flush()
    llm.refresh_db_key(db_session)
    assert llm.is_enabled() is True and llm.has_credentials("ollama") is True
    llm.check_available(db_session)  # teto 0 não barra a IA local
    cli = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kw: SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="oi"))],
            usage=SimpleNamespace(prompt_tokens=10_000, completion_tokens=10_000),
        ))))
    _texto, custo = llm.complete([{"role": "user", "content": "x"}], client=cli)
    assert custo == 0


def test_roteamento_invalido_volta_ao_padrao(db_session):
    set_setting(db_session, llm.ROUTING_SETTING, {"anatomy": "inexistente",
                                                  "translate_adapt": "muapi"})
    db_session.flush()
    llm.refresh_db_key(db_session)
    assert llm.route_for("anatomy") == "deepseek"
    assert llm.route_for("translate_adapt") == "muapi"
    assert llm.routing()["opportunity_verdict"] == "padrao"


def test_tarefa_roteada_para_fornecedor_sem_chave_explica(db_session):
    set_setting(db_session, llm.API_KEY_SETTING, CHAVE)
    set_setting(db_session, llm.ROUTING_SETTING, {"translate_adapt": "muapi"})
    db_session.flush()
    with pytest.raises(llm.LLMDisabledError) as exc:
        llm.check_available(db_session, task="translate_adapt")
    assert "muapi" in str(exc.value).lower() and "fornecedor padrão" in str(exc.value)
    llm.check_available(db_session, task="anatomy")  # a padrão tem chave


def test_interruptor_desliga_mesmo_com_chave(db_session):
    set_setting(db_session, llm.API_KEY_SETTING, CHAVE)
    set_setting(db_session, llm.ENABLED_SETTING, False)
    db_session.flush()
    with pytest.raises(llm.LLMDisabledError) as exc:
        llm.check_available(db_session)
    assert exc.value.ai_error == "desligada" and "Ligue a IA" in str(exc.value)


# ------------------------------------------------------------------ tela de Configurações


def test_compativel_com_openai_grava_endereco_modelo_livre_e_chave(client, db_session):
    r = client.put("/api/settings/ai-provider", json={
        "provider": "openai_compat", "model": "meta-llama/llama-3.1-70b",
        "base_url": "https://openrouter.ai/api/v1/",
    })
    assert r.status_code == 200, r.text
    d = r.json()
    compat = next(p for p in d["providers"] if p["id"] == "openai_compat")
    assert compat["model"] == "meta-llama/llama-3.1-70b"
    assert compat["base_url"] == "https://openrouter.ai/api/v1"
    assert compat["configured"] is False and d["enabled"] is False

    r = client.put("/api/settings/ai-key", json={"provider": "openai_compat",
                                                 "key": CHAVE_COMPAT})
    assert r.status_code == 200 and CHAVE_COMPAT not in r.text
    assert get_setting(db_session, "ai_api_key_openai_compat") == CHAVE_COMPAT
    d = client.get("/api/settings/ai-key").json()
    assert d["enabled"] is True and d["provider"] == "openai_compat"
    assert {t["id"] for t in d["tasks"]} == set(llm.TASKS)


def test_endereco_invalido_ou_fixo_da_422(client):
    r = client.put("/api/settings/ai-provider", json={"provider": "openai_compat",
                                                      "base_url": "ftp://x"})
    assert r.status_code == 422
    r = client.put("/api/settings/ai-provider", json={"provider": "deepseek",
                                                      "base_url": "https://x.com/v1"})
    assert r.status_code == 422 and "fixo" in r.json()["detail"]
    r = client.put("/api/settings/ai-provider", json={"provider": "muapi", "model": "inventado"})
    assert r.status_code == 422 and "desconhecido" in r.json()["detail"]
    r = client.put("/api/settings/ai-provider", json={"provider": "deepseek", "model": "a b;c"})
    assert r.status_code == 422


def test_ollama_nao_aceita_chave_e_testa_conexao(client, monkeypatch):
    r = client.put("/api/settings/ai-key", json={"provider": "ollama", "key": CHAVE})
    assert r.status_code == 422 and "não usa chave" in r.json()["detail"]

    def instalado(provider, key, base_url=None):
        modelos = SimpleNamespace(data=[SimpleNamespace(id="qwen2.5:7b")])
        return SimpleNamespace(models=SimpleNamespace(list=lambda: modelos))

    monkeypatch.setattr(llm, "make_client", instalado)
    monkeypatch.setattr(llm, "build_client", lambda key, prov=None: instalado(prov, key))
    r = client.post("/api/settings/ai-key/test", json={"provider": "ollama"})
    assert r.status_code == 200 and r.json()["message"] == "Conectado. Modelo qwen2.5:7b instalado."

    def fora(key, prov=None):
        raise ConnectionError("Connection refused")

    monkeypatch.setattr(llm, "build_client", fora)
    r = client.post("/api/settings/ai-key/test", json={"provider": "ollama"})
    assert r.status_code == 502 and r.json()["ai_error"] == "rede"
    assert "Abra o Ollama" in r.json()["detail"]


def test_testar_conexao_sem_saldo(client, monkeypatch):
    def sem_saldo(key, prov=None):
        raise ErroHTTP(402, "Insufficient Balance")

    monkeypatch.setattr(llm, "build_client", sem_saldo)
    r = client.post("/api/settings/ai-key/test", json={"key": CHAVE})
    assert r.status_code == 402 and r.json()["ai_error"] == "saldo"
    r = client.post("/api/settings/ai-key/test", json={})
    assert r.status_code == 409 and r.json()["ai_error"] == "desligada"


def test_roteamento_e_interruptor_pelo_patch_de_settings(client, db_session):
    r = client.patch("/api/settings", json={"ai_on": False,
                                            "ai_routing.translate_adapt": "ollama"})
    assert r.status_code == 200, r.text
    assert get_setting(db_session, "ai_on") is False
    assert get_setting(db_session, "ai_routing")["translate_adapt"] == "ollama"
    r = client.patch("/api/settings", json={"ai_routing.anatomy": "inventado"})
    assert r.status_code == 422


# ------------------------------------------------------------------ segurança da chave


def _rotas_get_sem_parametro() -> list[str]:
    """Rotas GET da API sem parâmetro no caminho, lidas do OpenAPI (inclui todos os routers)."""
    from adspy.api.main import app

    return sorted(
        caminho for caminho, metodos in app.openapi()["paths"].items()
        if "get" in metodos and "{" not in caminho and caminho.startswith("/api")
    )


def test_nenhuma_rota_get_devolve_a_chave(client, db_session):
    client.put("/api/settings/ai-key", json={"key": CHAVE})
    client.put("/api/settings/ai-key", json={"provider": "openai_compat", "key": CHAVE_COMPAT})
    assert get_setting(db_session, llm.API_KEY_SETTING) == CHAVE  # gravou de verdade
    rotas = _rotas_get_sem_parametro()
    assert "/api/settings" in rotas and "/api/ai/providers" in rotas
    for rota in rotas:
        r = client.get(rota)
        assert CHAVE not in r.text and CHAVE_COMPAT not in r.text, rota


def test_get_settings_nao_lista_chaves(client):
    client.put("/api/settings/ai-key", json={"key": CHAVE})
    r = client.get("/api/settings")
    assert r.status_code == 200 and CHAVE not in r.text
    assert "ai_api_key" not in r.text


def test_respostas_de_escrita_nao_devolvem_a_chave(client, monkeypatch):
    respostas = [
        client.put("/api/settings/ai-key", json={"key": CHAVE}),
        client.put("/api/settings/ai-provider", json={"provider": "deepseek"}),
        client.delete("/api/settings/ai-key"),
    ]

    def recusa(key, prov=None):
        raise ErroHTTP(401, f"invalid key {key}")

    monkeypatch.setattr(llm, "build_client", recusa)
    respostas.append(client.post("/api/settings/ai-key/test", json={"key": CHAVE}))
    for r in respostas:
        assert CHAVE not in r.text


def test_logs_nao_imprimem_a_chave(client, db_session, caplog, monkeypatch):
    caplog.set_level(logging.DEBUG)
    client.put("/api/settings/ai-key", json={"key": CHAVE})

    def falha(**kw):
        raise ErroHTTP(500, f"erro interno com a chave {CHAVE}")

    cli = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=falha)))
    with pytest.raises(llm.LLMError) as exc:
        llm.complete([{"role": "user", "content": "x"}], client=cli)
    assert CHAVE not in str(exc.value)
    assert exc.value.__cause__ is None and exc.value.__suppress_context__ is True
    client.post("/api/settings/ai-key/test", json={"key": CHAVE})
    assert CHAVE not in caplog.text
