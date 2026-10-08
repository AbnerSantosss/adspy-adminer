"""Loja Shopify: dados do produto pelo JSON público `/products/<handle>.json` (§8.2, item 4)."""

from __future__ import annotations

import re
from decimal import Decimal
from urllib.parse import urlsplit, urlunsplit

import httpx

from adspy.enrich.landing import FETCH_TIMEOUT_S, MOBILE_UA, parse_price_number

_PRODUCT_PATH_RE = re.compile(r"^(?:/[a-z]{2}(?:-[a-z]{2})?)?(/products/([^/?#]+))", re.IGNORECASE)


def _match(url: str | None):
    caminho = urlsplit(url or "").path
    caminho = re.sub(r"\.json$", "", caminho, flags=re.IGNORECASE)
    return _PRODUCT_PATH_RE.match(caminho)


def is_shopify_product_url(url: str | None) -> bool:
    """A URL tem o formato `/products/<handle>` das lojas Shopify (aceita prefixo `/pt-br`)."""
    return _match(url) is not None


def product_json_url(url: str | None) -> str | None:
    """`https://loja.com/products/<handle>.json` sem parâmetros; None se não for produto."""
    m = _match(url)
    if m is None:
        return None
    partes = urlsplit(url)
    if not partes.hostname:
        return None
    inicio = m.start(1)
    caminho = urlsplit(url).path
    prefixo = caminho[:inicio]
    caminho_json = f"{prefixo}{m.group(1)}.json"
    return urlunsplit((partes.scheme or "https", partes.netloc, caminho_json, "", ""))


ProductData = tuple[str | None, Decimal | None, str | None, str | None]


def parse_product_json(data: dict | None) -> ProductData:
    """(título, preço, moeda, URL da imagem) do JSON `/products/<handle>.json`.

    O JSON público da Shopify não traz moeda: devolve None nesse campo (quem chama completa
    com a moeda lida da página). O preço é o menor entre as variações com preço válido.
    """
    produto = (data or {}).get("product") if isinstance(data, dict) else None
    if not isinstance(produto, dict):
        return None, None, None, None
    titulo = (produto.get("title") or "").strip() or None
    precos = [
        p
        for p in (parse_price_number(v.get("price")) for v in produto.get("variants") or [])
        if p is not None
    ]
    preco = min(precos) if precos else None
    moeda = None
    for v in produto.get("variants") or []:
        c = v.get("price_currency") or v.get("currency")
        if isinstance(c, str) and re.fullmatch(r"[A-Za-z]{3}", c):
            moeda = c.upper()
            break
    imagem = None
    img = produto.get("image")
    if isinstance(img, dict) and img.get("src"):
        imagem = img["src"]
    elif produto.get("images"):
        primeira = produto["images"][0]
        imagem = primeira.get("src") if isinstance(primeira, dict) else None
    return titulo, preco, moeda, imagem


def fetch_product_json(url: str, *, client: httpx.Client | None = None) -> dict | None:
    """Baixa o JSON do produto. Devolve None em qualquer falha (a página já foi lida do HTML)."""
    alvo = product_json_url(url)
    if alvo is None:
        return None
    proprio = client is None
    cli = client or httpx.Client(timeout=FETCH_TIMEOUT_S, follow_redirects=True)
    try:
        resp = cli.get(alvo, headers={"User-Agent": MOBILE_UA, "Accept": "application/json"})
        if resp.status_code != 200 or len(resp.content) > 2 * 1024 * 1024:
            return None
        dados = resp.json()
        return dados if isinstance(dados, dict) else None
    except (httpx.HTTPError, ValueError):
        return None
    finally:
        if proprio:
            cli.close()
