"""Schemas da prova de loja (`GET /store-proof/{domain}`, plano v6, E5)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class TrancoPoint(BaseModel):
    day: date
    rank: int


class TrancoOut(BaseModel):
    checked_day: date | None = None  # último dia em que a lista foi conferida
    applicable: bool = True  # False: endereço de plataforma (a posição seria dela)
    rank: int | None = None  # posição nesse dia; None = fora da lista
    best_rank: int | None = None
    trend: Literal["subindo", "caindo", "estavel"] | None = None
    series: list[TrancoPoint] = []


class CatalogEvent(BaseModel):
    kind: Literal["novo", "preco", "voltou"]
    day: date
    handle: str
    title: str | None = None
    price: Decimal | None = None
    prev_price: Decimal | None = None


class CatalogOut(BaseModel):
    tracked_since: date | None = None
    last_day: date | None = None
    ok: bool | None = None
    error: str | None = None
    products_count: int | None = None
    truncated: bool = False
    days_read: int = 0
    new_count: int = 0
    price_changes: int = 0
    restocks: int = 0
    events: list[CatalogEvent] = []


class StoreProofOut(BaseModel):
    domain: str
    platform: str | None = None
    tranco: TrancoOut
    catalog: CatalogOut
