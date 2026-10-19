"""Fornecedores de IA plugáveis (plano v4, T2): DeepSeek, muapi.ai, compatível com OpenAI e
Ollama local. `SPECS` na ordem em que a tela mostra. Ver `base.py` para o contrato."""

from __future__ import annotations

from adspy.modeling.providers import deepseek, muapi, ollama, openai_compat
from adspy.modeling.providers.base import (
    CAP_JSON,
    CAP_TEXT,
    CAP_VISION,
    ChatProvider,
    LLMProvider,
    ProviderSpec,
)

SPECS: dict[str, ProviderSpec] = {
    s.id: s for s in (deepseek.SPEC, muapi.SPEC, openai_compat.SPEC, ollama.SPEC)
}

__all__ = [
    "CAP_JSON",
    "CAP_TEXT",
    "CAP_VISION",
    "SPECS",
    "ChatProvider",
    "LLMProvider",
    "ProviderSpec",
]
