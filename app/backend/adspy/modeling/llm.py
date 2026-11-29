"""Camada de IA (plano-backend §11.4, plano v4 T2): fornecedores plugáveis, custo e teto mensal.

Contrato usado por `analyze.py`, `brief.py`, `opportunity_ai.py` e pelas rotas:

- **Fornecedores** (`adspy.modeling.providers`): `deepseek` (API da DeepSeek), `muapi`
  (muapi.ai, vários modelos no formato "envia e consulta"), `openrouter` (OpenRouter, centenas de
  modelos no formato da OpenAI), `openai_compat` (qualquer serviço compatível com a OpenAI:
  endereço + chave + modelo) e `ollama` (local, sem chave, custo 0).
- **Lista de modelos** (plano v6, E0): o botão "carregar modelos" da tela busca o catálogo do
  fornecedor (`providers/catalog.py`) e grava em `ai_model_catalog_<fornecedor>` (lista rica, só
  para a tela) e em `ai_model_ids` (só os nomes, dos fornecedores que não aceitam modelo
  digitado). `ai_model_ids` é lido junto com o resto para o worker aceitar o modelo escolhido.
- **Configurações no banco** (tabela `settings`, gravadas pela tela): `ai_provider` (ativo),
  `ai_model` (`{fornecedor: modelo}`), `ai_base_url` (`{fornecedor: endereço}`, só compatível e
  Ollama), uma chave por fornecedor (`ai_api_key` para a DeepSeek, `ai_api_key_muapi`,
  `ai_api_key_openrouter`, `ai_api_key_openai_compat`; o Ollama não usa), `ai_on` (interruptor;
  sem a linha, ligado), `ai_monthly_cap_usd` e `ai_routing` (`{tarefa: "padrao" | fornecedor}`).
  Sem escolha na tela, valem `LLM_PROVIDER`, `LLM_MODEL`, `MUAPI_MODEL`, `DEEPSEEK_API_KEY` e
  `MUAPI_API_KEY` do `.env`.
- `is_enabled()`: interruptor ligado e o fornecedor tem o que precisa (chave e endereço).
  `check_available(session, task=...)` e `status(session)` leem o banco e guardam tudo em memória
  para as chamadas sem sessão (`complete`, cliente).
- `check_available(session, task=...)`: levanta `LLMDisabledError` (desligada ou sem chave) ou
  `LLMBudgetError` (teto do mês). A conferência do teto roda sob `pg_advisory_xact_lock`, a mesma
  trava usada ao registrar o custo (`lock_budget`), para duas tarefas não passarem juntas.
  Fornecedor local (Ollama) não custa nada e não esbarra no teto.
- `complete(messages, *, json=False, client=None, task=None) -> (texto, custo_usd)`: uma chamada,
  no fornecedor da tarefa (`ai_routing`) ou no ativo. Erros do fornecedor viram `LLMAuthError`
  (chave), `LLMCreditError` (saldo), `LLMNetworkError`/`LLMLocalDownError` (rede ou Ollama
  fechado) ou `LLMError`; cada um tem `ai_error` para a tela.
- `complete_json(messages, *, client=None, task=None) -> (dict, custo_usd)`: pede JSON; se a
  resposta não for JSON válido, repete uma vez; os custos das duas chamadas somam.
- `monthly_spent_usd(session)`: soma de `creative_analyses.cost_usd` (analisadas no mês),
  `modeling_briefs.cost_usd` e `ai_results.cost_usd` (criados no mês), em UTC.

Chaves nunca saem daqui inteiras: a tela recebe só `mask_key(...)` e mensagens de erro passam por
`redact(...)`.

Testes não acessam a internet: passe `client=` (objeto com `.chat.completions.create`) ou use
`set_client_factory(...)` para trocar a fábrica do cliente.
"""

from __future__ import annotations

