"""Qualquer serviço compatível com a API da OpenAI (OpenAI, OpenRouter, Groq, Together...).

O usuário informa endereço (`base_url`), chave e modelo. Custo: o informado pelo serviço ou a
estimativa por tokens (tabela da DeepSeek em `base.py`, só uma referência).
"""

from __future__ import annotations

from typing import Any

from adspy.modeling.providers.base import (
    CAP_JSON,
    CAP_TEXT,
    CAP_VISION,
    ProviderSpec,
    response_cost,
)

COMPAT_KEY_SETTING = "ai_api_key_openai_compat"
COMPAT_MODELS = ("gpt-4o-mini", "gpt-4.1-mini", "openai/gpt-4o-mini")
REQUEST_TIMEOUT_S = 180.0


def build(api_key: str, base_url: str) -> Any:
    from openai import OpenAI  # import tardio: só quando a IA é usada de verdade

    return OpenAI(
        api_key=api_key, base_url=base_url or None, timeout=REQUEST_TIMEOUT_S, max_retries=1
    )


SPEC = ProviderSpec(
    id="openai_compat",
    label="Compatível com OpenAI",
    site="o painel do serviço (OpenAI, OpenRouter, Groq...) → API keys",
    key_setting=COMPAT_KEY_SETTING,
    key_hint="a chave inteira, como o serviço mostra",
    description="Para usar a OpenAI ou outro serviço que fala a mesma língua (OpenRouter, Groq, "
    "Together). Informe o endereço da API, a chave e o nome do modelo.",
    capabilities=(CAP_TEXT, CAP_JSON, CAP_VISION),
    suggested_models=COMPAT_MODELS,
    default_model=COMPAT_MODELS[0],
    free_model=True,
    default_base_url="https://api.openai.com/v1",
    base_url_editable=True,
    build=build,
    cost=response_cost,
)
