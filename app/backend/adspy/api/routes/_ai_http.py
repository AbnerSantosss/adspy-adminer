"""Erros de IA como resposta HTTP: `{"detail": "...", "ai_error": "chave|saldo|teto|..."}`.

O tratador de `HTTPException` em `api/main.py` mescla `extra` no corpo da resposta, então a tela
lê `ai_error` para explicar o que fazer (trocar a chave, pôr saldo, subir o teto, abrir o Ollama).
"""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from adspy.modeling import llm


class AiHTTPException(HTTPException):
    """`HTTPException` com campos extras no corpo (ex.: `ai_error`)."""

    def __init__(self, status_code: int, detail: str, extra: dict[str, Any] | None = None) -> None:
        super().__init__(status_code=status_code, detail=detail)
        self.extra = extra or {}


def ai_error_of(exc: BaseException) -> str:
    motivo = getattr(exc, "ai_error", "outro")
    return motivo if motivo in llm.AI_ERRORS else "outro"


def ai_http_error(exc: BaseException, status_code: int = 409) -> AiHTTPException:
    """409 (padrão) com a mensagem em pt-BR, sem chave, e o motivo para a tela."""
    return AiHTTPException(status_code, llm.redact(str(exc)), {"ai_error": ai_error_of(exc)})


# erros que impedem a IA de rodar agora (a rota devolve 409 antes de enfileirar)
BLOCKING_ERRORS = (llm.LLMDisabledError, llm.LLMBudgetError)
