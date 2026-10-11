"""Camada de IA (plano-backend §11.4): um único cliente, custo por chamada e teto mensal.

Contrato usado por `analyze.py`, `brief.py` e pelas rotas:

- **Fornecedor**: `deepseek` (API da DeepSeek, compatível com a da OpenAI) ou `muapi` (muapi.ai,
  que revende os modelos DeepSeek V4 no formato próprio "envia e consulta o resultado"). O
  fornecedor e o modelo escolhidos na tela de Configurações ficam na tabela `settings`
  (`ai_provider`, `ai_model`); sem escolha, valem `LLM_PROVIDER`, `LLM_MODEL` e `MUAPI_MODEL`
  do `.env`.
- **Chave**: uma por fornecedor. A gravada pela tela (`ai_api_key` para a DeepSeek,
  `ai_api_key_muapi` para o muapi) tem prioridade sobre a do `.env`
  (`DEEPSEEK_API_KEY`, `MUAPI_API_KEY`). Sem chave do fornecedor ativo a IA está desligada.
- `is_enabled()`: há chave para o fornecedor ativo. `check_available(session)` e
  `status(session)` leem o banco e guardam fornecedor, modelo e chaves em memória para as
  chamadas sem sessão (`complete`, cliente).
- `check_available(session)`: levanta `LLMDisabledError` (sem chave) ou `LLMBudgetError`
  (teto mensal atingido). As rotas convertem ambos em HTTP 409 com a mensagem em português.
- `complete(messages, *, json=False, client=None) -> (texto, custo_usd)`: uma chamada.
- `complete_json(messages, *, client=None) -> (dict, custo_usd)`: pede JSON; se a resposta não
  for JSON válido, repete uma vez; os custos das duas chamadas somam.
- `monthly_spent_usd(session)`: soma de `creative_analyses.cost_usd` (analisadas no mês) e
  `modeling_briefs.cost_usd` (criados no mês), em UTC.

Os dois fornecedores são usados pelo mesmo contrato de cliente (`.chat.completions.create(...)`
devolvendo `.choices[0].message.content`): o da DeepSeek é o `openai.OpenAI`; o do muapi é o
`MuapiClient` deste módulo, que devolve também `.cost_usd` (custo real cobrado, lido da resposta).

Testes não acessam a internet: passe `client=` (objeto com `.chat.completions.create`) ou use
`set_client_factory(...)` para trocar a fábrica do cliente.
"""

from __future__ import annotations

import json as _json
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.jobs.scheduler import get_setting
from adspy.models import CreativeAnalysis, ModelingBrief

DISABLED_MESSAGE = "IA desligada. Configure a chave em Configurações."
BUDGET_MESSAGE = (
    "Teto mensal de gasto com IA atingido (US$ {cap:.2f}). Ajuste o limite em Configurações."
)
INVALID_KEY_MESSAGE = (
    "Chave de IA recusada pelo fornecedor. Confira a chave em Configurações → Inteligência "
    "artificial."
)
DEFAULT_MONTHLY_CAP_USD = 5.0

PROVIDER_SETTING = "ai_provider"  # fornecedor escolhido na tela: "deepseek" | "muapi"
MODEL_SETTING = "ai_model"  # modelo escolhido na tela, por fornecedor: {"muapi": "deepseek-v4-pro"}
API_KEY_SETTING = "ai_api_key"  # chave da DeepSeek gravada pela tela (nome mantido)
MUAPI_API_KEY_SETTING = "ai_api_key_muapi"

MUAPI_MODELS = ("deepseek-v4-flash", "deepseek-v4-pro")
MUAPI_DEFAULT_MAX_TOKENS = 6000
MUAPI_POLL_INTERVAL_S = 1.5
MUAPI_TIMEOUT_S = 240.0
MUAPI_JSON_HINT = (
    "Responda somente com um objeto JSON válido, sem texto antes ou depois e sem cerca de código."
)

