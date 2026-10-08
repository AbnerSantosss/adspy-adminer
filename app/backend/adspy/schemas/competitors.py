"""Schemas de concorrentes (cadastro, páginas ligadas, diff e série diária)."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field, model_validator

from adspy.schemas.creatives import CreativeCard


class CompetitorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    notes: str | None = None


class CompetitorPatch(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    notes: str | None = None


class CompetitorPageIn(BaseModel):
    """Corpo de `POST /competitors/{id}/pages`: número, link da página ou link da biblioteca."""

    input: str | None = None
    url_or_id: str | None = None  # nome usado no plano-backend §13.3; equivale a `input`

    @model_validator(mode="after")
    def _um_dos_dois(self) -> CompetitorPageIn:
        if not ((self.input or "").strip() or (self.url_or_id or "").strip()):
            raise ValueError("Informe o número da página ou o link da página/biblioteca.")
        return self

    @property
    def text(self) -> str:
        return (self.input or self.url_or_id or "").strip()


class CompetitorPageOut(BaseModel):
    id: int
    page_id: str
    name: str
    tracking: str
    active_creatives: int = 0
    last_complete_collect_at: datetime | None = None


class CompetitorOut(BaseModel):
    id: int
    name: str
    notes: str | None = None
    created_at: datetime
    pages: list[CompetitorPageOut] = []
    active_creatives: int = 0
    new_7d: int = 0
    paused_7d: int = 0


class CompetitorList(BaseModel):
    items: list[CompetitorOut]
    total: int


class ScaledCard(CreativeCard):
    """Criativo escalado: o cartão mais a variação de anúncios ativos no período."""

    from_active_ads: int
    to_active_ads: int
    delta: int


class CompetitorDiff(BaseModel):
    days: int
    since: date
    new: list[CreativeCard] = []
    paused: list[CreativeCard] = []
    scaled: list[ScaledCard] = []


class StatPoint(BaseModel):
    day: date
    active_creatives: int
    active_ads: int
    new_creatives: int
    paused_creatives: int


class CompetitorStats(BaseModel):
    series: list[StatPoint]
