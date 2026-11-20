"""Schemas das rotas `/sensitive/*` (plano v5, N5). Contrato: wiki `contrato-api.md`."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from adspy.schemas.creatives import CreativeCard, PageRef, ProductRef
from adspy.schemas.sensitive_block import SensitiveInfo


class SensitiveCard(CreativeCard):
    """Cartão da grade sensível: o cartão de criativo de sempre + a classificação."""

    sensitive: SensitiveInfo
    page_sens_ads: int = 0
    page_tracking: str = "none"  # none | watch | auto


class SensitiveList(BaseModel):
    items: list[SensitiveCard]
    total: int
    page: int
    page_size: int


class FacetValue(BaseModel):
    value: str
    count: int


class SensitiveFacets(BaseModel):
    total: int
    market: dict[str, int]  # br | exterior | tudo
    tabs: dict[str, int]  # nichos prioritários | outros | todos
    groups: dict[str, list[FacetValue]]
    toggles: dict[str, int]  # do_not_model | obfuscated | cloaker | has_vsl | growing
    cached: bool = False
    generated_at: datetime


class OfferLanding(BaseModel):
    id: int
    domain: str
    final_url: str | None = None
    title: str | None = None
    checkout: str | None = None
    store_platform: str | None = None
    vsl_player: str | None = None
    funnel_type: str | None = None
    cloaker_suspect: bool = False


class SensitiveOffer(BaseModel):
    key: str  # p:<product_id> | l:<landing_page_id>
    product: ProductRef | None = None
    landing: OfferLanding | None = None
    creatives: int
    advertisers: int
    active_ads: int
    countries: list[str] = []
    niches: list[str] = []
    funnel_types: list[str] = []
    first_seen: datetime
    last_seen: datetime
    price_brl: float | None = None
    checkout: str | None = None
    top_creative_id: int
    thumb_url: str | None = None
    do_not_model: bool = False


class SensitiveOfferList(BaseModel):
    items: list[SensitiveOffer]
    total: int
    page: int
    page_size: int


class SensitiveAdvertiser(BaseModel):
    page: PageRef
    sens_ads: int
    sens_niches: list[str] = []
    creatives: int
    active_ads: int
    countries: list[str] = []
    last_seen: datetime
    tracking: str
    sens_promoted_at: datetime | None = None
    competitor_id: int | None = None
    next_collect_at: datetime | None = None
    top_creative_id: int
    thumb_url: str | None = None


class SensitiveAdvertiserList(BaseModel):
    items: list[SensitiveAdvertiser]
    total: int
    page: int
    page_size: int


class CountryCount(BaseModel):
    country: str
    creatives: int


class AngleOut(BaseModel):
    concept: str
    label: str
    kind: str | None = None
    niche: str | None = None
    creatives: int
    active_ads: int
    pages: int
    new_7d: int
    prev_7d: int
    growth_7d_pct: float | None = None
    countries: list[CountryCount] = []


class AngleList(BaseModel):
    items: list[AngleOut]
    total: int


class GapCountry(BaseModel):
    country: str
    ads_active: int = 0
    creatives: int = 0
    pages: int = 0
    first_seen: date | None = None
    last_seen: date | None = None


class ExampleCard(BaseModel):
    id: int
    thumb_url: str | None = None
    title: str | None = None
    body_text: str | None = None
    page_name: str | None = None
    countries: list[str] = []


class GapOut(BaseModel):
    concept: str
    label: str
    niche: str | None = None
    status: str  # so_fora | chegando | saturado_br | presente
    opportunity: float = 0.0
    gap_days: int | None = None
    home: str
    home_ads_active: int = 0
    home_creatives: int = 0
    home_pages: int = 0
    home_first_seen: date | None = None
    home_last_seen: date | None = None
    abroad_ads_active: int = 0
    abroad_creatives: int = 0
    abroad_pages: int = 0
    abroad_first_seen: date | None = None
    abroad_last_seen: date | None = None
    abroad_countries: list[str] = []
    countries: list[GapCountry] = []
    examples: list[int] = []
    example_cards: list[ExampleCard] = []
    members: list[str] = []


class GapList(BaseModel):
    items: list[GapOut]
    total: int
    updated_at: datetime | None = None


class CoverageCell(BaseModel):
    niche: str
    country: str
    keywords_active: int = 0
    keywords_paused: int = 0
    runs: int = 0
    ads_seen: int = 0
    sensitive_new: int = 0
    last_error: str | None = None
    last_error_at: datetime | None = None


class CoverageOut(BaseModel):
    since: datetime
    niches: list[str]
    countries: list[str]
    cells: list[CoverageCell]


class FeedbackBody(BaseModel):
    verdict: Literal["certo", "nicho_errado", "nao_sensivel"]
    niche: str | None = None
    subniche: str | None = None
