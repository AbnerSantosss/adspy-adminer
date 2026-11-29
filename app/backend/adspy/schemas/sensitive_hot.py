"""Schemas de `/sensitive/hot/*`: o que está escalando agora num país (plano v7).

Regra do usuário: país é filtro. Cada chamada olha um país só (`country`) e nunca mistura
listas de países diferentes. Ver [[plano-v7-escalando-e-digitais]].
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from adspy.schemas.creatives import PageRef, ProductRef
from adspy.schemas.sensitive import OfferLanding


class HotCountry(BaseModel):
    """Um país do seletor, com o tamanho do que há nele (só criativos sensíveis ativos)."""

    country: str  # ISO de duas letras, maiúsculo
    creatives: int
    offers: int
    active_ads: int


class HotNiche(BaseModel):
    """Um nicho sensível dentro do país escolhido."""

    niche: str
    offers: int
    creatives: int
    advertisers: int
    active_ads: int
    new_creatives_7d: int  # criativos vistos pela primeira vez nos últimos 7 dias
    growth_7d_pct: float | None = None  # média ponderada por anúncios ativos
    heat: float  # 0 a 100: o quanto o nicho está aquecendo neste país


class HotOverview(BaseModel):
    country: str
    countries: list[HotCountry]  # todos os países com sensível ativo, do maior para o menor
    niches: list[HotNiche]  # nichos do país escolhido, do mais quente para o menos
    generated_at: datetime


class HotOffer(BaseModel):
    """Uma oferta (produto, página de venda ou anunciante) escalando no país escolhido.

    Os números (`creatives`, `advertisers`, `active_ads`, crescimento, dias no ar) contam só os
    criativos que rodam no país pedido. `countries` lista todos os países onde a oferta aparece.
    """

    key: str  # p:<product_id> | l:<landing_page_id> | g:<page_id interno>
    title: str
    domain: str | None = None
    product: ProductRef | None = None
    landing: OfferLanding | None = None
    page: PageRef | None = None  # anunciante com mais anúncios ativos na oferta
    niche: str | None = None  # nicho principal mais comum
    niches: list[str] = []
    creatives: int
    advertisers: int
    active_ads: int
    new_creatives_7d: int = 0
    growth_7d_pct: float | None = None
    growth_72h_delta: int = 0
    days_active: int = 0  # dias desde o primeiro criativo visto neste país
    first_seen: datetime
    last_seen: datetime
    countries: list[str] = []
    funnel_types: list[str] = []
    checkout: str | None = None
    has_vsl: bool = False
    price_brl: float | None = None
    concepts: list[str] = []
    hooks: list[str] = []
    model_score: float  # 0 a 100: chance de modelar e vender rápido
    speed: Literal["rapido", "medio", "dificil"]
    reasons: list[str] = []  # frases curtas em português: por que a nota subiu
    warnings: list[str] = []  # frases curtas em português: o que segura a nota
    do_not_model: bool = False
    top_creative_id: int
    thumb_url: str | None = None


class HotOfferList(BaseModel):
    country: str
    items: list[HotOffer]
    total: int
    page: int
    page_size: int
