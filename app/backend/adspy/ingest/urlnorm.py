"""Normalização de URL e chave de produto (plano-backend §8.1). Funções puras."""

from __future__ import annotations

import re
import unicodedata
from typing import NamedTuple
from urllib.parse import urlsplit


class NormalizedUrl(NamedTuple):
    host: str
    path: str
    url_key: str


# Hosts de checkout hospedado: mantém só o primeiro segmento do caminho.
CHECKOUT_HOSTS = frozenset(
    {
        "pay.kiwify.com.br",
        "pay.hotmart.com",
        "go.hotmart.com",
        "pay.cakto.com.br",
        "go.perfectpay.com.br",
        "app.monetizze.com.br",
        "sun.eduzz.com",
        "ev.braip.com",
    }
)
CHECKOUT_PREFIXES = ("checkout.", "pay.", "seguro.")

_PRODUCT_RE = re.compile(r"^(/(?:products|produtos|produto|p)/[^/]+)", re.IGNORECASE)


def _split(url: str | None) -> tuple[str, str]:
    """Devolve (host, caminho) já limpos. Esquema ausente vira https."""
    url = (url or "").strip()
    if not url:
        return "", "/"
    if "://" not in url:
        url = "https://" + url.lstrip("/")
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower().rstrip(".")
    except ValueError:
        return "", "/"
    if host.startswith("www."):
        host = host[4:]
    # barras duplicadas não mudam o recurso na prática; sem barra final
    path = re.sub(r"/{2,}", "/", parts.path or "").rstrip("/")
    return host, path or "/"


def normalize_url(url: str | None) -> NormalizedUrl:
    host, path = _split(url)
    return NormalizedUrl(host=host, path=path, url_key=f"{host}{path}")


def _is_checkout_host(host: str) -> bool:
    return host in CHECKOUT_HOSTS or host.startswith(CHECKOUT_PREFIXES)


def product_key(url: str | None) -> str:
    """Chave do produto: `url_key` com reduções por padrão de loja ou checkout."""
    host, path = _split(url)
    if _is_checkout_host(host):
        first = path.strip("/").split("/", 1)[0]
        return f"{host}/{first}"
    m = _PRODUCT_RE.match(path)
    if m:
        path = m.group(1)
    return f"{host}{path}"


def slugify(text: str | None) -> str:
    """ASCII minúsculo com hífens (ex.: 'Óculos Dobrável V4X' -> 'oculos-dobravel-v4x')."""
    norm = unicodedata.normalize("NFKD", text or "")
    ascii_text = norm.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
