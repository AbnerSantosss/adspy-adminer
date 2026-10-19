"""Schemas de produtos (aba Quentes, detalhe e edição)."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel

from adspy.schemas.creatives import CreativeCard, Funnel, LandingInfo


class TopCreative(BaseModel):
    id: int
    thumb_url: str | None = None
    score: float
    badge: str


class ProductCard(BaseModel):
    """Item da aba Quentes (`GET /products`) e cabeçalho do produto."""

    id: int
    title: str | None = None
    domain: str
    price: float | None = None
    currency: str | None = None
    image_url: str | None = None
    temperature: float
    temp_breakdown: dict = {}
    confidence: str
    band: str  # teste | aquecendo | muito_quente | fervendo
    active_creatives: int
    active_ads: int
    pages_count: int
    countries: list[str] = []
    niche: str | None = None
    favorite: bool = False
    hidden: bool = False
    funnel: Funnel | None = None
    landing_status: str | None = None
    top_creatives: list[TopCreative] = []
    first_seen_at: datetime
    # plano v4: categoria da taxonomia, ruído, Opportunity Score e preço em R$
    category: str | None = None
    is_noise: bool = False
    opportunity: float | None = None
    price_brl: float | None = None
    evidence_level: str | None = None  # comprovada | sinal


class ProductList(BaseModel):
    items: list[ProductCard]
    total: int
    page: int
    page_size: int


class ProductDaily(BaseModel):
    day: date
    active_creatives: int
    active_ads: int
    new_creatives: int


class ProductPageOut(BaseModel):
    """Página anunciante que divulga o produto."""

    id: int
    page_id: str
    name: str
    like_count: int | None = None
    active_creatives: int
    tracking: str


class BrazilTerm(BaseModel):
    """Termo de busca sugerido e os links prontos na Shopee e no Mercado Livre."""

    term: str
    shopee_url: str
    mercado_livre_url: str


class BrazilMatchIn(BaseModel):
    """Produto parecido no Brasil, escolhido à mão pelo usuário (para modelar)."""

    url: str
    title: str | None = None
    price_brl: float | None = None
    note: str | None = None


class BrazilMatch(BrazilMatchIn):
    saved_at: datetime


class ProductDetail(BaseModel):
    product: ProductCard
    landing_page: LandingInfo | None = None
    daily: list[ProductDaily] = []
    creatives: list[CreativeCard] = []
    pages: list[ProductPageOut] = []
    brazil_terms: list[BrazilTerm] = []
    brazil_match: BrazilMatch | None = None


class ProductPatch(BaseModel):
    favorite: bool | None = None
    hidden: bool | None = None
    niche: str | None = None
    title: str | None = None
