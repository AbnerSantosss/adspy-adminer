"""Schemas do painel Hoje (`GET /api/today`)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from adspy.schemas.creatives import CreativeCard
from adspy.schemas.products import TopCreative


class TodayCollect(BaseModel):
    last_run_at: datetime | None = None
    last_status: str | None = None
    ads_seen_today: int = 0
    runs_today: int = 0
    paused_until: datetime | None = None
    failing_streak: int = 0


class CompetitorNews(BaseModel):
    competitor_id: int
    name: str
    new_ads: int
    paused_ads: int
    scaled: int


class HeatingProduct(BaseModel):
    id: int
    name: str
    image_url: str | None = None
    # melhor criativo: a interface usa a miniatura dele quando o produto não tem imagem própria
    main_creative: TopCreative | None = None
    temperature: float
    band: str
    delta_24h: float | None = None
    ads_active: int


class TodayAlert(BaseModel):
    level: Literal["erro", "aviso"]
    code: str
    message: str


class TodayOut(BaseModel):
    date: date
    empty: bool
    collect: TodayCollect
    new_champions: list[CreativeCard]
    rising: list[CreativeCard]
    trending: list[CreativeCard] = []  # "Em alta agora": os que mais cresceram de verdade
    countries: list[str] = []  # mercados pedidos (vazio = todos)
    competitor_news: list[CompetitorNews]
    heating_products: list[HeatingProduct]
    alerts: list[TodayAlert]