import json as _json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.jobs.scheduler import get_setting, set_setting
from adspy.modeling.providers import SPECS, ChatProvider, ProviderSpec
from adspy.modeling.providers.base import (  # noqa: F401 - reexportados (nomes antigos)
    PRICE_INPUT_PER_M,
    PRICE_OUTPUT_PER_M,
    estimate_cost,
    response_cost,
)
from adspy.modeling.providers.errors import (  # noqa: F401 - reexportados
    AI_ERRORS,
    AUTH_MESSAGE,
    BUDGET_MESSAGE,
    DISABLED_MESSAGE,
    SWITCH_OFF_MESSAGE,
    LLMAuthError,
    LLMBudgetError,
    LLMCreditError,
    LLMDisabledError,
    LLMError,
    LLMLocalDownError,
    LLMNetworkError,
    LLMResponseError,
    MuapiError,
    classify_error,
)
from adspy.modeling.providers.errors import redact as _redact
from adspy.modeling.providers.muapi import (  # noqa: F401 - reexportados
    MUAPI_DEFAULT_MAX_TOKENS,
    MUAPI_JSON_HINT,
    MUAPI_MODELS,
    MUAPI_POLL_INTERVAL_S,
    MUAPI_TIMEOUT_S,
    MuapiClient,
    MuapiResponse,
    messages_to_prompt,
)
from adspy.models import AiResult, CreativeAnalysis, ModelingBrief, Setting

INVALID_KEY_MESSAGE = (
    "Chave de IA recusada pelo fornecedor. Confira a chave em Configurações → Inteligência "
    "artificial."
)
DEFAULT_MONTHLY_CAP_USD = 5.0

PROVIDER_SETTING = "ai_provider"  # fornecedor ativo escolhido na tela
MODEL_SETTING = "ai_model"  # modelo escolhido na tela, por fornecedor: {"muapi": "deepseek-v4-pro"}
BASE_URL_SETTING = "ai_base_url"  # endereço por fornecedor: {"ollama": "http://..."}
# interruptor "Usar a IA" (sem a linha: ligado). `ai_enabled`, do seed antigo, nunca foi lido e
# continua sem uso: bancos antigos têm `false` gravado ali e não podem desligar a IA por isso.
ENABLED_SETTING = "ai_on"
CAP_SETTING = "ai_monthly_cap_usd"
ROUTING_SETTING = "ai_routing"  # {tarefa: "padrao" | fornecedor}
# nomes dos modelos carregados pelo botão da tela, por fornecedor: {"muapi": ["gpt-5-mini", ...]}
CATALOG_IDS_SETTING = "ai_model_ids"
CATALOG_SETTING_PREFIX = "ai_model_catalog_"  # + fornecedor: {"fetched_at": ..., "items": [...]}
CATALOG_MAX_ITEMS = 1500
API_KEY_SETTING = SPECS["deepseek"].key_setting or "ai_api_key"  # chave da DeepSeek (nome mantido)
MUAPI_API_KEY_SETTING = SPECS["muapi"].key_setting or "ai_api_key_muapi"
COMPAT_API_KEY_SETTING = SPECS["openai_compat"].key_setting or "ai_api_key_openai_compat"

# tarefas que podem ir para um fornecedor diferente do ativo (`ai_routing`)
TASKS: dict[str, str] = {
    "anatomy": "Anatomia do anúncio",
    "translate_adapt": "Tradução e adaptação para o Brasil",
    "opportunity_verdict": "Veredito da oportunidade",
    "executive_summary": "Resumo executivo do produto",
    "vision": "O que aparece no vídeo",
}
ROUTE_DEFAULT = "padrao"

# número fixo da trava de transação (`pg_advisory_xact_lock`) do teto de gasto com IA
BUDGET_LOCK_KEY = 7_340_001

Messages = list[dict[str, Any]]
Provider = ProviderSpec  # nome antigo
PROVIDERS: dict[str, ProviderSpec] = SPECS
DEFAULT_PROVIDER = "deepseek"

# erros em que repetir a tarefa não adianta (a fila marca como falha definitiva)
NO_RETRY_ERRORS: tuple[type[LLMError], ...] = (
    LLMDisabledError, LLMBudgetError, LLMAuthError, LLMCreditError,
)

_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,79}$")


