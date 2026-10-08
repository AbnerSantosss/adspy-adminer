"""Camada de IA (plano-backend §11.4): um único cliente, custo por chamada e teto mensal.

Contrato usado por `analyze.py`, `brief.py` e pelas rotas:

- `is_enabled()`: há chave (`DEEPSEEK_API_KEY` no `.env`). Sem chave a IA está desligada.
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
    "Chave de IA recusada pelo fornecedor. Confira DEEPSEEK_API_KEY no arquivo .env e reinicie."
)
DEFAULT_MONTHLY_CAP_USD = 5.0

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


def is_enabled() -> bool:
    return looks_like_api_key(settings.deepseek_api_key)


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
        "enabled": is_enabled(),
        "model": model_name(),
        "spent_month_usd": round(spent, 4),
        "cap_usd": cap,
        "cap_reached": spent >= cap,
    }


def check_available(session: Session, now: datetime | None = None) -> None:
    """Levanta `LLMDisabledError` ou `LLMBudgetError` quando a IA não pode ser usada agora."""
    if not is_enabled():
        raise LLMDisabledError()
    cap = monthly_cap_usd(session)
    spent = monthly_spent_usd(session, now)
    if spent >= cap:
        raise LLMBudgetError(cap, spent)


# ------------------------------------------------------------------ cliente


def _default_client_factory() -> Any:
    from openai import OpenAI  # import tardio: só quando a IA é usada de verdade

    return OpenAI(api_key=settings.deepseek_api_key, base_url=settings.llm_base_url)


_client_factory: Callable[[], Any] = _default_client_factory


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
