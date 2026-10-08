"""Schemas de execuções de coleta."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class RunOut(BaseModel):
    id: int
    kind: str
    keyword_id: int | None = None
    keyword_term: str | None = None
    page_id: int | None = None
    page_name: str | None = None
    country: str
    started_at: datetime
    finished_at: datetime | None = None
    status: str
    complete: bool
    ads_seen: int
    ads_new: int
    ads_qualified: int
    error: str | None = None


class MarketUsage(BaseModel):
    """Uso do orçamento de coleta de hoje por grupo de mercado."""

    group: str
    label: str
    countries: list[str]
    weight: float
    budget: int  # anúncios que o grupo pode ler hoje
    used: int  # anúncios lidos hoje pelas palavras-chave do grupo
    active_keywords: int
    ads_7d: int  # anúncios lidos nos últimos 7 dias
    stale: bool  # tem palavra-chave ligada e não leu nada em 7 dias


class MarketUsageList(BaseModel):
    items: list[MarketUsage]
    daily_budget: int


class RunList(BaseModel):
    items: list[RunOut]
    total: int
    page: int
    page_size: int