def looks_like_api_key(value: str) -> bool:
    """Separa uma chave de verdade de um valor de exemplo (`chave_nao_configurada`, `xxx`...).

    Chaves de fornecedores compatíveis com a API da OpenAI começam com `sk-`; para outros
    fornecedores (o muapi usa 64 caracteres hexadecimais) aceita-se um valor longo (32+
    caracteres) com dígitos. Espaços ou caracteres fora do ASCII nunca fazem parte de uma chave.
    """
    key = value.strip()
    if not key or any(ch.isspace() for ch in key) or not key.isascii():
        return False
    if key.startswith("sk-") and len(key) >= 20:
        return True
    return len(key) >= 32 and any(ch.isdigit() for ch in key)


def valid_model_name(value: str) -> bool:
    """Nome de modelo digitado: letras, números e `. _ : / @ + -`, até 80 caracteres."""
    return bool(_MODEL_RE.match(value.strip()))


def normalize_base_url(value: str) -> str:
    """Endereço da API: `http(s)://...` sem barra no fim. Levanta ValueError em pt-BR."""
    url = value.strip().rstrip("/")
    if not url:
        return ""
    if not re.match(r"^https?://[^\s/]+", url) or len(url) > 300 or not url.isascii():
        raise ValueError(
            "Endereço inválido. Use o formato http://servidor:porta/v1 ou https://api.servico.com/v1."
        )
    return url


# ------------------------------------------------------------------ fornecedor, modelo e chave

# Última leitura do banco neste processo ("" / {} = nada gravado pela tela).
_db_provider: str = ""
_db_models: dict[str, str] = {}
_db_keys: dict[str, str] = {}
_db_base_urls: dict[str, str] = {}
_db_enabled: bool = True
_db_routing: dict[str, str] = {}
_db_catalog_ids: dict[str, frozenset[str]] = {}


def provider_ids() -> list[str]:
    return list(PROVIDERS)


def _valid_provider(value: Any) -> str:
    return value if isinstance(value, str) and value in PROVIDERS else ""