# Preço de tabela do DeepSeek (deepseek-chat), US$ por milhão de tokens, sem desconto de cache.
# Serve só para estimar o gasto quando o fornecedor não informa o custo (a DeepSeek direta);
# ajuste aqui se o fornecedor mudar os valores. O muapi informa o custo real em cada resposta.
PRICE_INPUT_PER_M = Decimal("0.27")
PRICE_OUTPUT_PER_M = Decimal("1.10")

Messages = list[dict[str, str]]


@dataclass(frozen=True)
class Provider:
    id: str
    label: str
    site: str  # onde pegar a chave (texto para a tela)
    key_setting: str  # chave na tabela `settings`
    key_hint: str  # formato esperado da chave (texto para a tela)


PROVIDERS: dict[str, Provider] = {
    "deepseek": Provider(
        "deepseek", "DeepSeek (direto)", "platform.deepseek.com → API keys", API_KEY_SETTING,
        "começa com sk-",
    ),
    "muapi": Provider(
        "muapi", "muapi.ai", "muapi.ai → Access keys", MUAPI_API_KEY_SETTING,
        "64 letras e números",
    ),
}
DEFAULT_PROVIDER = "deepseek"


class LLMError(RuntimeError):
    """Erro base da camada de IA."""


class LLMDisabledError(LLMError):
    def __init__(self) -> None:
        super().__init__(DISABLED_MESSAGE)


class LLMBudgetError(LLMError):
    def __init__(self, cap: float, spent: float) -> None:
        self.cap = cap
        self.spent = spent
        super().__init__(BUDGET_MESSAGE.format(cap=cap))


class LLMResponseError(LLMError):
    """A resposta não veio no formato pedido (JSON quebrado mesmo após repetir)."""


class MuapiError(LLMError):
    """O muapi devolveu a tarefa como falha, cancelada ou sem resposta no tempo."""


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


# ------------------------------------------------------------------ fornecedor, modelo e chave

# Última leitura do banco neste processo ("" / {} = nada gravado pela tela).
_db_provider: str = ""
_db_models: dict[str, str] = {}
_db_keys: dict[str, str] = {}


def provider_ids() -> list[str]:
    return list(PROVIDERS)


def _valid_provider(value: Any) -> str:
    return value if isinstance(value, str) and value in PROVIDERS else ""


def refresh_db_key(session: Session) -> str:
    """Lê fornecedor, modelo e chaves gravados em Configurações e guarda em memória.

    Devolve a chave do fornecedor ativo gravada pela tela ("" se não houver).
    """
    global _db_provider, _db_models, _db_keys
    _db_provider = _valid_provider(get_setting(session, PROVIDER_SETTING, ""))
    modelos = get_setting(session, MODEL_SETTING, {})
    _db_models = {
        p: m for p, m in (modelos or {}).items() if p in PROVIDERS and isinstance(m, str)
    } if isinstance(modelos, dict) else {}
    chaves: dict[str, str] = {}
    for pid, prov in PROVIDERS.items():
        valor = get_setting(session, prov.key_setting, "")
        if isinstance(valor, str) and looks_like_api_key(valor):
            chaves[pid] = valor.strip()
    _db_keys = chaves
    return _db_keys.get(active_provider(), "")


def forget_db_key() -> None:
    """Esquece o que foi lido do banco (testes e remoção pela tela)."""
    global _db_provider, _db_models, _db_keys
    _db_provider = ""
    _db_models = {}
    _db_keys = {}


def active_provider(session: Session | None = None) -> str:
    """Fornecedor em uso: o escolhido na tela; senão `LLM_PROVIDER` do `.env`; senão DeepSeek."""
    if session is not None:
        refresh_db_key(session)
    return _db_provider or _valid_provider(settings.llm_provider) or DEFAULT_PROVIDER


def _env_key(provider: str) -> str:
    env = settings.muapi_api_key if provider == "muapi" else settings.deepseek_api_key
    return env.strip() if looks_like_api_key(env) else ""


