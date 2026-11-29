"""Lista de modelos carregada do fornecedor e OpenRouter (plano v6, E0).

Nenhum teste usa internet: o catálogo vem de respostas de exemplo e os clientes são falsos.
As chaves daqui são inventadas.
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import httpx
import pytest

from adspy.jobs.scheduler import get_setting
from adspy.modeling import llm
from adspy.modeling.providers import catalog, openrouter

CHAVE_MUAPI = "a7" + "5" * 58 + "beef"  # 64 caracteres hexadecimais, como as do muapi
CHAVE_OR = "sk-or-v1-chave-de-teste-0123456789abcdef"


def _muapi_modelo(nome: str, campos: list[str], **extra) -> dict:
    return {
        "name": nome, "category": "Text to Text", "family": "text-generation", "cost": 0.0001,
        "is_enabled": 1, "is_coming_soon": False, "input_fields": campos, **extra,
    }


TEXTO = ["prompt", "system_prompt"]
MUAPI_RESPOSTA = {
    "total": 9,
    "currency": "USD",
    "models": [
        _muapi_modelo("gpt-5-mini", TEXTO),
        _muapi_modelo("claude-haiku-5-5", ["prompt", "image_url", "system_prompt"], cost=0.0002),
        _muapi_modelo("deepseek-v4-flash", [*TEXTO, "image_url", "temperature", "max_tokens"]),
        _muapi_modelo("claude-sonnet-4-6", TEXTO, cost=1.0),  # preço de cadastro errado
        _muapi_modelo("any-llm", [*TEXTO, "model"], family="llm"),  # roteador: pede `model`
        _muapi_modelo("gpt-codex", ["prompt"]),  # sem system_prompt
        _muapi_modelo("desligado", TEXTO, is_enabled=0),
        _muapi_modelo("em-breve", TEXTO, is_coming_soon=True),
        _muapi_modelo("flux-dev", ["prompt"], category="Text to Image", family="flux"),
        _muapi_modelo("seo-writer", TEXTO, family="seo"),
    ],
}

OPENROUTER_RESPOSTA = {
    "data": [
        {
            "id": "openai/gpt-4o-mini", "name": "OpenAI: GPT-4o-mini", "context_length": 128000,
            "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]},
            "pricing": {"prompt": "0.00000015", "completion": "0.0000006"},
        },
        {
            "id": "deepseek/deepseek-v4-flash:free", "name": "DeepSeek V4 Flash (free)",
            "context_length": 64000,
            "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
            "pricing": {"prompt": "0", "completion": "0"},
        },
        {
            "id": "google/gemini-2.5-flash-image", "name": "Gemini imagem",
            "architecture": {"input_modalities": ["text"], "output_modalities": ["image"]},
            "pricing": {"prompt": "0.0000003", "completion": "0.0000025"},
        },
        {
            "id": "~anthropic/claude-latest", "name": "Atalho", "context_length": 200000,
            "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
            "pricing": {"prompt": "-1", "completion": "-1"},
        },
    ]
}


@pytest.fixture(autouse=True)
def _sem_chave_no_env(monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    monkeypatch.setattr(llm.settings, "muapi_api_key", "")
    monkeypatch.setattr(llm.settings, "llm_provider", "deepseek")


class ClienteFalso:
    """Cliente que aceita a chave e devolve os modelos fixos, como o do muapi."""

    def __init__(self, modelos=(), balance_usd=None):
        self.balance_usd = balance_usd
        self.models = SimpleNamespace(
            list=lambda: SimpleNamespace(data=[SimpleNamespace(id=m) for m in modelos])
        )


def _fornecedor_falso(monkeypatch, *, modelos=(), saldo=None, catalogo=None):
    """Troca o cliente e a rota pública do catálogo. Devolve as chaves e os endereços usados."""
    vistos = {"chaves": [], "urls": []}

    def cliente(key, prov=None):
        vistos["chaves"].append((key, prov))
        return ClienteFalso(modelos, saldo)

    def buscar(url):
        vistos["urls"].append(url)
        if isinstance(catalogo, Exception):
            raise catalogo
        return catalogo

    monkeypatch.setattr(llm, "build_client", cliente)
    monkeypatch.setattr(catalog, "http_get_json", buscar)
    return vistos


# ------------------------------------------------------------------ catálogo


def test_catalogo_do_muapi_so_traz_modelo_de_conversa_que_o_app_sabe_chamar():
    itens = catalog.parse_muapi(MUAPI_RESPOSTA)
    assert [i["id"] for i in itens] == [
        "claude-haiku-5-5", "claude-sonnet-4-6", "deepseek-v4-flash", "gpt-5-mini",
    ]
    por_id = {i["id"]: i for i in itens}
    assert por_id["claude-haiku-5-5"]["vision"] is True and por_id["gpt-5-mini"]["vision"] is False
    assert por_id["claude-haiku-5-5"]["price_ref_usd"] == 0.0002
    assert por_id["claude-sonnet-4-6"]["price_ref_usd"] is None  # 1.0 é erro de cadastro
    assert all(i["free"] is False and i["price_in_per_m"] is None for i in itens)
    assert catalog.parse_muapi(None) == [] and catalog.parse_muapi({"models": "x"}) == []


def test_catalogo_da_openrouter_traz_preco_por_milhao_visao_e_gratis():
    itens = catalog.parse_openrouter(OPENROUTER_RESPOSTA)
    por_id = {i["id"]: i for i in itens}
    assert "google/gemini-2.5-flash-image" not in por_id  # não responde em texto
    mini = por_id["openai/gpt-4o-mini"]
    assert (mini["price_in_per_m"], mini["price_out_per_m"]) == (0.15, 0.6)
    assert mini["vision"] is True and mini["free"] is False and mini["context"] == 128000
    assert mini["name"] == "OpenAI: GPT-4o-mini"
    gratis = por_id["deepseek/deepseek-v4-flash:free"]
    assert gratis["free"] is True and gratis["vision"] is False
    atalho = por_id["~anthropic/claude-latest"]  # preço -1 = variável: fica sem preço
    assert atalho["price_in_per_m"] is None and atalho["free"] is False
    assert catalog.parse_openrouter({}) == []


def test_fetch_usa_a_rota_publica_de_cada_fornecedor(monkeypatch):
    urls = []
    monkeypatch.setattr(catalog, "http_get_json", lambda url: urls.append(url) or {})
    assert catalog.fetch("muapi") == [] and catalog.fetch("openrouter", "https://or.test/v1/") == []
    assert urls == ["https://api.muapi.ai/api/v1/models", "https://or.test/v1/models"]
    assert catalog.fetch("openai_compat") is None and catalog.fetch("ollama") is None
    assert [i["id"] for i in catalog.plain(["a", "b", "a", ""])] == ["a", "b"]


# ------------------------------------------------------------------ cliente da OpenRouter


def test_openrouter_confere_a_chave_sem_gastar_e_guarda_o_que_resta():
    pedidos = []

    def handler(req):
        pedidos.append((req.method, str(req.url), req.headers.get("authorization")))
        return httpx.Response(200, json={"data": {"label": "x", "limit_remaining": 7.25}})

    cli = openrouter.OpenRouterClient(CHAVE_OR, transport=httpx.MockTransport(handler))
    assert cli.models.list().data == [] and cli.balance_usd == 7.25
    assert pedidos == [("GET", "https://openrouter.ai/api/v1/key", f"Bearer {CHAVE_OR}")]
    assert CHAVE_OR not in repr(cli)

    sem_limite = openrouter.OpenRouterClient(
        CHAVE_OR,
        transport=httpx.MockTransport(
            lambda req: httpx.Response(200, json={"data": {"limit_remaining": None}})
        ),
    )
    sem_limite.models.list()
    assert sem_limite.balance_usd is None


def test_openrouter_chave_recusada_vira_erro_de_chave():
    cli = openrouter.OpenRouterClient(
        CHAVE_OR, transport=httpx.MockTransport(lambda req: httpx.Response(401, json={}))
    )
    with pytest.raises(httpx.HTTPStatusError) as exc:
        cli.models.list()
    assert isinstance(llm.classify_error(exc.value, secrets=[CHAVE_OR]), llm.LLMAuthError)


def test_openrouter_custo_vem_da_resposta():
    uso = SimpleNamespace(cost=0.000123, prompt_tokens=1000, completion_tokens=1000)
    assert openrouter.response_cost(SimpleNamespace(usage=uso)) == Decimal("0.00012")
    extra = SimpleNamespace(model_extra={"cost": "0.5"}, prompt_tokens=1, completion_tokens=1)
    assert openrouter.response_cost(SimpleNamespace(usage=extra)) == Decimal("0.50000")
    # sem o campo: estimativa por tokens
    sem = SimpleNamespace(prompt_tokens=1_000_000, completion_tokens=0)
    assert openrouter.response_cost(SimpleNamespace(usage=sem)) > 0


def test_openrouter_e_fornecedor_com_visao_e_modelo_livre():
    spec = llm.PROVIDERS["openrouter"]
    assert spec.needs_key and spec.paid and spec.free_model and "vision" in spec.capabilities
    assert llm.model_name(provider="openrouter") == "google/gemini-2.5-flash"
    assert llm.model_allowed("openrouter", "anthropic/claude-sonnet-5.5:beta")
    assert not llm.model_allowed("openrouter", "~anthropic/claude-latest")
    assert llm.looks_like_api_key(CHAVE_OR)


# ------------------------------------------------------------------ muapi: modelos além do DeepSeek


def test_muapi_repete_so_com_o_texto_quando_o_modelo_recusa_os_ajustes():
    envios = []

    def handler(req):
        if req.method == "POST":
            import json

            corpo = json.loads(req.content)
            envios.append(corpo)
            if "temperature" in corpo:
                return httpx.Response(422, json={"detail": "extra fields not permitted"})
            return httpx.Response(200, json={"request_id": "req-9"})
        return httpx.Response(
            200, json={"status": "completed", "outputs": ["oi"], "cost": {"amount_usd": 0.0002}}
        )

    cli = llm.MuapiClient(
        CHAVE_MUAPI, "https://muapi.test/api/v1", transport=httpx.MockTransport(handler),
        sleep=lambda s: None, poll_interval_s=0,
    )
    r = cli.chat.completions.create(
        model="gpt-5-mini",
        messages=[{"role": "system", "content": "S."}, {"role": "user", "content": "olá"}],
    )
    assert r.choices[0].message.content == "oi" and r.cost_usd == Decimal("0.0002")
    assert len(envios) == 2 and set(envios[0]) > {"prompt", "system_prompt"}
    assert envios[1] == {"prompt": "olá", "system_prompt": "S."}


# ------------------------------------------------------------------ rota: chave e lista de modelos


def test_carregar_modelos_do_muapi_grava_a_chave_e_libera_os_modelos(
    client, db_session, monkeypatch
):
    # antes da carga, só os modelos fixos valem
    r = client.put("/api/settings/ai-provider", json={"provider": "muapi", "model": "gpt-5-mini"})
    assert r.status_code == 422 and "Modelo desconhecido" in r.json()["detail"]
    vazio = client.get("/api/settings/ai-models?provider=muapi").json()
    assert vazio == {
        "provider": "muapi", "model": "deepseek-v4-flash", "fetched_at": None, "items": [],
    }

    vistos = _fornecedor_falso(
        monkeypatch, modelos=llm.MUAPI_MODELS, saldo=14.6126, catalogo=MUAPI_RESPOSTA
    )
    r = client.post(
        "/api/settings/ai-models/load", json={"provider": "muapi", "key": f" {CHAVE_MUAPI} "}
    )
    assert r.status_code == 200, r.text
    assert CHAVE_MUAPI not in r.text  # a chave nunca volta
    d = r.json()
    assert d["ok"] is True and d["loaded"] is True and d["key_saved"] is True
    assert d["message"] == (
        "Chave aceita e gravada. 4 modelos carregados. Saldo no fornecedor: US$ 14.61."
    )
    assert d["balance_usd"] == 14.6126 and d["fetched_at"]
    assert [i["id"] for i in d["items"]] == [
        "claude-haiku-5-5", "claude-sonnet-4-6", "deepseek-v4-flash", "gpt-5-mini",
    ]
    assert vistos["chaves"] == [(CHAVE_MUAPI, "muapi")]
    assert vistos["urls"] == [llm.base_url_for("muapi").rstrip("/") + "/models"]
    assert get_setting(db_session, llm.MUAPI_API_KEY_SETTING) == CHAVE_MUAPI
    assert get_setting(db_session, llm.ENABLED_SETTING) is True
    assert get_setting(db_session, llm.CATALOG_IDS_SETTING) == {
        "muapi": ["claude-haiku-5-5", "claude-sonnet-4-6", "deepseek-v4-flash", "gpt-5-mini"]
    }

    # a lista fica guardada e a tela lê de novo sem ir ao fornecedor
    guardado = client.get("/api/settings/ai-models?provider=muapi").json()
    assert guardado["items"] == d["items"] and guardado["fetched_at"] == d["fetched_at"]
    assert len(vistos["urls"]) == 1

    # agora o modelo da lista pode ser escolhido, e o worker (outro processo) também o aceita
    r = client.put("/api/settings/ai-provider", json={"provider": "muapi", "model": "gpt-5-mini"})
    assert r.status_code == 200 and r.json()["model"] == "gpt-5-mini"
    llm.forget_db_key()
    assert llm.model_name(provider="muapi") == "deepseek-v4-flash"  # sem ler o banco: padrão
    assert llm.model_name(db_session) == "gpt-5-mini"
    assert llm.available_models("muapi") == list(llm.MUAPI_MODELS)  # as sugestões não mudam

    # o teste de conexão reconhece o modelo da lista carregada
    t = client.post("/api/settings/ai-key/test", json={"provider": "muapi"}).json()
    assert t["model"] == "gpt-5-mini" and t["model_available"] is True
    assert t["message"].startswith("Chave aceita. Modelo gpt-5-mini disponível.")

    # modelo fora da lista continua recusado
    r = client.put("/api/settings/ai-provider", json={"provider": "muapi", "model": "gpt-9"})
    assert r.status_code == 422


def test_atualizar_a_lista_usa_a_chave_ja_gravada(client, db_session, monkeypatch):
    client.put("/api/settings/ai-key", json={"key": CHAVE_MUAPI, "provider": "muapi"})
    client.put("/api/settings/ai-provider", json={"provider": "muapi"})
    vistos = _fornecedor_falso(monkeypatch, modelos=llm.MUAPI_MODELS, catalogo=MUAPI_RESPOSTA)
    r = client.post("/api/settings/ai-models/load")  # sem corpo: fornecedor ativo, chave gravada
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["provider"] == "muapi" and d["key_saved"] is False and d["balance_usd"] is None
    assert d["message"] == "Chave aceita. 4 modelos carregados."
    assert vistos["chaves"] == [(CHAVE_MUAPI, "muapi")]


def test_carregar_sem_chave_chave_ruim_e_chave_recusada(client, db_session, monkeypatch):
    vistos = _fornecedor_falso(monkeypatch, catalogo=MUAPI_RESPOSTA)
    r = client.post("/api/settings/ai-models/load", json={"provider": "muapi"})
    assert r.status_code == 409 and "Cole a chave" in r.json()["detail"]
    r = client.post("/api/settings/ai-models/load", json={"provider": "muapi", "key": "xxx"})
    assert r.status_code == 422 and "64 letras" in r.json()["detail"]
    assert client.post("/api/settings/ai-models/load", json={"provider": "x"}).status_code == 422
    assert vistos == {"chaves": [], "urls": []}  # nada foi ao fornecedor

    class Recusa(Exception):
        status_code = 401

    def recusa(key, prov=None):
        raise Recusa(f"invalid key {key}")

    monkeypatch.setattr(llm, "build_client", recusa)
    r = client.post("/api/settings/ai-models/load", json={"provider": "muapi", "key": CHAVE_MUAPI})
    assert r.status_code == 400 and "recusou a chave" in r.json()["detail"]
    assert CHAVE_MUAPI not in r.text
    assert get_setting(db_session, llm.MUAPI_API_KEY_SETTING) is None  # chave recusada não grava
    assert vistos["urls"] == []


def test_lista_fora_do_ar_nao_perde_a_chave(client, db_session, monkeypatch):
    _fornecedor_falso(
        monkeypatch, modelos=llm.MUAPI_MODELS,
        catalogo=RuntimeError(f"timeout falando com o fornecedor, chave {CHAVE_MUAPI}"),
    )
    r = client.post("/api/settings/ai-models/load", json={"provider": "muapi", "key": CHAVE_MUAPI})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["loaded"] is False and d["key_saved"] is True and d["items"] == []
    assert "Não consegui carregar a lista" in d["message"] and CHAVE_MUAPI not in r.text
    assert get_setting(db_session, llm.MUAPI_API_KEY_SETTING) == CHAVE_MUAPI
    assert get_setting(db_session, llm.CATALOG_IDS_SETTING) is None


def test_carregar_modelos_da_openrouter(client, db_session, monkeypatch):
    vistos = _fornecedor_falso(monkeypatch, saldo=3.5, catalogo=OPENROUTER_RESPOSTA)
    r = client.post(
        "/api/settings/ai-models/load", json={"provider": "openrouter", "key": CHAVE_OR}
    )
    assert r.status_code == 200, r.text
    d = r.json()
    # o atalho que começa com "~" não é um nome de modelo aceito e fica de fora
    assert [i["id"] for i in d["items"]] == [
        "deepseek/deepseek-v4-flash:free", "openai/gpt-4o-mini",
    ]
    assert d["items"][0]["free"] is True and d["items"][1]["price_in_per_m"] == 0.15
    assert d["message"].startswith("Chave aceita e gravada. 2 modelos carregados.")
    assert vistos["urls"] == ["https://openrouter.ai/api/v1/models"]
    assert get_setting(db_session, openrouter.OPENROUTER_KEY_SETTING) == CHAVE_OR
    # fornecedor que aceita modelo digitado não precisa da lista de nomes em memória
    assert get_setting(db_session, llm.CATALOG_IDS_SETTING) is None

    r = client.put(
        "/api/settings/ai-provider",
        json={"provider": "openrouter", "model": "deepseek/deepseek-v4-flash:free"},
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["provider"] == "openrouter" and d["model"] == "deepseek/deepseek-v4-flash:free"
    assert d["enabled"] is True and CHAVE_OR not in r.text
    aberta = {p["id"]: p for p in d["providers"]}["openrouter"]
    assert aberta["configured"] is True and aberta["source"] == "app"
    assert aberta["masked"] and "…" in aberta["masked"]


def test_fornecedor_sem_catalogo_publico_usa_os_nomes_do_teste_de_conexao(
    client, db_session, monkeypatch
):
    vistos = _fornecedor_falso(monkeypatch, modelos=("llama3.2", "qwen3:8b"))
    r = client.post("/api/settings/ai-models/load", json={"provider": "ollama"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert [i["id"] for i in d["items"]] == ["llama3.2", "qwen3:8b"]
    assert d["message"] == "Conectado. 2 modelos carregados." and d["key_saved"] is False
    assert vistos["urls"] == [] and d["items"][0]["vision"] is None


def test_rotas_da_lista_de_modelos_no_openapi(client):
    caminhos = client.get("/openapi.json").json()["paths"]
    assert set(caminhos["/api/settings/ai-models"]) == {"get"}
    assert set(caminhos["/api/settings/ai-models/load"]) == {"post"}
