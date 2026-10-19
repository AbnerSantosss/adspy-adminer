"""DeepSeek direto (API compatível com a da OpenAI). Custo estimado pelos tokens."""

from __future__ import annotations

from typing import Any

from adspy.config import settings
from adspy.modeling.providers.base import CAP_JSON, CAP_TEXT, ProviderSpec, response_cost

DEEPSEEK_KEY_SETTING = "ai_api_key"  # nome mantido de antes dos fornecedores plugáveis
DEEPSEEK_MODELS = ("deepseek-chat", "deepseek-reasoner")
REQUEST_TIMEOUT_S = 180.0


def build(api_key: str, base_url: str) -> Any:
    from openai import OpenAI  # import tardio: só quando a IA é usada de verdade

    return OpenAI(
        api_key=api_key, base_url=base_url or settings.llm_base_url,
        timeout=REQUEST_TIMEOUT_S, max_retries=1,
    )


SPEC = ProviderSpec(
    id="deepseek",
    label="DeepSeek (direto)",
    site="platform.deepseek.com → API keys",
    key_setting=DEEPSEEK_KEY_SETTING,
    key_hint="começa com sk-",
    description="A IA da DeepSeek, direto na fonte. Barata e boa em português; você paga por uso "
    "com crédito colocado no site dela.",
    capabilities=(CAP_TEXT, CAP_JSON),
    suggested_models=DEEPSEEK_MODELS,
    default_model=DEEPSEEK_MODELS[0],
    free_model=True,
    build=build,
    cost=response_cost,
)
