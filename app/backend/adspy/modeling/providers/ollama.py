"""Ollama local: IA rodando no próprio computador, sem chave e sem custo.

O app roda no Docker, então o padrão é `http://host.docker.internal:11434/v1` (o Ollama do
Windows visto de dentro do contêiner). Serve também para outro servidor local sem chave que fale
a API da OpenAI (LM Studio, llama.cpp): basta trocar o endereço.
"""

from __future__ import annotations

from typing import Any

from adspy.modeling.providers.base import (
    CAP_JSON,
    CAP_TEXT,
    CAP_VISION,
    ProviderSpec,
    zero_cost,
)

OLLAMA_BASE_URL = "http://host.docker.internal:11434/v1"
OLLAMA_MODELS = ("qwen2.5:7b", "llama3.1:8b", "gemma2:9b", "llava:7b")
REQUEST_TIMEOUT_S = 600.0  # modelo local em CPU/GPU doméstica pode demorar


def build(_api_key: str, base_url: str) -> Any:
    from openai import OpenAI  # import tardio: só quando a IA é usada de verdade

    # o cliente exige uma chave; o Ollama ignora o valor
    return OpenAI(
        api_key="ollama", base_url=base_url or OLLAMA_BASE_URL, timeout=REQUEST_TIMEOUT_S,
        max_retries=0,
    )


SPEC = ProviderSpec(
    id="ollama",
    label="Ollama local",
    site="ollama.com (instale e baixe um modelo, ex.: ollama pull qwen2.5:7b)",
    key_setting=None,
    key_hint="não precisa de chave",
    description="IA rodando no seu computador: grátis e sem chave, mas mais lenta e menos "
    "caprichada. O Ollama precisa estar aberto quando a análise rodar.",
    capabilities=(CAP_TEXT, CAP_JSON, CAP_VISION),
    suggested_models=OLLAMA_MODELS,
    default_model=OLLAMA_MODELS[0],
    free_model=True,
    default_base_url=OLLAMA_BASE_URL,
    base_url_editable=True,
    local=True,
    build=build,
    cost=zero_cost,
)
