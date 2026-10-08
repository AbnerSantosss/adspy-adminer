"""Schemas das receitas de filtro (`/api/saved-filters`)."""

from __future__ import annotations

from pydantic import BaseModel, Field

SCOPES = ("creatives", "products")


class SavedFilterOut(BaseModel):
    id: int
    name: str
    scope: str
    params: dict
    builtin: bool


class SavedFilterList(BaseModel):
    items: list[SavedFilterOut]


class SavedFilterCreate(BaseModel):
    name: str
    scope: str = "creatives"
    params: dict = Field(default_factory=dict)


class SavedFilterPatch(BaseModel):
    name: str | None = None
    params: dict | None = None
