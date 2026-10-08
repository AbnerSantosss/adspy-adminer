"""Leitura da página de venda: download (httpx) e extração de título, preço e texto (§8.2).

`fetch_landing` é a única função daqui que usa a internet; aceita `client` para os testes
(`httpx.Client(transport=httpx.MockTransport(...))`). `extract` e as funções de preço são puras.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin, urlsplit

import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser

log = logging.getLogger(__name__)

MOBILE_UA = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Mobile Safari/537.36"
)
FETCH_TIMEOUT_S = 15.0
MAX_HTML_BYTES = 2 * 1024 * 1024
EXCERPT_CHARS = 6000
TITLE_CHARS = 300
MAX_PRICE = Decimal("9999999999.99")  # cabe em NUMERIC(12,2)


@dataclass
class FetchResult:
    final_url: str | None = None
    status_code: int | None = None
    html: str = ""
    error: str | None = None  # só falha de rede/leitura; status HTTP de erro fica em status_code
    truncated: bool = False


@dataclass
class Extracted:
    title: str | None = None
    price: Decimal | None = None
    currency: str | None = None
    image_url: str | None = None
    text_excerpt: str = ""
    og: dict[str, str] = field(default_factory=dict)
    # "catálogo" quando a página lista vários produtos com preços diferentes: nesse caso o
    # preço fica vazio em vez de mostrar o primeiro que apareceu
    price_note: str | None = None


# --------------------------------------------------------------------------- download


def _decode(raw: bytes, header_charset: str | None) -> str:
    """Decodifica o HTML: cabeçalho, depois `<meta charset>`, depois UTF-8 e latin-1."""
    candidatos: list[str] = []
    if header_charset:
        candidatos.append(header_charset)
    m = re.search(rb"<meta[^>]+charset=[\"']?\s*([A-Za-z0-9_\-]+)", raw[:4096], re.IGNORECASE)
    if m:
        candidatos.append(m.group(1).decode("ascii", "ignore"))
    candidatos.append("utf-8")
    for enc in candidatos:
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("latin-1", errors="replace")


def fetch_landing(url: str, *, client: httpx.Client | None = None) -> FetchResult:
    """Baixa a página com agente de celular, seguindo redirecionamentos.

    Timeout de 15 s; lê no máximo 2 MB (a leitura é interrompida ao passar disso). Nunca levanta:
    falha de rede vira `FetchResult.error` em português.
    """
    proprio = client is None
    cli = client or httpx.Client(timeout=FETCH_TIMEOUT_S, follow_redirects=True)
    headers = {
        "User-Agent": MOBILE_UA,
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
        "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.5,es;q=0.4",
    }
    try:
        with cli.stream("GET", url, headers=headers, follow_redirects=True) as resp:
            partes: list[bytes] = []
            total = 0
            truncado = False
            for pedaco in resp.iter_bytes():
                partes.append(pedaco)
                total += len(pedaco)
                if total >= MAX_HTML_BYTES:
                    truncado = True
                    break
            raw = b"".join(partes)[:MAX_HTML_BYTES]
            return FetchResult(
                final_url=str(resp.url),
                status_code=resp.status_code,
                html=_decode(raw, resp.charset_encoding),
                truncated=truncado,
            )
    except httpx.TimeoutException:
        return FetchResult(error=f"Tempo esgotado ({FETCH_TIMEOUT_S:.0f} s) ao abrir a página.")
    except httpx.TooManyRedirects:
        return FetchResult(error="Redirecionamentos demais ao abrir a página.")
    except httpx.HTTPError as exc:
        return FetchResult(error=f"Falha de rede ao abrir a página: {exc}")
    except Exception as exc:  # URL malformada, erro de TLS etc.
        return FetchResult(error=f"Não foi possível abrir a página: {exc}")
    finally:
        if proprio:
            cli.close()


# --------------------------------------------------------------------------- preço


def parse_price_number(valor) -> Decimal | None:
    """Converte '1.299,90', '1299.90', '29,90', 49.9 em Decimal. Zero, negativo ou lixo -> None."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, int | float):
        texto = repr(valor)
    else:
        texto = str(valor)
    texto = re.sub(r"[^0-9,.\-]", "", texto)
    if not texto or texto.startswith("-"):
        return None
    if "," in texto and "." in texto:
        decimal = "," if texto.rfind(",") > texto.rfind(".") else "."
        milhar = "." if decimal == "," else ","
        texto = texto.replace(milhar, "").replace(decimal, ".")
    elif "," in texto:
        antes, _, depois = texto.rpartition(",")
        if texto.count(",") > 1 or (len(depois) == 3 and antes.replace(",", "").isdigit()):
            texto = texto.replace(",", "")  # 1,299 ou 1,299,000: milhar
        else:
            texto = antes.replace(",", "") + "." + depois
    elif "." in texto:
        if re.fullmatch(r"\d{1,3}(\.\d{3})+", texto):
            texto = texto.replace(".", "")  # 1.299 / 1.299.000: milhar no padrão brasileiro
    try:
        num = Decimal(texto)
    except InvalidOperation:
        return None
    if num <= 0 or num > MAX_PRICE:
        return None
    return num.quantize(Decimal("0.01"))


