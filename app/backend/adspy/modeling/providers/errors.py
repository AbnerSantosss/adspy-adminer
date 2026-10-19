"""Erros da camada de IA, com o motivo (`ai_error`) que a tela usa para explicar o que houve.

`ai_error`: `chave` (chave recusada), `saldo` (sem crédito no fornecedor), `teto` (teto mensal
do app), `desligada` (IA desligada ou sem chave), `rede` (sem resposta do fornecedor ou do
Ollama) ou `outro`. `adspy.modeling.llm` reexporta tudo daqui (os nomes antigos continuam lá).

`classify_error(exc)` converte o erro cru do cliente (openai, httpx, muapi) no erro certo, sem
deixar a chave escapar na mensagem.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

DISABLED_MESSAGE = "IA desligada. Configure a chave em Configurações."
SWITCH_OFF_MESSAGE = (
    "IA desligada em Configurações. Ligue a IA em Configurações → Inteligência artificial."
)
BUDGET_MESSAGE = (
    "Teto mensal de gasto com IA atingido (US$ {cap:.2f}). Ajuste o limite em Configurações."
)
AUTH_MESSAGE = (
    "Chave de IA inválida ou sem permissão. Confira a chave em Configurações → Inteligência "
    "artificial."
)
CREDIT_MESSAGE = (
    "O fornecedor de IA recusou o pedido por falta de saldo. Coloque crédito na conta dele ou "
    "troque de fornecedor em Configurações."
)
NETWORK_MESSAGE = (
    "Não consegui falar com o fornecedor de IA (sem internet ou ele demorou demais). Tente de "
    "novo em alguns minutos."
)
LOCAL_DOWN_MESSAGE = (
    "A IA local não respondeu em {base_url}. Abra o Ollama no computador (ou confira o endereço "
    "em Configurações → Inteligência artificial) e tente de novo."
)

AI_ERRORS = ("chave", "saldo", "teto", "desligada", "rede", "outro")


class LLMError(RuntimeError):
    """Erro base da camada de IA."""

    ai_error = "outro"


class LLMDisabledError(LLMError):
    """IA desligada: interruptor desligado, sem chave ou fornecedor sem endereço."""

    ai_error = "desligada"

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or DISABLED_MESSAGE)


class LLMBudgetError(LLMError):
    ai_error = "teto"

    def __init__(self, cap: float, spent: float) -> None:
        self.cap = cap
        self.spent = spent
        super().__init__(BUDGET_MESSAGE.format(cap=cap))


class LLMResponseError(LLMError):
    """A resposta não veio no formato pedido (JSON quebrado mesmo após repetir)."""


class MuapiError(LLMError):
    """O muapi devolveu a tarefa como falha, cancelada ou sem resposta no tempo."""


class LLMAuthError(LLMError):
    """O fornecedor recusou a chave (HTTP 401/403)."""

    ai_error = "chave"

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or AUTH_MESSAGE)


class LLMCreditError(LLMError):
    """Sem saldo no fornecedor (HTTP 402 ou "insufficient balance")."""

    ai_error = "saldo"

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or CREDIT_MESSAGE)


class LLMNetworkError(LLMError):
    """Sem resposta: sem internet, tempo esgotado ou servidor fora do ar."""

    ai_error = "rede"

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or NETWORK_MESSAGE)


class LLMLocalDownError(LLMNetworkError):
    """O servidor local (Ollama) não respondeu no endereço configurado."""

    def __init__(self, base_url: str = "") -> None:
        self.base_url = base_url
        super().__init__(LOCAL_DOWN_MESSAGE.format(base_url=base_url or "o endereço configurado"))


# Palavras que os fornecedores usam para "sem saldo" (DeepSeek: 402 "Insufficient Balance";
# OpenAI: 429 "insufficient_quota"; muapi: "insufficient balance"/"credits").
_CREDIT_RE = re.compile(
    r"insufficient[ _-]?(balance|quota|credit|funds)|out of credits|no credits|"
    r"payment required|saldo insuficiente|sem saldo|billing",
    re.IGNORECASE,
)
_KEY_LIKE_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{6,}|[A-Za-z0-9_\-]{32,})")


def status_code_of(exc: BaseException) -> int | None:
    """Código HTTP do erro do cliente: `openai.APIStatusError.status_code` ou o do `httpx`."""
    codigo = getattr(exc, "status_code", None)
    if isinstance(codigo, int):
        return codigo
    resposta = getattr(exc, "response", None)
    codigo = getattr(resposta, "status_code", None)
    return codigo if isinstance(codigo, int) else None


def redact(text: str, secrets: Iterable[str] = ()) -> str:
    """Tira chaves da mensagem: as conhecidas e tudo o que tem cara de chave viram `***`."""
    saida = text
    for s in secrets:
        if s and len(s) >= 8:
            saida = saida.replace(s, "***")
    return _KEY_LIKE_RE.sub("***", saida)


def _is_network(exc: BaseException) -> bool:
    if isinstance(exc, (ConnectionError, TimeoutError)):
        return True
    nome = type(exc).__name__
    # openai.APIConnectionError / APITimeoutError; httpx.ConnectError, ReadTimeout, ...
    if any(p in nome for p in ("Connection", "Timeout", "ConnectError", "NetworkError")):
        return True
    try:
        import httpx
    except ImportError:  # pragma: no cover
        return False
    return isinstance(exc, httpx.TransportError)


def classify_error(
    exc: BaseException, *, local: bool = False, base_url: str = "", secrets: Iterable[str] = ()
) -> LLMError:
    """Converte o erro cru do cliente no erro da camada de IA (com `ai_error`).

    Erros que já são `LLMError` passam como estão, exceto a falha do muapi por falta de saldo,
    que vira `LLMCreditError`. `local=True` (Ollama): falha de conexão manda abrir o Ollama.
    """
    texto = str(exc)
    if isinstance(exc, LLMError):
        if isinstance(exc, MuapiError) and _CREDIT_RE.search(texto):
            return LLMCreditError()
        return exc
    codigo = status_code_of(exc)
    nome = type(exc).__name__
    if codigo in (401, 403) or "Authentication" in nome or "PermissionDenied" in nome:
        return LLMAuthError()
    if codigo == 402 or _CREDIT_RE.search(texto):
        return LLMCreditError()
    if codigo is None and _is_network(exc):
        return LLMLocalDownError(base_url) if local else LLMNetworkError()
    if codigo is not None and local and codigo == 404:
        return LLMError(
            "A IA local respondeu, mas não achou o modelo. Baixe o modelo no Ollama "
            "(ollama pull <modelo>) ou escolha outro em Configurações."
        )
    resumo = redact(texto, secrets)[:200]
    if codigo is not None:
        return LLMError(f"O fornecedor de IA devolveu um erro (HTTP {codigo}): {resumo}")
    return LLMError(f"Erro na chamada da IA: {resumo}")
