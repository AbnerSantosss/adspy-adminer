"""muapi.ai: revende vários modelos de texto (DeepSeek, GPT, Claude, Gemini e outros) no formato
próprio "envia e consulta o resultado". `MUAPI_MODELS` são os que valem sem carregar a lista; os
demais entram pelo botão "carregar modelos" da tela (`catalog.py`).

`MuapiClient` imita o `openai.OpenAI` (`.chat.completions.create(...)` e `.models.list()`) e
devolve também `.cost_usd` (custo real cobrado, lido da resposta). Movido de `llm.py`, que
reexporta os mesmos nomes.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

from adspy.config import settings
from adspy.modeling.providers.base import (
    CAP_JSON,
    CAP_TEXT,
    CAP_VISION,
    Messages,
    ProviderSpec,
    image_of,
    response_cost,
    text_of,
)
from adspy.modeling.providers.errors import MuapiError

MUAPI_KEY_SETTING = "ai_api_key_muapi"
MUAPI_MODELS = ("deepseek-v4-flash", "deepseek-v4-pro")
MUAPI_DEFAULT_MAX_TOKENS = 6000
MUAPI_POLL_INTERVAL_S = 1.5
MUAPI_TIMEOUT_S = 240.0
# Envio de arquivo (documentação pública em muapi.ai/docs/file-upload): formulário com o
# campo `file`; a resposta traz o link em `url` (versões antigas: `file_url` ou `data.url`).
MUAPI_UPLOAD_PATH = "/upload_file"
MUAPI_IMAGE_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MUAPI_JSON_HINT = (
    "Responda somente com um objeto JSON válido, sem texto antes ou depois e sem cerca de código."
)


def messages_to_prompt(messages: Messages, *, json: bool = False) -> tuple[str, str]:
    """Converte a conversa (papéis system/user/assistant) em `(prompt, system_prompt)` do muapi.

    O muapi recebe um texto só: as mensagens `system` viram o `system_prompt`; uma única mensagem
    de usuário vira o `prompt`; uma conversa com mais voltas (a repetição do JSON ou do roteiro)
    vira uma transcrição com "Usuário:"/"Assistente:". Em modo JSON a instrução de responder só
    com JSON entra no `system_prompt`, já que o muapi não tem `response_format`.
    """
    sistema = [text_of(m["content"]) for m in messages if m.get("role") == "system"]
    resto = [m for m in messages if m.get("role") != "system"]
    if json:
        sistema.append(MUAPI_JSON_HINT)
    if len(resto) == 1:
        prompt = text_of(resto[0]["content"])
    else:
        partes = []
        for m in resto:
            quem = "Assistente" if m.get("role") == "assistant" else "Usuário"
            partes.append(f"### {quem}:\n{text_of(m['content'])}")
        prompt = "\n\n".join(partes)
    return prompt, "\n\n".join(sistema)


class MuapiResponse:
    """Resposta no formato que `complete()` espera (`.choices[0].message.content`) + custo real."""

    def __init__(self, text: str, cost_usd: Decimal, request_id: str = "") -> None:
        self.choices = [SimpleNamespace(message=SimpleNamespace(content=text))]
        self.usage = None  # o muapi não informa tokens; o custo vem pronto
        self.cost_usd = cost_usd
        self.request_id = request_id


class MuapiClient:
    """Cliente do muapi.ai no formato "envia a tarefa e consulta o resultado".

    `POST {base}/{modelo}` com `prompt`/`system_prompt` devolve `request_id`; o resultado sai em
    `GET {base}/predictions/{request_id}/result` com `status` (`queued`, `processing`,
    `completed`, `failed`, `cancelled`), `outputs` (lista de textos) e `cost.amount_usd`.
    A chave vai no cabeçalho `x-api-key`. Mensagem com imagem (`image_message`): o arquivo
    sobe antes por `POST {base}/upload_file` e o link devolvido vai em `image_url`.
    Expõe `.chat.completions.create(...)` e
    `.models.list()` para ser usado no lugar do `openai.OpenAI`.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str | None = None,
        *,
        timeout_s: float = MUAPI_TIMEOUT_S,
        poll_interval_s: float = MUAPI_POLL_INTERVAL_S,
        transport: Any = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        import httpx  # import tardio: só quando a IA é usada de verdade

        self._http = httpx.Client(
            base_url=(base_url or settings.muapi_base_url).rstrip("/"),
            # sem Content-Type fixo: o httpx põe o certo (JSON ou formulário com arquivo)
            headers={"x-api-key": api_key},
            timeout=60.0,
            transport=transport,
        )
        self._timeout_s = timeout_s
        self._poll_interval_s = poll_interval_s
        self._sleep = sleep
        self.balance_usd: float | None = None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.models = SimpleNamespace(list=self.list_models)

    def __repr__(self) -> str:  # nunca mostra a chave
        return "MuapiClient(x-api-key=***)"

    def list_models(self) -> Any:
        """Confere a chave sem gastar (`/account/balance`) e devolve os modelos conhecidos."""
        resposta = self._http.get("/account/balance")
        resposta.raise_for_status()  # 401 vira HTTPStatusError com "401" na mensagem
        dados = resposta.json() if resposta.content else {}
        try:
            self.balance_usd = float(dados.get("balance"))
        except (TypeError, ValueError, AttributeError):
            self.balance_usd = None
        return SimpleNamespace(data=[SimpleNamespace(id=m) for m in MUAPI_MODELS])

    def upload_image(self, image: bytes, mime: str = "image/jpeg") -> str:
        """Sobe a imagem para o armazenamento do muapi e devolve o link público dela."""
        nome = f"quadros.{MUAPI_IMAGE_EXT.get(mime, 'jpg')}"
        envio = self._http.post(MUAPI_UPLOAD_PATH, files={"file": (nome, image, mime)})
        envio.raise_for_status()
        dados = envio.json() if envio.content else {}
        dados = dados if isinstance(dados, dict) else {}
        interno = dados.get("data") if isinstance(dados.get("data"), dict) else {}
        url = dados.get("url") or dados.get("file_url") or interno.get("url")
        if not isinstance(url, str) or not url.startswith("http"):
            raise MuapiError("O muapi não devolveu o link da imagem enviada.")
        return url

    def create(
        self,
        *,
        model: str,
        messages: Messages,
        temperature: float = 0.3,
        response_format: dict[str, Any] | None = None,
        max_tokens: int | None = None,
        **_ignorado: Any,
    ) -> MuapiResponse:
        prompt, sistema = messages_to_prompt(messages, json=bool(response_format))
        corpo: dict[str, Any] = {
            "prompt": prompt,
            "temperature": temperature,
            "max_tokens": max_tokens or MUAPI_DEFAULT_MAX_TOKENS,
        }
        if sistema:
            corpo["system_prompt"] = sistema
        imagem = image_of(messages)
        if imagem is not None:
            corpo["image_url"] = self.upload_image(imagem[1], imagem[0])
        envio = self._http.post(f"/{model}", json=corpo)
        if envio.status_code in (400, 422):
            # Só DeepSeek e Kimi declaram temperatura e limite de resposta; os outros modelos da
            # lista aceitam apenas o texto. Pedido recusado na validação não é cobrado: repete
            # uma vez só com o texto.
            manter = ("prompt", "system_prompt", "image_url")
            enxuto = {k: v for k, v in corpo.items() if k in manter}
            envio = self._http.post(f"/{model}", json=enxuto)
        envio.raise_for_status()
        request_id = str(envio.json().get("request_id") or "")
        if not request_id:
            raise MuapiError("O muapi não devolveu o número da tarefa.")

        limite = time.monotonic() + self._timeout_s
        while True:
            self._sleep(self._poll_interval_s)
            consulta = self._http.get(f"/predictions/{request_id}/result")
            consulta.raise_for_status()
            resultado = consulta.json()
            estado = str(resultado.get("status") or "")
            if estado == "completed":
                break
            if estado in ("failed", "cancelled"):
                erro = str(resultado.get("error") or "").strip() or estado
                raise MuapiError(f"O muapi devolveu a tarefa como {estado}: {erro[:300]}")
            if time.monotonic() > limite:
                raise MuapiError(
                    f"O muapi não respondeu em {int(self._timeout_s)} s (tarefa {request_id})."
                )

        saidas = resultado.get("outputs") or []
        texto = "".join(s for s in saidas if isinstance(s, str))
        custo = (resultado.get("cost") or {}).get("amount_usd") or 0
        return MuapiResponse(texto, Decimal(str(custo)), request_id)


def build(api_key: str, base_url: str) -> MuapiClient:
    return MuapiClient(api_key, base_url or None)


SPEC = ProviderSpec(
    id="muapi",
    label="muapi.ai",
    site="muapi.ai → Access keys",
    key_setting=MUAPI_KEY_SETTING,
    key_hint="64 letras e números",
    description="Uma chave só para vários modelos (DeepSeek, GPT, Claude, Gemini e outros), com "
    "cobrança por uso. Mostra o saldo da conta e carrega a lista de modelos pelo botão.",
    capabilities=(CAP_TEXT, CAP_JSON, CAP_VISION),
    suggested_models=MUAPI_MODELS,
    default_model=MUAPI_MODELS[0],
    free_model=False,  # o modelo vai no caminho da URL: só os conhecidos
    build=build,
    cost=response_cost,
)
