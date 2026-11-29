"""Loja Shopify: dados do produto pelo JSON público `/products/<handle>.json` (§8.2, item 4)
e o catálogo inteiro pelo `/products.json` (prova de loja, plano v6, E5)."""

from __future__ import annotations

import json
import re
import time
from datetime import date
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


CATALOG_PAGE_SIZE = 250
CATALOG_MAX_PAGES = 4  # até 1.000 produtos por loja; o resto fica de fora (marcado "parcial")
CATALOG_MAX_BYTES = 6 * 1024 * 1024
CATALOG_TIMEOUT_S = 12.0


class CatalogError(Exception):
    """O catálogo não pôde ser lido (loja fechada, sem Shopify, bloqueio, rede)."""


def _get_json_capped(cli: httpx.Client, url: str, limite: int) -> object:
    """GET com limite de tamanho lido em partes; levanta `CatalogError` com motivo curto."""
    try:
        with cli.stream(
            "GET", url, headers={"User-Agent": MOBILE_UA, "Accept": "application/json"}
        ) as resp:
            if resp.status_code == 429:
                raise CatalogError("a loja limitou o acesso (429)")
            if resp.status_code in (401, 403):
                raise CatalogError(f"a loja bloqueou a leitura ({resp.status_code})")
            if resp.status_code == 404:
                raise CatalogError("catálogo público desligado (404)")
            if resp.status_code != 200:
                raise CatalogError(f"resposta {resp.status_code}")
            partes: list[bytes] = []
            total = 0
            for bloco in resp.iter_bytes():
                total += len(bloco)
                if total > limite:
                    raise CatalogError("catálogo grande demais")
                partes.append(bloco)
    except httpx.TimeoutException as exc:
        raise CatalogError("a loja demorou para responder") from exc
    except httpx.HTTPError as exc:
        raise CatalogError("falha de rede") from exc
    try:
        return json.loads(b"".join(partes))
    except ValueError as exc:
        raise CatalogError("não respondeu como loja Shopify (senha ou outra plataforma)") from exc


def parse_catalog_product(produto: object) -> dict | None:
    """Campos que a prova de loja guarda de um item do `/products.json`; None se não servir."""
    if not isinstance(produto, dict):
        return None
    handle = str(produto.get("handle") or "").strip()
    if not handle:
        return None
    variacoes: dict[str, bool] = {}
    precos: list[Decimal] = []
    for v in produto.get("variants") or []:
        if not isinstance(v, dict):
            continue
        preco = parse_price_number(v.get("price"))
        if preco is not None:
            precos.append(preco)
        if v.get("id") is not None:
            variacoes[str(v["id"])] = bool(v.get("available"))
    publicado = None
    texto = str(produto.get("published_at") or produto.get("created_at") or "")[:10]
    try:
        publicado = date.fromisoformat(texto) if texto else None
    except ValueError:
        publicado = None
    pid = produto.get("id")
    return {
        "handle": handle[:300],
        "shopify_id": pid if isinstance(pid, int) else None,
        "title": (str(produto.get("title") or "").strip() or None),
        "price": min(precos) if precos else None,
        "available": any(variacoes.values()),
        "variants": variacoes,
        "published_at": publicado,
    }


def fetch_catalog(
    domain: str,
    *,
    client: httpx.Client | None = None,
    max_pages: int = CATALOG_MAX_PAGES,
    pause_s: float = 0.4,
) -> tuple[list[dict], bool]:
    """(produtos, truncado) do `/products.json` público da loja, página por página.

    Ritmo educado: uma página por vez, pausa curta entre elas, tempo e tamanho limitados.
    Levanta `CatalogError` se a primeira página falhar; falha numa página seguinte devolve o
    que já veio, marcado como truncado.
    """
    proprio = client is None
    cli = client or httpx.Client(timeout=CATALOG_TIMEOUT_S, follow_redirects=True)
    produtos: list[dict] = []
    truncado = False
    try:
        for pagina in range(1, max_pages + 1):
            url = f"https://{domain}/products.json?limit={CATALOG_PAGE_SIZE}&page={pagina}"
            try:
                dados = _get_json_capped(cli, url, CATALOG_MAX_BYTES)
            except CatalogError:
                if pagina == 1:
                    raise
                truncado = True
                break
            lista = dados.get("products") if isinstance(dados, dict) else None
            if not isinstance(lista, list):
                if pagina == 1:
                    raise CatalogError("não respondeu como loja Shopify")
                break
            produtos.extend(p for p in (parse_catalog_product(x) for x in lista) if p)
            if len(lista) < CATALOG_PAGE_SIZE:
                break
            if pagina == max_pages:
                truncado = True
            elif pause_s:
                time.sleep(pause_s)
    finally:
        if proprio:
            cli.close()
    return produtos, truncado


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
