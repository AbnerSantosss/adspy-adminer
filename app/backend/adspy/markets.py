"""Mercados (países) em que o app coleta e filtra (plano v3, bloco A).

Fonte única dos nomes, grupos e idiomas dos mercados. O peso de cada grupo no orçamento diário
de coleta fica em `settings.collect_market_weights` (ver `jobs/scheduler.py`).

`GLOBAL` não é um país: marca o criativo de página coletada em todos os países (`country=ALL`)
cuja página não tem país conhecido. No filtro de país ele vale para qualquer mercado.
"""

from __future__ import annotations

from dataclasses import dataclass

GLOBAL = "GLOBAL"


@dataclass(frozen=True)
class Market:
    code: str
    name: str
    group: str  # br | us | latam | europe | others
    language: str
    seed_active: bool  # palavras-chave semente nascem ligadas?


MARKETS: tuple[Market, ...] = (
    Market("BR", "Brasil", "br", "pt", True),
    Market("US", "Estados Unidos", "us", "en", True),
    Market("MX", "México", "latam", "es", True),
    Market("CO", "Colômbia", "latam", "es", True),
    Market("CL", "Chile", "latam", "es", True),
    Market("PE", "Peru", "latam", "es", True),
    Market("AR", "Argentina", "latam", "es", True),
    Market("PT", "Portugal", "europe", "pt", False),
    Market("ES", "Espanha", "europe", "es", False),
    Market("IT", "Itália", "europe", "it", False),
    Market("DE", "Alemanha", "europe", "de", False),
    Market("FR", "França", "europe", "fr", False),
    Market("CA", "Canadá", "others", "en", False),
    Market("GB", "Reino Unido", "others", "en", False),
    Market("AU", "Austrália", "others", "en", False),
)

MARKET_BY_CODE: dict[str, Market] = {m.code: m for m in MARKETS}
MARKET_CODES: tuple[str, ...] = tuple(m.code for m in MARKETS)

GROUP_LABELS: dict[str, str] = {
    "br": "Brasil",
    "us": "Estados Unidos",
    "latam": "América Latina",
    "europe": "Europa",
    "others": "Canadá, Reino Unido e Austrália",
}
GROUPS: tuple[str, ...] = tuple(GROUP_LABELS)

# fatia do orçamento diário de anúncios lidos por grupo de mercado (soma 100)
DEFAULT_MARKET_WEIGHTS: dict[str, float] = {
    "br": 40, "us": 25, "latam": 25, "europe": 7, "others": 3,
}


def normalize_country(code: str | None) -> str:
    """Código de país em maiúsculas (UK vira GB, que é o código que a Meta usa)."""
    c = (code or "").strip().upper()
    return "GB" if c == "UK" else c


def group_of(code: str | None) -> str:
    """Grupo de orçamento do país. País fora da lista conta como `others`."""
    m = MARKET_BY_CODE.get(normalize_country(code))
    return m.group if m else "others"


def name_of(code: str | None) -> str:
    c = normalize_country(code)
    if c == GLOBAL:
        return "Vários países"
    m = MARKET_BY_CODE.get(c)
    return m.name if m else c
