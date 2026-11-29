"""Catálogo de modelos de cada fornecedor (plano v6, E0): a lista que a tela mostra para escolher.

O muapi.ai e a OpenRouter publicam a lista de modelos numa rota aberta, sem chave. Aqui a
resposta bruta vira uma lista enxuta, no mesmo formato para os dois:

    {"id", "name", "vision", "free", "price_in_per_m", "price_out_per_m", "price_ref_usd",
     "context"}

- `vision`: o modelo aceita imagem (True/False) ou não se sabe (None).
- `price_in_per_m` / `price_out_per_m`: US$ por milhão de tokens de entrada e de saída (OpenRouter).
- `price_ref_usd`: preço de referência publicado pelo muapi, em US$. A lista não diz a unidade
  e a cobrança é dinâmica, então a tela mostra só como referência; o custo real de cada chamada
  vem na resposta e é o que conta para o teto do mês.

Este módulo não importa `llm` (quem grava no banco é `llm.save_catalog`). Testes trocam
`http_get_json` ou chamam `parse_muapi` / `parse_openrouter` com uma resposta de exemplo.
"""

from __future__ import annotations

from typing import Any

MUAPI_DEFAULT_BASE_URL = "https://api.muapi.ai/api/v1"
OPENROUTER_DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
CATALOG_TIMEOUT_S = 30.0

# muapi: só os modelos de conversa de uso geral (o resto da categoria é SEO, dados, personagens...)
MUAPI_TEXT_CATEGORY = "Text to Text"
MUAPI_TEXT_FAMILIES = ("text-generation", "llm")
# Conferido em 23/11/2026: `claude-sonnet-4-6` vinha com 1.0 na lista e 0.00035 na rota de
# estimativa. Preço de referência acima deste valor é tratado como erro de cadastro e some da tela.
MUAPI_PRICE_REF_MAX = 0.05


def http_get_json(url: str) -> Any:
    """GET sem chave numa rota pública de catálogo. Erros sobem ao chamador."""
    import httpx  # import tardio: só quando a lista é pedida

    resposta = httpx.get(
        url, timeout=CATALOG_TIMEOUT_S, follow_redirects=True,
        headers={"Accept": "application/json"},
    )
    resposta.raise_for_status()
    return resposta.json()


def _item(
    model_id: str,
    name: str = "",
    *,
    vision: bool | None = None,
    free: bool = False,
    price_in_per_m: float | None = None,
    price_out_per_m: float | None = None,
    price_ref_usd: float | None = None,
    context: int | None = None,
) -> dict[str, Any]:
    return {
        "id": model_id,
        "name": (name or model_id)[:120],
        "vision": vision,
        "free": free,
        "price_in_per_m": price_in_per_m,
        "price_out_per_m": price_out_per_m,
        "price_ref_usd": price_ref_usd,
        "context": context,
    }


def _float(valor: Any) -> float | None:
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return numero if numero >= 0 else None


def _fields(valor: Any) -> list[str]:
    """`input_fields` do muapi: lista de nomes (ou de objetos com `name`)."""
    if not isinstance(valor, list):
        return []
    nomes = [v.get("name") if isinstance(v, dict) else v for v in valor]
    return [n for n in nomes if isinstance(n, str) and n]


def parse_muapi(payload: Any) -> list[dict[str, Any]]:
    """Modelos de conversa do muapi que o app sabe chamar (`prompt` + `system_prompt`).

    Ficam de fora: desligados ou "em breve", os que não aceitam `system_prompt` e os que pedem
    um campo `model` (roteadores como `any-llm`), porque o cliente do app não manda esse campo.
    """
    modelos = payload.get("models") if isinstance(payload, dict) else None
    itens: list[dict[str, Any]] = []
    for m in modelos or []:
        if not isinstance(m, dict) or not isinstance(m.get("name"), str):
            continue
        if m.get("category") != MUAPI_TEXT_CATEGORY or m.get("family") not in MUAPI_TEXT_FAMILIES:
            continue
        if not m.get("is_enabled") or m.get("is_coming_soon"):
            continue
        campos = _fields(m.get("input_fields"))
        if "prompt" not in campos or "system_prompt" not in campos or "model" in campos:
            continue
        preco = _float(m.get("cost"))
        if preco is not None and preco > MUAPI_PRICE_REF_MAX:
            preco = None
        itens.append(
            _item(m["name"], vision="image_url" in campos, free=False, price_ref_usd=preco)
        )
    return sorted(itens, key=lambda i: i["id"])


def parse_openrouter(payload: Any) -> list[dict[str, Any]]:
    """Modelos da OpenRouter que respondem em texto, com preço por milhão de tokens."""
    modelos = payload.get("data") if isinstance(payload, dict) else None
    itens: list[dict[str, Any]] = []
    for m in modelos or []:
        if not isinstance(m, dict) or not isinstance(m.get("id"), str):
            continue
        arquitetura = m.get("architecture") if isinstance(m.get("architecture"), dict) else {}
        entradas = arquitetura.get("input_modalities") or []
        saidas = arquitetura.get("output_modalities") or ["text"]
        if "text" not in saidas:
            continue
        precos = m.get("pricing") if isinstance(m.get("pricing"), dict) else {}
        entrada, saida = _float(precos.get("prompt")), _float(precos.get("completion"))
        contexto = m.get("context_length")
        itens.append(
            _item(
                m["id"],
                m.get("name") if isinstance(m.get("name"), str) else "",
                vision="image" in entradas,
                free=entrada == 0 and saida == 0,
                price_in_per_m=None if entrada is None else round(entrada * 1_000_000, 4),
                price_out_per_m=None if saida is None else round(saida * 1_000_000, 4),
                context=contexto if isinstance(contexto, int) else None,
            )
        )
    return sorted(itens, key=lambda i: i["id"])


def plain(ids: list[str]) -> list[dict[str, Any]]:
    """Fornecedor sem catálogo público: só os nomes devolvidos pelo teste de conexão."""
    return [_item(i) for i in dict.fromkeys(ids) if isinstance(i, str) and i]


def fetch(provider: str, base_url: str = "") -> list[dict[str, Any]] | None:
    """Catálogo público do fornecedor, ou None quando ele não tem um (use `plain`)."""
    if provider == "muapi":
        raiz = (base_url or MUAPI_DEFAULT_BASE_URL).rstrip("/")
        return parse_muapi(http_get_json(f"{raiz}/models"))
    if provider == "openrouter":
        raiz = (base_url or OPENROUTER_DEFAULT_BASE_URL).rstrip("/")
        return parse_openrouter(http_get_json(f"{raiz}/models"))
    return None