_CURRENCY_SYMBOLS = {"R$": "BRL", "US$": "USD", "MX$": "MXN", "MXN": "MXN"}
_PRICE_TEXT_RE = re.compile(
    r"(?P<cur>R\$|US\$|MX\$|MXN|\$)\s*"
    r"(?P<num>\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)",
    re.IGNORECASE,
)


def currency_hint(final_url: str | None) -> str | None:
    """Moeda provável pela terminação do domínio (.br -> BRL, .mx -> MXN); senão None."""
    host = (urlsplit(final_url or "").hostname or "").lower()
    if host.endswith(".br"):
        return "BRL"
    if host.endswith(".mx"):
        return "MXN"
    return None


def price_from_text(text: str, final_url: str | None = None) -> tuple[Decimal | None, str | None]:
    """Primeira ocorrência de `R$`, `US$`, `MX$`/`MXN` ou `$` seguida de número (> 0)."""
    for m in _PRICE_TEXT_RE.finditer(text or ""):
        preco = parse_price_number(m.group("num"))
        if preco is None:
            continue
        simbolo = m.group("cur").upper()
        if simbolo == "$":
            moeda = currency_hint(final_url) or "USD"  # "$" solto: pelo domínio, senão dólar
        else:
            moeda = _CURRENCY_SYMBOLS[simbolo]
        return preco, moeda
    return None, None


CATALOG_NOTE = "catálogo"
CATALOG_MIN_TEXT_PRICES = 4  # preço "de/por" + parcela dão até 3 valores numa página de produto


def distinct_text_prices(text: str) -> int:
    """Quantos preços diferentes aparecem no texto visível."""
    valores = set()
    for m in _PRICE_TEXT_RE.finditer(text or ""):
        preco = parse_price_number(m.group("num"))
        if preco is not None:
            valores.add(preco)
    return len(valores)


def jsonld_product_prices(blocks: list[str]) -> int:
    """Quantos produtos com preços diferentes os JSON-LD da página descrevem."""
    precos = set()
    for bruto in blocks:
        try:
            dados = json.loads(bruto.strip())
        except (ValueError, TypeError):
            continue
        for no in _iter_json(dados):
            if not _is_type(no, "Product"):
                continue
            for oferta in _offers_of(no):
                preco = parse_price_number(oferta.get("price") or oferta.get("lowPrice"))
                if preco is not None:
                    precos.add((str(no.get("name") or no.get("sku") or ""), preco))
                    break
    return len({nome for nome, _ in precos}) if len({p for _, p in precos}) > 1 else 0


def _iter_json(node):
    """Percorre dicts e listas aninhados."""
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _iter_json(v)
    elif isinstance(node, list):
        for v in node:
            yield from _iter_json(v)


def _is_type(node: dict, nome: str) -> bool:
    tipo = node.get("@type")
    tipos = tipo if isinstance(tipo, list) else [tipo]
    return any(isinstance(t, str) and t.lower() == nome.lower() for t in tipos)


def _offers_of(product: dict) -> list[dict]:
    ofertas = product.get("offers")
    if isinstance(ofertas, dict):
        ofertas = [ofertas]
    achadas: list[dict] = []
    for o in ofertas or []:
        if isinstance(o, dict):
            achadas.append(o)
            sub = o.get("offers")  # AggregateOffer com ofertas dentro
            if isinstance(sub, dict):
                sub = [sub]
            achadas.extend(x for x in (sub or []) if isinstance(x, dict))
    return achadas


