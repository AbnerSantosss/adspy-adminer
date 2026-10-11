"""Schema de /meta/options (valores para os filtros da interface)."""

from __future__ import annotations

from pydantic import BaseModel


class SortOption(BaseModel):
    value: str
    label: str


class MarketOption(BaseModel):
    """Um mercado (país) do filtro, com quantos criativos ativos ele tem agora."""

    code: str
    name: str
    group: str
    group_label: str
    active_creatives: int = 0
    active_keywords: int = 0


class NicheTopic(BaseModel):
    """Nicho do filtro de produtos (Quentes): valor, rótulo e grupo do seletor."""

    value: str
    label: str
    group: str


class CountOption(BaseModel):
    value: str
    label: str
    count: int = 0


class MetaOptions(BaseModel):
    countries: list[str]
    markets: list[MarketOption] = []
    page_categories: list[CountOption] = []
    triggers: list[SortOption] = []
    adult_niches: list[SortOption] = []
    health_niches: list[SortOption] = []
    languages: list[CountOption] = []
    offer_types: list[SortOption] = []
    landing_statuses: list[SortOption] = []
    format_labels: dict[str, str] = {}
    formats: list[str]
    destinations: list[str]
    badges: list[str]
    sorts: list[SortOption]
    destination_labels: dict[str, str] = {}
    badge_labels: dict[str, str] = {}
    checkouts: list[str] = []
    info_platforms: list[str] = []
    store_platforms: list[str] = []
    vsl_players: list[str] = []
    niches: list[str] = []
    niche_topics: list[NicheTopic] = []
    ctas: list[str] = []
    bands: list[SortOption] = []
    product_sorts: list[SortOption] = []
