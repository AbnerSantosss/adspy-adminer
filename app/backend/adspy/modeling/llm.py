"""Camada de IA (plano-backend §11.4): um único cliente, custo por chamada e teto mensal.

Contrato usado por `analyze.py`, `brief.py` e pelas rotas:

- `is_enabled()`: há chave. A chave vem da tela de Configurações (tabela `settings`, chave
  `ai_api_key`) ou, se não houver uma gravada lá, de `DEEPSEEK_API_KEY` no `.env`. Sem chave a IA
  está desligada. `check_available(session)` e `status(session)` leem o banco e guardam a chave em
  memória para as chamadas sem sessão (`complete`, cliente).
- `check_available(session)`: levanta `LLMDisabledError` (sem chave) ou `LLMBudgetError`
  (teto mensal atingido). As rotas convertem ambos em HTTP 409 com a mensagem em português.
- `complete(messages, *, json=False, client=None) -> (texto, custo_usd)`: uma chamada.
- `complete_json(messages, *, client=None) -> (dict, custo_usd)`: pede JSON; se a resposta não
  for JSON válido, repete uma vez; os custos das duas chamadas somam.
- `monthly_spent_usd(session)`: soma de `creative_analyses.cost_usd` (analisadas no mês) e
  `modeling_briefs.cost_usd` (criados no mês), em UTC.

Testes não acessam a internet: passe `client=` (objeto com `.chat.completions.create`) ou use
`set_client_factory(...)` para trocar a fábrica do cliente.
"""

from __future__ import annotations

import json as _json
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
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
API_KEY_SETTING = "ai_api_key"  # chave gravada pela tela de Configurações

# Preço de tabela do DeepSeek (deepseek-chat), US$ por milhão de tokens, sem desconto de cache.
# Serve só para estimar o gasto; ajuste aqui se o fornecedor mudar os valores.
PRICE_INPUT_PER_M = Decimal("0.27")
PRICE_OUTPUT_PER_M = Decimal("1.10")

Messages = list[dict[str, str]]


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


def looks_like_api_key(value: str) -> bool:
    """Separa uma chave de verdade de um valor de exemplo (`chave_nao_configurada`, `xxx`...).

    Chaves de fornecedores compatíveis com a API da OpenAI começam com `sk-`; para outros
    fornecedores aceita-se um valor longo (32+ caracteres) com dígitos. Espaços ou caracteres
    fora do ASCII nunca fazem parte de uma chave.
    """
    key = value.strip()
    if not key or any(ch.isspace() for ch in key) or not key.isascii():
        return False
    if key.startswith("sk-") and len(key) >= 20:
        return True
    return len(key) >= 32 and any(ch.isdigit() for ch in key)


_db_key: str = ""  # última chave lida do banco neste processo ("" = nenhuma)


def refresh_db_key(session: Session) -> str:
    """Lê a chave gravada em Configurações e guarda em memória. Devolve "" se não houver."""
    global _db_key
    valor = get_setting(session, API_KEY_SETTING, "")
    _db_key = valor.strip() if isinstance(valor, str) and looks_like_api_key(valor) else ""
    return _db_key


def forget_db_key() -> None:
    """Esquece a chave em memória (testes e remoção pela tela)."""
    global _db_key
    _db_key = ""


def resolved_key(session: Session | None = None) -> str:
    """Chave em uso: a gravada em Configurações tem prioridade; senão, a do `.env`."""
    if session is not None:
        refresh_db_key(session)
    if _db_key:
        return _db_key
    env = settings.deepseek_api_key
    return env.strip() if looks_like_api_key(env) else ""


def key_source(session: Session | None = None) -> str | None:
    """De onde vem a chave em uso: "app" (Configurações), "env" (`.env`) ou None (nenhuma)."""
    if session is not None:
        refresh_db_key(session)
    if _db_key:
        return "app"
    return "env" if looks_like_api_key(settings.deepseek_api_key) else None


def mask_key(key: str) -> str | None:
    """`sk-1…cd45`: o começo e os 4 últimos caracteres, para a tela. None sem chave."""
    key = key.strip()
    if not key:
        return None
    inicio = key[:4] if key.startswith("sk-") else key[:2]
    return f"{inicio}…{key[-4:]}"


def is_enabled(session: Session | None = None) -> bool:
    return bool(resolved_key(session))


def model_name() -> str:
    return settings.llm_model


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


# ------------------------------------------------------------------ cliente


def build_client(api_key: str) -> Any:
    """Cliente do fornecedor para uma chave específica (testes trocam esta função)."""
    from openai import OpenAI  # import tardio: só quando a IA é usada de verdade

    return OpenAI(api_key=api_key, base_url=settings.llm_base_url)


def _default_client_factory() -> Any:
    return build_client(resolved_key())


_client_factory: Callable[[], Any] = _default_client_factory


def check_key(api_key: str) -> dict[str, Any]:
    """Confere a chave no fornecedor listando os modelos (sem custo). Erros sobem ao chamador."""
    client = build_client(api_key)
    modelos = client.models.list()
    nomes = [getattr(m, "id", "") for m in getattr(modelos, "data", []) or []]
    disponivel = model_name() in nomes if nomes else True
    return {"ok": True, "models": nomes, "model": model_name(), "model_available": disponivel}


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


def complete(
    messages: Messages, *, json: bool = False, client: Any = None, temperature: float = 0.3
) -> tuple[str, Decimal]:
    """Uma chamada ao modelo. Devolve `(texto, custo_usd)`. Não verifica chave nem teto."""
    if not is_enabled() and client is None:
        raise LLMDisabledError()
    client = client or _client_factory()
    kwargs: dict[str, Any] = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": temperature,
    }
    if json:
        kwargs["response_format"] = {"type": "json_object"}
    response = client.chat.completions.create(**kwargs)
    text = (response.choices[0].message.content or "").strip()
    return text, estimate_cost(getattr(response, "usage", None))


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
