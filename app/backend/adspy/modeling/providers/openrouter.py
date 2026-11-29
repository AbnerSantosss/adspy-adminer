"""OpenRouter (openrouter.ai): uma chave só para centenas de modelos, no formato da OpenAI.

- A chave é conferida em `GET /key` (`Authorization: Bearer`), que não gasta nada e devolve
  `data.limit_remaining` (o que ainda pode ser gasto com a chave; `null` = chave sem limite).
  A rota `/models` é pública e não serve para conferir a chave.
- O custo de cada chamada vem em `usage.cost`, em créditos (1 crédito = US$ 1). Sem esse campo,
  vale a estimativa por tokens de `base.py`.
- A lista de modelos com preço fica em `catalog.py` (rota pública).
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace
from typing import Any

from adspy.modeling.providers.base import (
    CAP_JSON,
    CAP_TEXT,
    CAP_VISION,
    ProviderSpec,
    estimate_cost,
)

OPENROUTER_KEY_SETTING = "ai_api_key_openrouter"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
# ids conferidos na lista pública em 23/11/2026; a tela carrega a lista completa pelo botão
OPENROUTER_MODELS = (
    "google/gemini-2.5-flash",
    "openai/gpt-4o-mini",
    "deepseek/deepseek-v4-flash",
)
REQUEST_TIMEOUT_S = 180.0
_CENT = Decimal("0.00001")


class OpenRouterClient:
    """Cliente da OpenRouter com o mesmo jeito do `openai.OpenAI`.

    `.chat.completions.create(...)` repassa para o cliente da OpenAI apontado para a OpenRouter;
    `.models.list()` confere a chave em `/key` e guarda o saldo em `balance_usd`.
    """

    def __init__(self, api_key: str, base_url: str | None = None, *, transport: Any = None) -> None:
        self._api_key = api_key
        self._base_url = (base_url or OPENROUTER_BASE_URL).rstrip("/")
        self._transport = transport
        self._openai: Any = None
        self.balance_usd: float | None = None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.models = SimpleNamespace(list=self.check_key)

    def __repr__(self) -> str:  # nunca mostra a chave
        return "OpenRouterClient(Authorization=***)"

    def check_key(self) -> Any:
        """Confere a chave sem gastar. Devolve lista vazia: os modelos vêm do catálogo público."""
        import httpx  # import tardio: só quando a IA é usada de verdade

        with httpx.Client(timeout=30.0, transport=self._transport) as http:
            resposta = http.get(
                f"{self._base_url}/key", headers={"Authorization": f"Bearer {self._api_key}"}
            )
        resposta.raise_for_status()  # 401 vira HTTPStatusError com "401" na mensagem
        corpo = resposta.json() if resposta.content else {}
        dados = corpo.get("data") if isinstance(corpo, dict) else None
        restante = dados.get("limit_remaining") if isinstance(dados, dict) else None
        try:
            self.balance_usd = None if restante is None else float(restante)
        except (TypeError, ValueError):
            self.balance_usd = None
        return SimpleNamespace(data=[])

    def create(self, **kwargs: Any) -> Any:
        if self._openai is None:
            from openai import OpenAI  # import tardio

            self._openai = OpenAI(
                api_key=self._api_key, base_url=self._base_url, timeout=REQUEST_TIMEOUT_S,
                max_retries=1,
            )
        return self._openai.chat.completions.create(**kwargs)


def response_cost(response: Any) -> Decimal:
    """Custo da chamada: `usage.cost` da OpenRouter; sem ele, a estimativa por tokens."""
    usage = getattr(response, "usage", None)
    informado = getattr(usage, "cost", None)
    if informado is None and isinstance(getattr(usage, "model_extra", None), dict):
        informado = usage.model_extra.get("cost")
    if informado is not None:
        try:
            return Decimal(str(informado)).quantize(_CENT)
        except (ArithmeticError, ValueError):
            pass
    return estimate_cost(usage)


def build(api_key: str, base_url: str) -> OpenRouterClient:
    return OpenRouterClient(api_key, base_url or None)


SPEC = ProviderSpec(
    id="openrouter",
    label="OpenRouter",
    site="openrouter.ai → Keys",
    key_setting=OPENROUTER_KEY_SETTING,
    key_hint="começam com sk-or-",
    description="Uma chave só para centenas de modelos (GPT, Claude, Gemini, DeepSeek e outros), "
    "com cobrança por uso. O botão de carregar modelos traz a lista com o preço de cada um.",
    capabilities=(CAP_TEXT, CAP_JSON, CAP_VISION),
    suggested_models=OPENROUTER_MODELS,
    default_model=OPENROUTER_MODELS[0],
    free_model=True,
    default_base_url=OPENROUTER_BASE_URL,
    build=build,
    cost=response_cost,
)
