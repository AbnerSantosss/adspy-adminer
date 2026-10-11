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


class AiProviderOut(BaseModel):
    """Um fornecedor de IA que a tela pode escolher, com a situação da chave dele."""

    id: str  # "deepseek" | "muapi"
    label: str
    site: str  # onde pegar a chave
    key_hint: str  # formato esperado da chave
    models: list[str]
    model: str  # modelo em uso neste fornecedor
    configured: bool
    source: str | None = None  # "app", "env" ou None
    masked: str | None = None


class AiKeyOut(BaseModel):
    """Situação da IA (fornecedor ativo e chaves), sem nunca devolver uma chave inteira."""

    configured: bool
    source: str | None = None  # "app", "env" ou None
    masked: str | None = None
    model: str
    provider: str = "deepseek"
    providers: list[AiProviderOut] = []


class AiKeyIn(BaseModel):
    key: str = Field(default="", max_length=500)
    provider: str | None = Field(default=None, max_length=40)  # None = fornecedor ativo


class AiProviderIn(BaseModel):
    provider: str = Field(max_length=40)
    model: str | None = Field(default=None, max_length=80)


class AiKeyTestOut(BaseModel):
    ok: bool
    message: str
    model: str
    model_available: bool = True
    provider: str = "deepseek"
    balance_usd: float | None = None
