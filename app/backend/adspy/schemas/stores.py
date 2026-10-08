"""Schemas de Lojas vencedoras (`GET /stores`)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class StoreOut(BaseModel):
    """Uma página anunciante no ranking, com o site principal dela."""

    id: int
    page_id: str
    name: str
    profile_uri: str | None = None
    like_count: int | None = None
    categories: list[str] = []
    home_country: str | None = None
    tracking: str
    competitor_id: int | None = None
    competitor_name: str | None = None
    domain: str | None = None
    domains_count: int = 0
    store_platform: str | None = None
    checkout: str | None = None
    info_platform: str | None = None
    active_creatives: int
    active_ads: int
    champions: int
    best_score: float | None = None
    oldest_start: date | None = None
    countries: list[str] = []
    # variação de anúncios ativos em 7 dias; None = ainda não há foto de 7 dias atrás
    growth_7d_delta: int | None = None


class StoreList(BaseModel):
    items: list[StoreOut]
    total: int
    page: int
    page_size: int


class StoreFollowOut(BaseModel):
    competitor_id: int
    competitor_name: str
    created: bool  # False = a página já era acompanhada
