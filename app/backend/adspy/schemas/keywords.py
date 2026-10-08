"""Schemas de palavras-chave."""

from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

_COUNTRY_RE = re.compile(r"^[A-Za-z]{2,3}$")
_LANG_RE = re.compile(r"^[A-Za-z]{2,3}(-[A-Za-z]{2,4})?$")


def _clean_term(value: str) -> str:
    termo = " ".join(value.split())
    if not termo:
        raise ValueError("O termo não pode ficar vazio.")
    return termo


def _clean_country(value: str) -> str:
    pais = value.strip()
    if not _COUNTRY_RE.match(pais):
        raise ValueError("Use o código do país com 2 letras (ex.: BR).")
    return pais.upper()


def _clean_language(value: str) -> str:
    idioma = value.strip()
    if not _LANG_RE.match(idioma):
        raise ValueError("Use o código do idioma (ex.: pt).")
    return idioma.lower()


def _clean_niche(value: str | None) -> str | None:
    if value is None:
        return None
    nicho = " ".join(value.split())
    return nicho or None


class KeywordOut(BaseModel):
    id: int
    term: str
    country: str
    language: str
    niche: str | None = None
    active: bool
    interval_h: int
    max_ads: int
    last_run_at: datetime | None = None
    next_run_at: datetime | None = None
    ads_seen_total: int
    ads_qualified_total: int
    yield_rate: float | None = None


class KeywordList(BaseModel):
    items: list[KeywordOut]
    total: int


class KeywordCreate(BaseModel):
    term: str = Field(max_length=200)
    country: str
    language: str | None = None
    niche: str | None = Field(default=None, max_length=100)
    interval_h: int = Field(default=24, ge=1, le=720)
    max_ads: int = Field(default=500, ge=1, le=20000)
    active: bool = True

    _v_term = field_validator("term")(_clean_term)
    _v_country = field_validator("country")(_clean_country)
    _v_niche = field_validator("niche")(_clean_niche)

    @field_validator("language")
    @classmethod
    def _v_language(cls, value: str | None) -> str | None:
        return None if value is None or not value.strip() else _clean_language(value)


class KeywordPatch(BaseModel):
    term: str | None = Field(default=None, max_length=200)
    country: str | None = None
    language: str | None = None
    niche: str | None = Field(default=None, max_length=100)
    interval_h: int | None = Field(default=None, ge=1, le=720)
    max_ads: int | None = Field(default=None, ge=1, le=20000)
    active: bool | None = None

    @field_validator("term")
    @classmethod
    def _v_term(cls, value: str | None) -> str | None:
        return None if value is None else _clean_term(value)

    @field_validator("country")
    @classmethod
    def _v_country(cls, value: str | None) -> str | None:
        return None if value is None else _clean_country(value)

    @field_validator("language")
    @classmethod
    def _v_language(cls, value: str | None) -> str | None:
        return None if value is None else _clean_language(value)

    _v_niche = field_validator("niche")(_clean_niche)


class JobQueued(BaseModel):
    queued: bool
    job_id: int | None = None
