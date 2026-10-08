"""Schemas da esteira de testes (`/api/pipeline`)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

STAGES: tuple[tuple[str, str], ...] = (
    ("minerado", "Minerado"),
    ("em_analise", "Em análise"),
    ("criativos_prontos", "Criativos prontos"),
    ("subido", "Subido"),
    ("validado", "Validado"),
    ("descartado", "Descartado"),
)
STAGE_KEYS = tuple(k for k, _ in STAGES)
PRIORITIES = ("baixa", "media", "alta")


class PipelineProduct(BaseModel):
    id: int
    name: str
    image_url: str | None = None
    temperature: float
    band: str


class PipelineCreative(BaseModel):
    id: int
    title: str | None = None
    thumb_url: str | None = None
    badge: str
    score: float


class PipelineCardOut(BaseModel):
    id: int
    stage: str
    position: int
    priority: str
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    product: PipelineProduct | None = None
    creative: PipelineCreative | None = None


class PipelineStage(BaseModel):
    key: str
    label: str
    count: int
    cards: list[PipelineCardOut]


class PipelineBoard(BaseModel):
    stages: list[PipelineStage]


class PipelineCreate(BaseModel):
    product_id: int | None = None
    creative_id: int | None = None
    stage: str = "minerado"
    priority: str = "media"
    notes: str | None = None


class PipelinePatch(BaseModel):
    stage: str | None = None
    position: int | None = None
    priority: str | None = None
    notes: str | None = None
