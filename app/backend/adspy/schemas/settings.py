"""Schemas das configurações editáveis."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SettingItem(BaseModel):
    key: str
    value: Any = None
    default: Any = None
    label: str
    description: str
    group: str
    type: str
    unit: str | None = None
    min: float | None = None
    max: float | None = None
    options: list[str] | None = None


class SettingGroup(BaseModel):
    key: str
    label: str


class SettingsOut(BaseModel):
    items: list[SettingItem]
    groups: list[SettingGroup]


class SettingsReset(BaseModel):
    keys: list[str] | None = Field(default=None)


class RescoreOut(BaseModel):
    queued: bool
    job_id: int | None = None


class AiKeyOut(BaseModel):
    """Situação da chave da IA, sem nunca devolver a chave inteira."""

    configured: bool
    source: str | None = None  # "app", "env" ou None
    masked: str | None = None
    model: str


class AiKeyIn(BaseModel):
    key: str = Field(default="", max_length=500)


class AiKeyTestOut(BaseModel):
    ok: bool
    message: str
    model: str
    model_available: bool = True
