"""Tipo de funil do anúncio (plano v5, N1, §2.3; sinais no dicionário §9).

`detect_funnel(destination, landing, text_norm, lexicon)` junta três fontes:

- o destino do link (`whatsapp`, e `lead_form` quando o coletor distingue o formulário da Meta);
- a página de venda (`landing`, um dicionário com as colunas de `landing_pages`: `final_url`,
  `first_url`, `domain`, `path_norm`, `title`, `checkout`, `info_platform`, `vsl_player`,
  `store_platform`, `text_excerpt`). Sem página lida, basta `url` com o link do anúncio;
- o texto do anúncio, já normalizado (`text_norm`), ou os acertos já casados (`hits`).

Só termos fortes do texto contam (os médios, como "descubra", sozinhos não definem funil).
Vários funis podem ter sinal; vence o primeiro desta ordem:
telemedicina > whatsapp > cod_form > quiz > advertorial > presell > vsl > infoproduto > loja >
lead_form > desconhecido.

Devolve `(tipo, sinais)`, com `sinais = {funil: [motivos]}` de todos os funis que tiveram sinal
(vai para `landing_pages.funnel_signals` e para o "por que caiu aqui").
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any
from urllib.parse import urlsplit

from adspy.lexicon.match import Hit, Lexicon, match_terms, match_text

FUNNEL_ORDER = (
    "telemedicina",
    "whatsapp",
    "cod_form",
    "quiz",
    "advertorial",
    "presell",
    "vsl",
    "infoproduto",
    "loja",
    "lead_form",
    "desconhecido",
)
UNKNOWN = "desconhecido"

# tipos de termo que valem como sinal de funil (os fracos ficam de fora)
_STRONG_KINDS = frozenset({"forte", "produto", "remedio", "truque"})

# dicionário §9 (domínios de telemedicina "a conferir": entram como sinal, não como verdade)
TELEMED_HOSTS = (
    "hims.com", "forhims.com", "forhers.com", "ro.co", "getroman.com", "numan.com",
    "manual.co", "keeps.com", "bluechew.com", "henrymeds.com", "noom.com", "joinfound.com",
    "joincalibrate.com", "lillydirect.lilly.com",
)
AFFILIATE_HOSTS = ("hop.clickbank.net", "clickbank.net", "digistore24.com", "buygoods.com")
QUIZ_HOSTS = ("inlead.digital", "inlead.com.br", "typeform.com", "quiz.")
COD_PLATFORMS = ("logzz", "coinzz", "dropi", "releasit", "easysell")
ADVERTORIAL_SEGMENTS = frozenset({
    "news", "noticia", "noticias", "saude", "health", "artigo", "article", "reportagem",
    "materia", "blog-saude", "health-news",
})
PRESELL_MARKS = ("presell", "pre-sell", "pre_sell", "prelander")
STRONG_VSL_PLAYERS = ("vturb", "pandavideo", "panda video", "converteai")
VSL_SHORT_TEXT = 1500  # player sem loja e com pouco texto = página de vídeo


def _host(url: str | None) -> str:
    if not url:
        return ""
    texto = str(url).strip()
    if "://" not in texto:
        texto = "https://" + texto.lstrip("/")
    try:
        host = urlsplit(texto).hostname or ""
    except ValueError:
        return ""
    host = host.lower().rstrip(".")
    return host[4:] if host.startswith("www.") else host


def _path(url: str | None) -> str:
    if not url:
        return ""
    texto = str(url).strip()
    if "://" not in texto:
        texto = "https://" + texto.lstrip("/")
    try:
        return (urlsplit(texto).path or "").lower()
    except ValueError:
        return ""


def _host_in(host: str, hosts: Iterable[str]) -> str | None:
    for h in hosts:
        if h.endswith("."):
            if host.startswith(h):
                return h
        elif host == h or host.endswith("." + h):
            return h
    return None


def _landing_hosts_paths(landing: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    hosts: list[str] = []
    paths: list[str] = []
    for chave in ("final_url", "first_url", "url"):
        url = landing.get(chave)
        if url:
            hosts.append(_host(url))
            paths.append(_path(url))
    if landing.get("domain"):
        hosts.append(str(landing["domain"]).lower())
    if landing.get("path_norm"):
        paths.append(str(landing["path_norm"]).lower())
    return [h for h in dict.fromkeys(hosts) if h], [p for p in dict.fromkeys(paths) if p]


def _landing_text(landing: Mapping[str, Any]) -> str:
    partes = [landing.get("title"), landing.get("text_excerpt")]
    return "\n".join(str(p) for p in partes if p)


def _platforms(landing: Mapping[str, Any]) -> list[str]:
    return [
        str(landing[c]).lower()
        for c in ("store_platform", "checkout", "info_platform")
        if landing.get(c)
    ]


def detect_funnel(
    destination: str | None,
    landing: Mapping[str, Any] | None,
    text_norm: str | None,
    lexicon: Lexicon,
    *,
    hits: Iterable[Hit] | None = None,
) -> tuple[str, dict[str, list[str]]]:
    """Tipo de funil e sinais (ver o topo do módulo).

    `hits`: acertos já casados nos campos do criativo (evita casar de novo); os do campo
    `landing` valem como texto da página. Sem `hits`, casa `text_norm` e o texto da página."""
    sinais: dict[str, list[str]] = {}

    def marca(tipo: str, motivo: str) -> None:
        lista = sinais.setdefault(tipo, [])
        if motivo not in lista:
            lista.append(motivo)

    if hits is None:
        todos = match_terms(text_norm, lexicon) if text_norm else []
        texto_pagina = _landing_text(landing) if landing else ""
        if texto_pagina:
            todos = [*todos, *match_text(texto_pagina, lexicon, field="landing")[0]]
    else:
        todos = list(hits)

    # --- destino do link ---
    if destination == "whatsapp":
        marca("whatsapp", "link para o WhatsApp")
    elif destination == "lead_form":
        marca("lead_form", "formulário instantâneo da Meta")

    # --- texto (anúncio, imagem e página) ---
    noticia_pagina: set[str] = set()
    for h in todos:
        if h.kind not in _STRONG_KINDS:
            continue
        rotulo = f'texto "{h.display or h.term}"'
        if h.dimension == "funil" and h.key in FUNNEL_ORDER:
            marca(h.key, rotulo)
        elif h.dimension == "oferta" and h.key == "pague_na_entrega":
            marca("cod_form", rotulo)
        elif h.dimension == "formato" and h.key == "telemedicina":
            marca("telemedicina", rotulo)
        if h.field == "landing" and (
            (h.dimension == "gancho" and h.key == "noticia")
            or (h.dimension == "risco" and h.key == "noticia_falsa")
        ):
            noticia_pagina.add(h.term)
    if len(noticia_pagina) >= 2:
        termos = ", ".join(sorted(noticia_pagina))
        marca("advertorial", f"página com cara de notícia ({termos})")

    # --- página de venda ---
    if landing:
        hosts, paths = _landing_hosts_paths(landing)
        for host in hosts:
            if (h := _host_in(host, TELEMED_HOSTS)) is not None:
                marca("telemedicina", f"domínio {h}")
            if (h := _host_in(host, AFFILIATE_HOSTS)) is not None:
                marca("presell", f"link de afiliado {h}")
            if (h := _host_in(host, QUIZ_HOSTS)) is not None:
                marca("quiz", f"domínio {host}")
        for caminho in paths:
            segmentos = {s for s in caminho.replace("_", "-").split("/") if s}
            if "quiz" in caminho:
                marca("quiz", f"caminho {caminho}")
            if segmentos & ADVERTORIAL_SEGMENTS:
                marca("advertorial", f"caminho {caminho}")
            if any(m in caminho for m in PRESELL_MARKS):
                marca("presell", f"caminho {caminho}")
        plataformas = _platforms(landing)
        for p in plataformas:
            if any(c in p for c in COD_PLATFORMS):
                marca("cod_form", f"plataforma {p}")
        player = str(landing.get("vsl_player") or "").lower()
        loja = landing.get("store_platform")
        if player:
            curto = len(str(landing.get("text_excerpt") or "")) < VSL_SHORT_TEXT
            if any(p in player for p in STRONG_VSL_PLAYERS):
                marca("vsl", f"player {landing['vsl_player']}")
            elif not loja and curto:
                marca("vsl", f"player {landing['vsl_player']} com pouco texto")
        if landing.get("info_platform") and not loja:
            marca("infoproduto", f"plataforma {landing['info_platform']}")
        if loja or landing.get("checkout"):
            marca("loja", f"loja {loja or landing.get('checkout')}")

    for tipo in FUNNEL_ORDER:
        if tipo in sinais:
            return tipo, sinais
    return UNKNOWN, sinais
