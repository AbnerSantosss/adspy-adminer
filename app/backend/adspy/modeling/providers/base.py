"""Contrato dos fornecedores de IA plugáveis.

- `ProviderSpec`: o que a tela e as rotas precisam saber de um fornecedor (nome, onde pegar a
  chave, capacidades, modelos sugeridos, se aceita modelo digitado, endereço) e como montar o
  cliente (`build(chave, endereço)`, objeto com `.chat.completions.create(...)` no formato da
  OpenAI) e quanto custou cada resposta (`cost(resposta)`).
- `LLMProvider`: protocolo de uso, `complete(messages, json=False, model=...) -> (texto, custo)`.
- `ChatProvider`: implementação do protocolo sobre qualquer cliente no formato da OpenAI. Erros do
  cliente viram os erros de `errors.py` (chave, saldo, rede...).
"""

from __future__ import annotations

import base64
import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Protocol, runtime_checkable

from adspy.modeling.providers.errors import classify_error

log = logging.getLogger(__name__)

# `content` é texto ou, na mensagem com imagem, a lista de partes no formato da OpenAI.
Messages = list[dict[str, Any]]

CAP_TEXT = "text"
CAP_JSON = "json"
CAP_VISION = "vision"

# Preço de tabela do DeepSeek (deepseek-chat), US$ por milhão de tokens, sem desconto de cache.
# Serve só para estimar o gasto quando o fornecedor não informa o custo (a DeepSeek direta e os
# compatíveis com a OpenAI); ajuste aqui se o fornecedor mudar os valores. O muapi informa o
# custo real em cada resposta; o Ollama (local) não custa nada.
PRICE_INPUT_PER_M = Decimal("0.27")
PRICE_OUTPUT_PER_M = Decimal("1.10")
_CENT = Decimal("0.00001")


def image_message(text: str, image: bytes, mime: str = "image/jpeg") -> dict[str, Any]:
    """Mensagem de usuário com texto e uma imagem, no formato da OpenAI (data URL)."""
    dados = base64.b64encode(image).decode("ascii")
    return {
        "role": "user",
        "content": [
            {"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{dados}"}},
        ],
    }


def text_of(content: Any) -> str:
    """Só o texto de um `content` (texto puro ou lista de partes)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            str(p.get("text") or "")
            for p in content
            if isinstance(p, dict) and p.get("type") == "text"
        )
    return ""


def image_of(messages: Messages) -> tuple[str, bytes] | None:
    """`(mime, bytes)` da primeira imagem em data URL das mensagens (None se não houver)."""
    for m in messages:
        partes = m.get("content")
        if not isinstance(partes, list):
            continue
        for p in partes:
            if not isinstance(p, dict) or p.get("type") != "image_url":
                continue
            url = str((p.get("image_url") or {}).get("url") or "")
            cabeca, sep, dados = url.partition(";base64,")
            if sep and cabeca.startswith("data:"):
                return cabeca[5:], base64.b64decode(dados)
    return None


def estimate_cost(usage: Any) -> Decimal:
    """Custo em US$ a partir do `usage` devolvido pela API (tokens de entrada e saída)."""
    if usage is None:
        return Decimal("0")
    prompt = int(getattr(usage, "prompt_tokens", 0) or 0)
    completion = int(getattr(usage, "completion_tokens", 0) or 0)
    cost = (Decimal(prompt) * PRICE_INPUT_PER_M + Decimal(completion) * PRICE_OUTPUT_PER_M) / (
        Decimal(1_000_000)
    )
    return cost.quantize(_CENT)


def response_cost(response: Any) -> Decimal:
    """Custo da chamada: o informado pelo fornecedor (`.cost_usd`) ou a estimativa por tokens."""
    informado = getattr(response, "cost_usd", None)
    if informado is not None:
        return Decimal(str(informado)).quantize(_CENT)
    return estimate_cost(getattr(response, "usage", None))


def zero_cost(_response: Any) -> Decimal:
    return Decimal("0")


@dataclass(frozen=True)
class ProviderSpec:
    id: str
    label: str
    site: str  # onde pegar a chave (texto para a tela)
    key_setting: str | None  # chave na tabela `settings`; None = não usa chave (local)
    key_hint: str  # formato esperado da chave (texto para a tela)
    description: str  # explicação simples para a tela
    capabilities: tuple[str, ...]
    suggested_models: tuple[str, ...]
    default_model: str
    free_model: bool  # aceita modelo digitado (além das sugestões)
    default_base_url: str = ""
    base_url_editable: bool = False
    local: bool = False  # roda no computador do usuário (custo 0, erro manda abrir o app)
    build: Callable[[str, str], Any] = field(default=lambda key, url: None, repr=False)
    cost: Callable[[Any], Decimal] = field(default=response_cost, repr=False)

    @property
    def needs_key(self) -> bool:
        return self.key_setting is not None

    @property
    def paid(self) -> bool:
        return not self.local


@runtime_checkable
class LLMProvider(Protocol):
    """Um fornecedor pronto para uso: chave, endereço e modelo já resolvidos."""

    spec: ProviderSpec
    model: str

    def complete(
        self, messages: Messages, json: bool = False, model: str | None = None,
        temperature: float = 0.3,
    ) -> tuple[str, Decimal]: ...


class ChatProvider:
    """`LLMProvider` sobre um cliente no formato da OpenAI (`.chat.completions.create`)."""

    def __init__(
        self, spec: ProviderSpec, client: Any, model: str, *, base_url: str = "",
        secrets: Iterable[str] = (),
    ) -> None:
        self.spec = spec
        self.client = client
        self.model = model
        self.base_url = base_url
        self._secrets = tuple(s for s in secrets if s)

    def complete(
        self, messages: Messages, json: bool = False, model: str | None = None,
        temperature: float = 0.3,
    ) -> tuple[str, Decimal]:
        kwargs: dict[str, Any] = {
            "model": model or self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if json:
            kwargs["response_format"] = {"type": "json_object"}
        try:
            response = self.client.chat.completions.create(**kwargs)
        except Exception as exc:  # noqa: BLE001 - todo erro do cliente vira erro da camada de IA
            erro = classify_error(
                exc, local=self.spec.local, base_url=self.base_url, secrets=self._secrets
            )
            # `from None`: o erro cru do cliente pode trazer a chave e iria para o traceback que
            # o worker grava em `jobs.last_error` e no log. Só o tipo dele fica registrado.
            log.debug("Erro do cliente de IA (%s): %s", type(exc).__name__, erro)
            raise erro from None
        text = (response.choices[0].message.content or "").strip()
        return text, self.spec.cost(response)
