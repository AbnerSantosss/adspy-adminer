"""Schemas de páginas anunciantes."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

Tracking = Literal["none", "watch", "auto"]


class PageOut(BaseModel):
    id: int
    page_id: str
    name: str
    profile_uri: str | None = None
    like_count: int | None = None
    categories: list[str] | None = None
    home_country: str | None = None
    tracking: str
    competitor_id: int | None = None
    collect_interval_h: int
    next_collect_at: datetime | None = None
    last_complete_collect_at: datetime | None = None
    priority: Decimal
    first_seen_at: datetime
    active_creatives: int
    total_creatives: int
    qualified_creatives: int


class PageList(BaseModel):
    items: list[PageOut]
    total: int
    page: int
    page_size: int


class PageDaily(BaseModel):
    day: date
    active_creatives: int
    active_ads: int
    new_creatives: int
    paused_creatives: int


class PageRun(BaseModel):
    id: int
    started_at: datetime
    finished_at: datetime | None = None
    status: str
    complete: bool
    ads_seen: int
    ads_new: int
    ads_qualified: int
    error: str | None = None


class PageDetail(PageOut):
    daily: list[PageDaily]
    runs: list[PageRun]


class PagePatch(BaseModel):
    tracking: Tracking | None = None
    collect_interval_h: int | None = Field(default=None, ge=1, le=720)
    priority: Decimal | None = Field(default=None, ge=0, le=100)
