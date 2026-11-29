"""Schemas de meus produtos, roteiros modelados e ficha em .md."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, field_validator

# `appearance` (como é o produto) e `image_url` (link da foto real) vieram na E1 do plano v6
PRODUCT_FIELDS = (
    "audience", "promise", "price", "proof", "notes", "appearance", "image_url",
)
IMAGE_URL_MAX = 2000

BriefMode = Literal["gravar", "ia"]


def clean_image_url(value: str | None) -> str | None:
    """Link da foto do produto: vazio vira `None`; só http(s), sem espaços."""
    if value is None:
        return None
    url = value.strip()
    if not url:
        return None
    if len(url) > IMAGE_URL_MAX:
        raise ValueError("o link da foto é longo demais")
    if not url.lower().startswith(("http://", "https://")) or any(c.isspace() for c in url):
        raise ValueError("o link da foto precisa começar com http:// ou https://")
    return url


class MyProductIn(BaseModel):
    name: str
    audience: str | None = None
    promise: str | None = None
    price: str | None = None
    proof: str | None = None
    notes: str | None = None
    appearance: str | None = None
    image_url: str | None = None

    @field_validator("image_url")
    @classmethod
    def _image_url_ok(cls, v: str | None) -> str | None:
        return clean_image_url(v)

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
    appearance: str | None = None
    image_url: str | None = None

    @field_validator("image_url")
    @classmethod
    def _image_url_ok(cls, v: str | None) -> str | None:
        return clean_image_url(v)


class MyProductOut(BaseModel):
    id: int
    name: str
    audience: str | None = None
    promise: str | None = None
    price: str | None = None
    proof: str | None = None
    notes: str | None = None
    appearance: str | None = None
    image_url: str | None = None


class MyProductList(BaseModel):
    items: list[MyProductOut]
    total: int


class BriefRequest(BaseModel):
    my_product_id: int | None = None
    my_product: MyProductIn | None = None
    save: bool = False
    # "gravar": cenas para gravar; "ia": kit de vídeo com IA (só prompts)
    mode: BriefMode = "gravar"


class BriefOut(BaseModel):
    id: int
    creative_id: int
    my_product: dict
    mode: str = "gravar"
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