def resolved_key(session: Session | None = None, provider: str | None = None) -> str:
    """Chave em uso do fornecedor: a gravada em Configurações tem prioridade; senão, a do `.env`."""
    if session is not None:
        refresh_db_key(session)
    provider = provider or active_provider()
    return _db_keys.get(provider) or _env_key(provider)


def key_source(session: Session | None = None, provider: str | None = None) -> str | None:
    """De onde vem a chave em uso: "app" (Configurações), "env" (`.env`) ou None (nenhuma)."""
    if session is not None:
        refresh_db_key(session)
    provider = provider or active_provider()
    if _db_keys.get(provider):
        return "app"
    return "env" if _env_key(provider) else None


def mask_key(key: str) -> str | None:
    """`sk-1…cd45`: o começo e os 4 últimos caracteres, para a tela. None sem chave."""
    key = key.strip()
    if not key:
        return None
    inicio = key[:4] if key.startswith("sk-") else key[:2]
    return f"{inicio}…{key[-4:]}"


def available_models(provider: str | None = None) -> list[str]:
    """Modelos que a tela pode oferecer para o fornecedor."""
    provider = provider or active_provider()
    if provider == "muapi":
        return list(MUAPI_MODELS)
    return [settings.llm_model]


def model_name(session: Session | None = None, provider: str | None = None) -> str:
    """Modelo em uso do fornecedor: o escolhido na tela, se válido; senão o padrão do `.env`."""
    if session is not None:
        refresh_db_key(session)
    provider = provider or active_provider()
    opcoes = available_models(provider)
    escolhido = _db_models.get(provider, "")
    if escolhido in opcoes:
        return escolhido
    if provider == "muapi":
        return settings.muapi_model if settings.muapi_model in opcoes else opcoes[0]
    return settings.llm_model


def is_enabled(session: Session | None = None) -> bool:
    return bool(resolved_key(session))


def monthly_cap_usd(session: Session) -> float:
    value = get_setting(session, "ai_monthly_cap_usd", DEFAULT_MONTHLY_CAP_USD)
    try:
        return float(value)
    except (TypeError, ValueError):
        return DEFAULT_MONTHLY_CAP_USD


def monthly_spent_usd(session: Session, now: datetime | None = None) -> float:
    now = now or datetime.now(UTC)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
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
    return float(Decimal(analyses or 0) + Decimal(briefs or 0))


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


def check_available(session: Session, now: datetime | None = None) -> None:
    """Levanta `LLMDisabledError` ou `LLMBudgetError` quando a IA não pode ser usada agora."""
    if not is_enabled(session):
        raise LLMDisabledError()
    cap = monthly_cap_usd(session)
    spent = monthly_spent_usd(session, now)
    if spent >= cap:
        raise LLMBudgetError(cap, spent)


# ------------------------------------------------------------------ cliente do muapi


def messages_to_prompt(messages: Messages, *, json: bool = False) -> tuple[str, str]:
    """Converte a conversa (papéis system/user/assistant) em `(prompt, system_prompt)` do muapi.

    O muapi recebe um texto só: as mensagens `system` viram o `system_prompt`; uma única mensagem
    de usuário vira o `prompt`; uma conversa com mais voltas (a repetição do JSON ou do roteiro)
    vira uma transcrição com "Usuário:"/"Assistente:". Em modo JSON a instrução de responder só
    com JSON entra no `system_prompt`, já que o muapi não tem `response_format`.
    """
    sistema = [m["content"] for m in messages if m.get("role") == "system"]
    resto = [m for m in messages if m.get("role") != "system"]
    if json:
        sistema.append(MUAPI_JSON_HINT)
    if len(resto) == 1:
        prompt = resto[0]["content"]
    else:
        partes = []
        for m in resto:
            quem = "Assistente" if m.get("role") == "assistant" else "Usuário"
            partes.append(f"### {quem}:\n{m['content']}")
        prompt = "\n\n".join(partes)
    return prompt, "\n\n".join(sistema)