def _clean_currency(valor) -> str | None:
    if isinstance(valor, str) and re.fullmatch(r"[A-Za-z]{3}", valor.strip()):
        return valor.strip().upper()
    return None


def price_from_jsonld(blocks: list[str]) -> tuple[Decimal | None, str | None, str | None]:
    """(preço, moeda, imagem) do primeiro `Product` com oferta de preço válido nos JSON-LD."""
    for bruto in blocks:
        try:
            dados = json.loads(bruto.strip())
        except (ValueError, TypeError):
            continue
        for no in _iter_json(dados):
            if not _is_type(no, "Product"):
                continue
            imagem = no.get("image")
            if isinstance(imagem, list):
                imagem = imagem[0] if imagem else None
            if isinstance(imagem, dict):
                imagem = imagem.get("url")
            imagem = imagem if isinstance(imagem, str) else None
            for oferta in _offers_of(no):
                spec = oferta.get("priceSpecification")
                spec = spec[0] if isinstance(spec, list) and spec else spec
                candidatos = [oferta.get("price"), oferta.get("lowPrice")]
                if isinstance(spec, dict):
                    candidatos.append(spec.get("price"))
                for c in candidatos:
                    preco = parse_price_number(c)
                    if preco is not None:
                        moeda = _clean_currency(oferta.get("priceCurrency")) or (
                            _clean_currency(spec.get("priceCurrency"))
                            if isinstance(spec, dict)
                            else None
                        )
                        return preco, moeda, imagem
    return None, None, None


# --------------------------------------------------------------------------- extração

_WS_RE = re.compile(r"\s+")


def _clean(texto: str | None) -> str:
    return _WS_RE.sub(" ", texto or "").strip()


def _meta_map(tree: HTMLParser) -> dict[str, str]:
    mapa: dict[str, str] = {}
    for node in tree.css("meta"):
        chave = (node.attributes.get("property") or node.attributes.get("name") or "").lower()
        conteudo = node.attributes.get("content")
        if chave and conteudo and chave.startswith(("og:", "product:", "twitter:")):
            mapa.setdefault(chave, _clean(conteudo))
    return mapa


def visible_text(tree: HTMLParser) -> str:
    """Texto visível (sem script, style, noscript, template e svg), com espaços colapsados."""
    corpo = tree.body or tree.root
    if corpo is None:
        return ""
    for node in corpo.css("script, style, noscript, template, svg, iframe"):
        node.decompose()
    return _clean(corpo.text(separator=" "))


def extract(html: str | None, final_url: str | None = None) -> Extracted:
    """Título, preço, moeda, imagem e texto visível do HTML (função pura)."""
    if not html or not html.strip():
        return Extracted()
    tree = HTMLParser(html)
    og = _meta_map(tree)

    tag_titulo = tree.css_first("title")
    titulo = og.get("og:title") or _clean(tag_titulo.text() if tag_titulo else "")
    titulo = titulo[:TITLE_CHARS] or None

    blocos = [n.text() for n in tree.css('script[type="application/ld+json"]')]
    preco, moeda, img_ld = price_from_jsonld(blocos)
    if preco is None:
        for chave in ("og:price:amount", "product:price:amount"):
            preco = parse_price_number(og.get(chave))
            if preco is not None:
                moeda = _clean_currency(og.get("og:price:currency")) or _clean_currency(
                    og.get("product:price:currency")
                )
                break

    texto = visible_text(tree)
    nota = None
    if jsonld_product_prices(blocos) > 1:
        nota = CATALOG_NOTE
    elif preco is None:
        preco, moeda = price_from_text(texto, final_url)
        if preco is not None and distinct_text_prices(texto) >= CATALOG_MIN_TEXT_PRICES:
            nota = CATALOG_NOTE
    if nota:  # vitrine com vários produtos: nenhum preço representa a página
        preco = None
    if moeda is None and (preco is not None or nota):
        moeda = currency_hint(final_url)

    imagem = og.get("og:image") or og.get("og:image:url") or og.get("twitter:image") or img_ld
    if imagem:
        imagem = urljoin(final_url or "", imagem.strip())
        if not imagem.lower().startswith(("http://", "https://")):
            imagem = None

    return Extracted(
        title=titulo,
        price=preco,
        currency=moeda,
        image_url=imagem,
        text_excerpt=texto[:EXCERPT_CHARS],
        og=og,
        price_note=nota,
    )