def _str_dict(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {p: v for p, v in value.items() if p in PROVIDERS and isinstance(v, str)}


def _catalog_ids(value: Any) -> dict[str, frozenset[str]]:
    """`ai_model_ids` do banco, só com fornecedor conhecido e nome de modelo bem formado."""
    if not isinstance(value, dict):
        return {}
    return {
        pid: frozenset(m for m in nomes if isinstance(m, str) and valid_model_name(m))
        for pid, nomes in value.items()
        if pid in PROVIDERS and isinstance(nomes, list)
    }


def _settings_keys() -> list[str]:
    chaves = [p.key_setting for p in PROVIDERS.values() if p.key_setting]
    return [
        PROVIDER_SETTING, MODEL_SETTING, BASE_URL_SETTING, ENABLED_SETTING, ROUTING_SETTING,
        CATALOG_IDS_SETTING, *chaves,
    ]


def refresh_db_key(session: Session) -> str:
    """Lê fornecedor, modelos, endereços, chaves, interruptor e roteamento gravados na tela.

    Guarda tudo em memória e devolve a chave do fornecedor ativo gravada pela tela ("" se não
    houver).
    """
    global _db_provider, _db_models, _db_keys, _db_base_urls, _db_enabled, _db_routing
    global _db_catalog_ids
    linhas = dict(
        session.execute(
            select(Setting.key, Setting.value).where(Setting.key.in_(_settings_keys()))
        ).all()
    )
    _db_provider = _valid_provider(linhas.get(PROVIDER_SETTING))
    _db_models = _str_dict(linhas.get(MODEL_SETTING))
    urls: dict[str, str] = {}
    for pid, url in _str_dict(linhas.get(BASE_URL_SETTING)).items():
        try:
            if PROVIDERS[pid].base_url_editable and normalize_base_url(url):
                urls[pid] = normalize_base_url(url)
        except ValueError:
            continue
    _db_base_urls = urls
    chaves: dict[str, str] = {}
    for pid, prov in PROVIDERS.items():
        valor = linhas.get(prov.key_setting) if prov.key_setting else None
        if isinstance(valor, str) and looks_like_api_key(valor):
            chaves[pid] = valor.strip()
    _db_keys = chaves
    ligado = linhas.get(ENABLED_SETTING)
    _db_enabled = ligado if isinstance(ligado, bool) else True
    rotas = linhas.get(ROUTING_SETTING)
    _db_routing = (
        {t: r for t, r in rotas.items() if t in TASKS and isinstance(r, str)}
        if isinstance(rotas, dict) else {}
    )
    _db_catalog_ids = _catalog_ids(linhas.get(CATALOG_IDS_SETTING))
    return _db_keys.get(active_provider(), "")


def forget_db_key() -> None:
    """Esquece o que foi lido do banco (testes e remoção pela tela)."""
    global _db_provider, _db_models, _db_keys, _db_base_urls, _db_enabled, _db_routing
    global _db_catalog_ids
    _db_provider = ""
    _db_models = {}
    _db_keys = {}
    _db_base_urls = {}
    _db_enabled = True
    _db_routing = {}
    _db_catalog_ids = {}


def active_provider(session: Session | None = None) -> str:
    """Fornecedor em uso: o escolhido na tela; senão `LLM_PROVIDER` do `.env`; senão DeepSeek."""
    if session is not None:
        refresh_db_key(session)
    return _db_provider or _valid_provider(settings.llm_provider) or DEFAULT_PROVIDER


def needs_key(provider: str) -> bool:
    return PROVIDERS[provider].needs_key


def _env_key(provider: str) -> str:
    if provider == "muapi":
        env = settings.muapi_api_key
    elif provider == "deepseek":
        env = settings.deepseek_api_key
    else:
        return ""  # OpenRouter, compatível e Ollama: só pela tela
    return env.strip() if looks_like_api_key(env) else ""


def resolved_key(session: Session | None = None, provider: str | None = None) -> str:
    """Chave em uso do fornecedor: a gravada em Configurações tem prioridade; senão, a do `.env`."""
    if session is not None:
        refresh_db_key(session)
    provider = provider or active_provider()
    if not needs_key(provider):
        return ""
    return _db_keys.get(provider) or _env_key(provider)


def key_source(session: Session | None = None, provider: str | None = None) -> str | None:
    """De onde vem a chave em uso: "app" (Configurações), "env" (`.env`) ou None (nenhuma)."""
    if session is not None:
        refresh_db_key(session)
    provider = provider or active_provider()
    if _db_keys.get(provider):
        return "app"
    return "env" if _env_key(provider) else None


def known_secrets() -> list[str]:
    """Todas as chaves conhecidas (para tirar de mensagens e logs)."""
    env = [_env_key(p) for p in PROVIDERS]
    return [k for k in {*_db_keys.values(), *env} if k]


def redact(text_: str) -> str:
    """Mensagem sem nenhuma chave (as conhecidas e qualquer coisa com cara de chave)."""
    return _redact(text_, known_secrets())


def mask_key(key: str) -> str | None:
    """`sk-1…cd45`: o começo e os 4 últimos caracteres, para a tela. None sem chave."""
    key = key.strip()
    if not key:
        return None
    inicio = key[:4] if key.startswith("sk-") else key[:2]
    return f"{inicio}…{key[-4:]}"


def base_url_for(provider: str | None = None) -> str:
    """Endereço da API do fornecedor: o da tela (compatível, Ollama) ou o padrão/`.env`."""
    provider = provider or active_provider()
    if provider == "deepseek":
        return settings.llm_base_url
    if provider == "muapi":
        return settings.muapi_base_url
    spec = PROVIDERS[provider]
    return _db_base_urls.get(provider) or spec.default_base_url


def available_models(provider: str | None = None) -> list[str]:
    """Modelos sugeridos que a tela oferece para o fornecedor (alguns aceitam outro digitado)."""
    provider = provider or active_provider()
    if provider == "muapi":
        return list(MUAPI_MODELS)
    if provider == "deepseek":
        return list(dict.fromkeys([settings.llm_model, *PROVIDERS["deepseek"].suggested_models]))
    return list(PROVIDERS[provider].suggested_models)


def model_allowed(provider: str, model: str) -> bool:
    """Modelo aceito: da lista fixa, do catálogo carregado pela tela, ou digitado se permitido."""
    model = model.strip()
    if model in available_models(provider) or model in _db_catalog_ids.get(provider, ()):
        return True
    return PROVIDERS[provider].free_model and valid_model_name(model)


def catalog_setting(provider: str) -> str:
    return CATALOG_SETTING_PREFIX + provider


def save_catalog(
    session: Session, provider: str, items: list[dict[str, Any]], now: datetime | None = None
) -> dict[str, Any]:
    """Grava a lista de modelos carregada do fornecedor e devolve o que ficou gravado.

    Nomes fora do formato aceito (`valid_model_name`) ficam de fora. Para fornecedor que não
    aceita modelo digitado, os nomes também vão para `ai_model_ids`, que todo processo lê.
    Quem chama faz o commit e o `refresh_db_key`.
    """
    limpos = [
        i for i in items if isinstance(i, dict) and valid_model_name(str(i.get("id") or ""))
    ][:CATALOG_MAX_ITEMS]
    gravado = {
        "fetched_at": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        "items": limpos,
    }
    set_setting(session, catalog_setting(provider), gravado)
    if not PROVIDERS[provider].free_model:
        nomes = get_setting(session, CATALOG_IDS_SETTING, {}) or {}
        nomes = dict(nomes) if isinstance(nomes, dict) else {}
        nomes[provider] = [i["id"] for i in limpos]
        set_setting(session, CATALOG_IDS_SETTING, nomes)
    return gravado


def load_catalog(session: Session, provider: str) -> dict[str, Any]:
    """Lista de modelos gravada para o fornecedor: `{"fetched_at": str | None, "items": [...]}`."""
    valor = get_setting(session, catalog_setting(provider), None)
    if not isinstance(valor, dict) or not isinstance(valor.get("items"), list):
        return {"fetched_at": None, "items": []}
    itens = [i for i in valor["items"] if isinstance(i, dict) and isinstance(i.get("id"), str)]
    quando = valor.get("fetched_at")
    return {"fetched_at": quando if isinstance(quando, str) else None, "items": itens}


def model_name(session: Session | None = None, provider: str | None = None) -> str:
    """Modelo em uso do fornecedor: o escolhido na tela, se válido; senão o padrão do `.env`."""
    if session is not None:
        refresh_db_key(session)
    provider = provider or active_provider()
    escolhido = _db_models.get(provider, "")
    if escolhido and model_allowed(provider, escolhido):
        return escolhido.strip()
    if provider == "muapi":
        opcoes = available_models(provider)
        return settings.muapi_model if settings.muapi_model in opcoes else opcoes[0]
    if provider == "deepseek":
        return settings.llm_model
    return PROVIDERS[provider].default_model


def switch_on(session: Session | None = None) -> bool:
    """Interruptor "Usar a IA" da tela (sem a linha no banco: ligado)."""
    if session is not None:
        refresh_db_key(session)
    return _db_enabled


def has_credentials(provider: str | None = None) -> bool:
    """O fornecedor tem o que precisa para ser chamado: chave (se usa) e endereço."""
    provider = provider or active_provider()
    if needs_key(provider) and not resolved_key(provider=provider):
        return False
    return bool(base_url_for(provider))


def is_enabled(session: Session | None = None, provider: str | None = None) -> bool:
    if session is not None:
        refresh_db_key(session)
    return _db_enabled and has_credentials(provider)


def routing() -> dict[str, str]:
    """Fornecedor escolhido para cada tarefa (`padrao` = o ativo)."""
    return {t: _db_routing.get(t, ROUTE_DEFAULT) for t in TASKS}


def route_for(task: str | None = None) -> str:
    """Fornecedor que atende a tarefa: o do roteamento, se válido; senão o ativo."""
    if task:
        escolhido = _db_routing.get(task, ROUTE_DEFAULT)
        if escolhido in PROVIDERS:
            return escolhido
    return active_provider()


def monthly_cap_usd(session: Session) -> float:
    value = get_setting(session, CAP_SETTING, DEFAULT_MONTHLY_CAP_USD)
    try:
        return float(value)
    except (TypeError, ValueError):
        return DEFAULT_MONTHLY_CAP_USD


def month_start(now: datetime | None = None) -> datetime:
    now = now or datetime.now(UTC)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def monthly_spent_usd(session: Session, now: datetime | None = None) -> float:
    start = month_start(now)
    analyses = session.scalar(
        select(func.coalesce(func.sum(CreativeAnalysis.cost_usd), 0)).where(
            CreativeAnalysis.analyzed_at >= start
        )
    )
    briefs = session.scalar(
        select(func.coalesce(func.sum(ModelingBrief.cost_usd), 0)).where(
            ModelingBrief.created_at >= start
        )
    )
    results = session.scalar(
        select(func.coalesce(func.sum(AiResult.cost_usd), 0)).where(AiResult.created_at >= start)
    )
    return float(Decimal(analyses or 0) + Decimal(briefs or 0) + Decimal(results or 0))


def lock_budget(session: Session) -> None:
    """Trava de transação do teto: conferência e registro do custo nunca rodam ao mesmo tempo.

    Liberada sozinha no `commit`/`rollback` da sessão.
    """
    session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": BUDGET_LOCK_KEY})


def status(session: Session, now: datetime | None = None) -> dict[str, Any]:
    """Resumo para `/api/health` e para a tela de Configurações."""
    cap = monthly_cap_usd(session)
    spent = monthly_spent_usd(session, now)
    return {
        "enabled": is_enabled(session),
        "provider": active_provider(),
        "key_source": key_source(),
        "model": model_name(),
        "spent_month_usd": round(spent, 4),
        "cap_usd": cap,
        "cap_reached": spent >= cap,
    }


def disabled_message(provider: str, task: str | None = None) -> str | None:
    """Por que o fornecedor não pode ser usado agora (None = pode). Usa o que está em memória."""
    if not _db_enabled:
        return SWITCH_OFF_MESSAGE
    if has_credentials(provider):
        return None
    spec = PROVIDERS[provider]
    if task and provider != active_provider():
        return (
            f"A tarefa “{TASKS.get(task, task)}” está configurada para usar {spec.label}, que "
            "ainda não tem chave ou endereço. Complete em Configurações → Inteligência "
            "artificial ou volte a tarefa para o fornecedor padrão."
        )
    if spec.needs_key:
        return DISABLED_MESSAGE
    return f"Informe o endereço de {spec.label} em Configurações → Inteligência artificial."


def check_available(
    session: Session, now: datetime | None = None, *, task: str | None = None
) -> None:
    """Levanta `LLMDisabledError` ou `LLMBudgetError` quando a IA não pode ser usada agora.

    O teto é conferido sob a mesma trava do registro de custo, mas só pelo tempo da conferência
    (trava de sessão solta logo em seguida): segurar a trava durante a chamada à IA, que leva
    minutos, travaria as rotas. Quem grava o custo chama `lock_budget` antes de gravar.
    """
    refresh_db_key(session)
    provider = route_for(task)
    motivo = disabled_message(provider, task)
    if motivo:
        raise LLMDisabledError(motivo)
    if task == "vision" and "vision" not in PROVIDERS[provider].capabilities:
        raise LLMDisabledError(
            f"{PROVIDERS[provider].label} não lê imagem. Em Configurações → Inteligência "
            "artificial, escolha para “O que aparece no vídeo” um fornecedor que leia."
        )
    if PROVIDERS[provider].local:
        return  # IA local não custa nada
    session.execute(text("SELECT pg_advisory_lock(:k)"), {"k": BUDGET_LOCK_KEY})
    try:
        cap = monthly_cap_usd(session)
        spent = monthly_spent_usd(session, now)
    finally:
        session.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": BUDGET_LOCK_KEY})
    if spent >= cap:
        raise LLMBudgetError(cap, spent)


# ------------------------------------------------------------------ cliente


def make_client(provider: str, api_key: str, base_url: str | None = None) -> Any:
    """Cliente do fornecedor com chave e endereço explícitos (o teste de conexão da tela)."""
    spec = PROVIDERS[provider]
    return spec.build(api_key, base_url if base_url is not None else base_url_for(provider))


def build_client(api_key: str, provider: str | None = None) -> Any:
    """Cliente do fornecedor para uma chave específica (testes trocam esta função)."""
    provider = provider or active_provider()
    return make_client(provider, api_key)


def _default_client_factory() -> Any:
    return build_client(resolved_key(), active_provider())


_client_factory: Callable[[], Any] = _default_client_factory


def _client_for(provider: str) -> Any:
    """Cliente do fornecedor da tarefa: o ativo vem da fábrica (trocável nos testes)."""
    if provider == active_provider():
        return _client_factory()
    return build_client(resolved_key(provider=provider), provider)


def check_key(
    api_key: str, provider: str | None = None, *, base_url: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Confere a chave no fornecedor listando os modelos (sem custo). Erros sobem ao chamador."""
    provider = provider or active_provider()
    if base_url is not None:
        client = make_client(provider, api_key, base_url)
    else:
        client = build_client(api_key, provider)
    modelos = client.models.list()
    nomes = [getattr(m, "id", "") for m in getattr(modelos, "data", []) or []]
    modelo = (model or "").strip() or model_name(provider=provider)
    # a conferência do muapi só devolve os modelos fixos: vale também a lista carregada pela tela
    carregados = _db_catalog_ids.get(provider, ())
    disponivel = (modelo in nomes or modelo in carregados) if nomes else True
    return {
        "ok": True,
        "models": nomes,
        "model": modelo,
        "model_available": disponivel,
        "provider": provider,
        "balance_usd": getattr(client, "balance_usd", None),
    }


def set_client_factory(factory: Callable[[], Any] | None) -> None:
    """Troca a fábrica do cliente (testes). `None` volta ao padrão."""
    global _client_factory
    _client_factory = factory or _default_client_factory


def provider_for(task: str | None = None, client: Any = None) -> ChatProvider:
    """`LLMProvider` pronto da tarefa (fornecedor do roteamento ou o ativo)."""
    provider = route_for(task)
    if client is None:
        if not is_enabled(provider=provider):
            raise LLMDisabledError(disabled_message(provider, task))
        client = _client_for(provider)
    return ChatProvider(
        PROVIDERS[provider], client, model_name(provider=provider),
        base_url=base_url_for(provider), secrets=known_secrets(),
    )


def complete(
    messages: Messages, *, json: bool = False, client: Any = None, temperature: float = 0.3,
    task: str | None = None,
) -> tuple[str, Decimal]:
    """Uma chamada ao modelo. Devolve `(texto, custo_usd)`. Não verifica o teto."""
    return provider_for(task, client).complete(messages, json=json, temperature=temperature)


def _parse_json(text_: str) -> dict[str, Any]:
    body = text_.strip()
    if body.startswith("```"):
        body = body.strip("`")
        if body.lower().startswith("json"):
            body = body[4:]
    data = _json.loads(body)
    if not isinstance(data, dict):
        raise ValueError("a resposta não é um objeto JSON")
    return data


def complete_json(
    messages: Messages, *, client: Any = None, task: str | None = None
) -> tuple[dict[str, Any], Decimal]:
    """Pede JSON; se vier quebrado, repete uma vez. Custos somados."""
    total = Decimal("0")
    text_, cost = complete(messages, json=True, client=client, task=task)
    total += cost
    try:
        return _parse_json(text_), total
    except (ValueError, _json.JSONDecodeError):
        pass
    retry = [
        *messages,
        {"role": "assistant", "content": text_},
        {
            "role": "user",
            "content": "A resposta anterior não era JSON válido. Responda de novo, somente com "
            "o objeto JSON pedido, sem texto antes ou depois.",
        },
    ]
    text_, cost = complete(retry, json=True, client=client, task=task)
    total += cost
    try:
        return _parse_json(text_), total
    except (ValueError, _json.JSONDecodeError) as exc:
        raise LLMResponseError(
            "A IA não devolveu um JSON válido nem na segunda tentativa."
        ) from exc
