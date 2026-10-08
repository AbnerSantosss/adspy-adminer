"""Schemas de coleções."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, field_validator

from adspy.schemas.creatives import CreativeCard


class CollectionIn(BaseModel):
    name: str
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("o nome não pode ficar vazio")
        return v


class CollectionPatch(BaseModel):
    name: str | None = None
    notes: str | None = None


class CollectionOut(BaseModel):
    id: int
    name: str
    notes: str | None = None
    created_at: datetime
    count: int
    covers: list[str] = []


class CollectionList(BaseModel):
    items: list[CollectionOut]
    total: int


class CollectionItemOut(BaseModel):
    creative: CreativeCard
    note: str | None = None
    added_at: datetime


class CollectionDetail(BaseModel):
    id: int
    name: str
    notes: str | None = None
    created_at: datetime
    count: int
    items: list[CollectionItemOut]


class ItemNote(BaseModel):
    note: str | None = None


class ItemsBatch(BaseModel):
    creative_ids: list[int]


class CollectionExportOut(BaseModel):
    paths: list[str]
    count: int
