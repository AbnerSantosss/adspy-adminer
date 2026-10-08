"""Schemas das assinaturas de tecnologia (`/api/signatures`)."""

from __future__ import annotations

from pydantic import BaseModel


class SignatureOut(BaseModel):
    id: int
    name: str
    category: str
    pattern: str
    match_in: str
    active: bool


class SignatureList(BaseModel):
    items: list[SignatureOut]
    # extras para montar o formulário: valores aceitos e rótulos em português
    categories: list[str] = []
    category_labels: dict[str, str] = {}
    match_in_options: list[str] = []


class SignatureCreate(BaseModel):
    name: str
    category: str
    pattern: str
    match_in: str = "html"
    active: bool = True


class SignaturePatch(BaseModel):
    name: str | None = None
    category: str | None = None
    pattern: str | None = None
    match_in: str | None = None
    active: bool | None = None