class MuapiResponse:
    """Resposta no formato que `complete()` espera (`.choices[0].message.content`) + custo real."""

    def __init__(self, text: str, cost_usd: Decimal, request_id: str = "") -> None:
        self.choices = [SimpleNamespace(message=SimpleNamespace(content=text))]
        self.usage = None  # o muapi não informa tokens; o custo vem pronto
        self.cost_usd = cost_usd
        self.request_id = request_id


class MuapiClient:
    """Cliente do muapi.ai no formato "envia a tarefa e consulta o resultado".

    `POST {base}/{modelo}` com `prompt`/`system_prompt` devolve `request_id`; o resultado sai em
    `GET {base}/predictions/{request_id}/result` com `status` (`queued`, `processing`,
    `completed`, `failed`, `cancelled`), `outputs` (lista de textos) e `cost.amount_usd`.
    A chave vai no cabeçalho `x-api-key`. Expõe `.chat.completions.create(...)` e
    `.models.list()` para ser usado no lugar do `openai.OpenAI`.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str | None = None,
        *,
        timeout_s: float = MUAPI_TIMEOUT_S,
        poll_interval_s: float = MUAPI_POLL_INTERVAL_S,
        transport: Any = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        import httpx  # import tardio: só quando a IA é usada de verdade

        self._http = httpx.Client(
            base_url=(base_url or settings.muapi_base_url).rstrip("/"),
            headers={"x-api-key": api_key, "Content-Type": "application/json"},
            timeout=60.0,
            transport=transport,
        )
        self._timeout_s = timeout_s
        self._poll_interval_s = poll_interval_s
        self._sleep = sleep
        self.balance_usd: float | None = None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.models = SimpleNamespace(list=self.list_models)

    def list_models(self) -> Any:
        """Confere a chave sem gastar (`/account/balance`) e devolve os modelos conhecidos."""
        resposta = self._http.get("/account/balance")
        resposta.raise_for_status()  # 401 vira HTTPStatusError com "401" na mensagem
        dados = resposta.json() if resposta.content else {}
        try:
            self.balance_usd = float(dados.get("balance"))
        except (TypeError, ValueError, AttributeError):
            self.balance_usd = None
        return SimpleNamespace(data=[SimpleNamespace(id=m) for m in MUAPI_MODELS])

    def create(
        self,
        *,
        model: str,
        messages: Messages,
        temperature: float = 0.3,
        response_format: dict[str, Any] | None = None,
        max_tokens: int | None = None,
        **_ignorado: Any,
    ) -> MuapiResponse:
        prompt, sistema = messages_to_prompt(messages, json=bool(response_format))
        corpo: dict[str, Any] = {
            "prompt": prompt,
            "temperature": temperature,
            "max_tokens": max_tokens or MUAPI_DEFAULT_MAX_TOKENS,
        }
        if sistema:
            corpo["system_prompt"] = sistema
        envio = self._http.post(f"/{model}", json=corpo)
        envio.raise_for_status()
        request_id = str(envio.json().get("request_id") or "")
        if not request_id:
            raise MuapiError("O muapi não devolveu o número da tarefa.")

        limite = time.monotonic() + self._timeout_s
        while True:
            self._sleep(self._poll_interval_s)
            consulta = self._http.get(f"/predictions/{request_id}/result")
            consulta.raise_for_status()
            resultado = consulta.json()
            estado = str(resultado.get("status") or "")
            if estado == "completed":
                break
            if estado in ("failed", "cancelled"):
                erro = str(resultado.get("error") or "").strip() or estado
                raise MuapiError(f"O muapi devolveu a tarefa como {estado}: {erro[:300]}")
            if time.monotonic() > limite:
                raise MuapiError(
                    f"O muapi não respondeu em {int(self._timeout_s)} s (tarefa {request_id})."
                )

        saidas = resultado.get("outputs") or []
        texto = "".join(s for s in saidas if isinstance(s, str))
        custo = (resultado.get("cost") or {}).get("amount_usd") or 0
        return MuapiResponse(texto, Decimal(str(custo)), request_id)


# ------------------------------------------------------------------ cliente


def build_client(api_key: str, provider: str | None = None) -> Any:
    """Cliente do fornecedor para uma chave específica (testes trocam esta função)."""
    provider = provider or active_provider()
    if provider == "muapi":
        return MuapiClient(api_key)
    from openai import OpenAI  # import tardio: só quando a IA é usada de verdade

    return OpenAI(api_key=api_key, base_url=settings.llm_base_url)


def _default_client_factory() -> Any:
    return build_client(resolved_key(), active_provider())


_client_factory: Callable[[], Any] = _default_client_factory


def check_key(api_key: str, provider: str | None = None) -> dict[str, Any]:
    """Confere a chave no fornecedor listando os modelos (sem custo). Erros sobem ao chamador."""
    provider = provider or active_provider()
    client = build_client(api_key, provider)
    modelos = client.models.list()
    nomes = [getattr(m, "id", "") for m in getattr(modelos, "data", []) or []]
    modelo = model_name(provider=provider)
    disponivel = modelo in nomes if nomes else True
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


def estimate_cost(usage: Any) -> Decimal:
    """Custo em US$ a partir do `usage` devolvido pela API (tokens de entrada e saída)."""
    if usage is None:
        return Decimal("0")
    prompt = int(getattr(usage, "prompt_tokens", 0) or 0)
    completion = int(getattr(usage, "completion_tokens", 0) or 0)
    cost = (Decimal(prompt) * PRICE_INPUT_PER_M + Decimal(completion) * PRICE_OUTPUT_PER_M) / (
        Decimal(1_000_000)
    )
    return cost.quantize(Decimal("0.00001"))


def response_cost(response: Any) -> Decimal:
    """Custo da chamada: o informado pelo fornecedor (`.cost_usd`) ou a estimativa por tokens."""
    informado = getattr(response, "cost_usd", None)
    if informado is not None:
        return Decimal(str(informado)).quantize(Decimal("0.00001"))
    return estimate_cost(getattr(response, "usage", None))


def complete(
    messages: Messages, *, json: bool = False, client: Any = None, temperature: float = 0.3
) -> tuple[str, Decimal]:
    """Uma chamada ao modelo. Devolve `(texto, custo_usd)`. Não verifica chave nem teto."""
    if not is_enabled() and client is None:
        raise LLMDisabledError()
    client = client or _client_factory()
    kwargs: dict[str, Any] = {
        "model": model_name(),
        "messages": messages,
        "temperature": temperature,
    }
    if json:
        kwargs["response_format"] = {"type": "json_object"}
    response = client.chat.completions.create(**kwargs)
    text = (response.choices[0].message.content or "").strip()
    return text, response_cost(response)


def _parse_json(text: str) -> dict[str, Any]:
    body = text.strip()
    if body.startswith("```"):
        body = body.strip("`")
        if body.lower().startswith("json"):
            body = body[4:]
    data = _json.loads(body)
    if not isinstance(data, dict):
        raise ValueError("a resposta não é um objeto JSON")
    return data


def complete_json(messages: Messages, *, client: Any = None) -> tuple[dict[str, Any], Decimal]:
    """Pede JSON; se vier quebrado, repete uma vez. Custos somados."""
    total = Decimal("0")
    text, cost = complete(messages, json=True, client=client)
    total += cost
    try:
        return _parse_json(text), total
    except (ValueError, _json.JSONDecodeError):
        pass
    retry = [
        *messages,
        {"role": "assistant", "content": text},
        {
            "role": "user",
            "content": "A resposta anterior não era JSON válido. Responda de novo, somente com "
            "o objeto JSON pedido, sem texto antes ou depois.",
        },
    ]
    text, cost = complete(retry, json=True, client=client)
    total += cost
    try:
        return _parse_json(text), total
    except (ValueError, _json.JSONDecodeError) as exc:
        raise LLMResponseError(
            "A IA não devolveu um JSON válido nem na segunda tentativa."
        ) from exc
