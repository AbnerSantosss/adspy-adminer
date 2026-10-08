"""Classificação de destino do link do anúncio (plano-backend §7.3). Funções puras."""

from __future__ import annotations

from collections.abc import Mapping
from urllib.parse import parse_qs, urlsplit

import tldextract

# Carga inicial de domain_rules (domínio -> tipo).
DEFAULT_DOMAIN_RULES: dict[str, str] = {
    **{d: "whatsapp" for d in ("api.whatsapp.com", "wa.me", "whatsapp.com", "wa.link")},
    **{
        d: "social"
        for d in (
            "instagram.com",
            "facebook.com",
            "fb.com",
            "fb.me",
            "m.me",
            "messenger.com",
            "tiktok.com",
            "youtube.com",
            "youtu.be",
            "t.me",
        )
    },
    **{d: "app" for d in ("play.google.com", "apps.apple.com", "onelink.me", "app.adjust.com")},
    **{
        d: "marketplace"
        for d in (
            "shopee.com.br",
            "mercadolivre.com.br",
            "mercadolibre.com",
            "amazon.com.br",
            "amazon.com",
            "aliexpress.com",
            "shein.com",
            "magazineluiza.com.br",
            "temu.com",
            "ebay.com",
            "walmart.com",
        )
    },
}

# Usa só a lista de sufixos embutida: nunca baixa nada da internet.
_EXTRACT = tldextract.TLDExtract(
    suffix_list_urls=(), cache_dir=None, include_psl_private_domains=False
)

_REDIRECTORS = frozenset({"l.facebook.com", "lm.facebook.com"})


def _parse(url: str):
    url = url.strip()
    if "://" not in url:
        url = "https://" + url.lstrip("/")
    return urlsplit(url)


def host_of(url: str | None) -> str | None:
    """Host em minúsculas, sem `www.`; None se não houver."""
    if not url or not str(url).strip():
        return None
    try:
        host = _parse(str(url)).hostname
    except ValueError:
        return None
    if not host:
        return None
    host = host.lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host or None


def registrable_domain(host: str | None) -> str | None:
    """Domínio registrável (ex.: `loja.exemplo.com.br` -> `exemplo.com.br`)."""
    if not host:
        return None
    ext = _EXTRACT(host)
    if ext.domain and ext.suffix:
        return f"{ext.domain}.{ext.suffix}"
    return None


def _unwrap_redirect(url: str) -> str:
    """`l.facebook.com/l.php?u=<destino>` -> destino (até 3 níveis)."""
    for _ in range(3):
        if host_of(url) not in _REDIRECTORS:
            break
        try:
            qs = parse_qs(_parse(url).query)
        except ValueError:
            break
        target = (qs.get("u") or [None])[0]
        if not target:
            break
        url = target
    return url


def classify_destination(link_url: str | None, rules: Mapping[str, str] | None = None) -> str:
    """`sem_link`, o tipo cadastrado em `rules` (host ou domínio registrável) ou `site`."""
    if not link_url or not str(link_url).strip():
        return "sem_link"
    rules = DEFAULT_DOMAIN_RULES if rules is None else rules
    url = _unwrap_redirect(str(link_url))
    host = host_of(url)
    if not host:
        return "sem_link"
    if host in rules:
        return rules[host]
    domain = registrable_domain(host)
    if domain and domain in rules:
        return rules[domain]
    # subdomínios intermediários (ex.: x.api.whatsapp.com): sobe até achar regra
    parts = host.split(".")
    for i in range(1, len(parts) - 1):
        candidate = ".".join(parts[i:])
        if candidate in rules:
            return rules[candidate]
    return "site"


def is_qualified(destination: str, display_format: str | None) -> bool:
    return destination == "site" and display_format != "DPA"
