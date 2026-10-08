"""Schemas de meus produtos, roteiros modelados e ficha em .md."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, field_validator

PRODUCT_FIELDS = ("audience", "promise", "price", "proof", "notes")


class MyProductIn(BaseModel):
    name: str
    audience: str | None = None
    promise: str | None = None
    price: str | None = None
    proof: str | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("o nome não pode ficar vazio")
        return v


class MyProductPatch(BaseModel):
    name: str | None = None
    audience: str | None = None
    promise: str | None = None
    price: str | None = None
    proof: str | None = None
    notes: str | None = None


class MyProductOut(BaseModel):
    id: int
    name: str
    audience: str | None = None
    promise: str | None = None
    price: str | None = None
    proof: str | None = None
    notes: str | None = None


class MyProductList(BaseModel):
    items: list[MyProductOut]
    total: int


class BriefRequest(BaseModel):
    my_product_id: int | None = None
    my_product: MyProductIn | None = None
    save: bool = False


class BriefOut(BaseModel):
    id: int
    creative_id: int
    my_product: dict
    output_md: str
    model: str | None = None
    cost_usd: float
    created_at: datetime


class BriefList(BaseModel):
    items: list[BriefOut]
    total: int


class ExportOut(BaseModel):
    path: str
    files: int
