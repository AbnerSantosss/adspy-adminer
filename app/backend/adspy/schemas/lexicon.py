"""Schemas das rotas `/lexicon/*` (plano v5, N5). Contrato: wiki `contrato-api.md`."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from adspy.schemas.sensitive_block import MatchedTerm, RiskFlag


class LexiconTermOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    concept: str | None = None
    dimension: str
    niche: str | None = None
    key: str | None = None
    lang: str
    term: str
    display: str | None = None
    kind: str
    weight: float
    is_prefix: bool = False
    short_guard: bool = False
    collect: bool = False
    exact_phrase: bool = False
    verified: bool = True
    source: str
    active: bool = True
    hits_7d: int = 0
    last_hit_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class LexiconTermList(BaseModel):
    items: list[LexiconTermOut]
    total: int
    page: int
    page_size: int


class TermSaved(BaseModel):
    term: LexiconTermOut
    lexicon_version: int


class TermDeleted(BaseModel):
    id: int
    deleted: bool
    deactivated: bool
    lexicon_version: int


class TermCreate(BaseModel):
    dimension: str = "nicho"
    niche: str | None = None
    key: str | None = None
    lang: str
    term: str
    display: str | None = None
    kind: str
    weight: float | None = None  # None = peso padrão do tipo
    is_prefix: bool = False
    collect: bool = False
    exact_phrase: bool = False
    verified: bool = True
    concept: str | None = None


class TermPatch(BaseModel):
    """Qualquer subconjunto dos campos; campo ausente não muda."""

    term: str | None = None
    display: str | None = None
    kind: str | None = None
    weight: float | None = None
    key: str | None = None
    niche: str | None = None
    concept: str | None = None
    is_prefix: bool | None = None
    short_guard: bool | None = None
    collect: bool | None = None
    exact_phrase: bool | None = None
    verified: bool | None = None
    active: bool | None = None


class LexiconSuggestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    term: str
    display: str | None = None
    lang: str
    niche_guess: str | None = None
    key_guess: str | None = None
    kind_guess: str
    support: int = 0
    pages: int = 0
    lift: float | None = None
    countries: list[str] = []
    examples: list[int] = []
    origin: str
    status: str
    created_at: datetime
    decided_at: datetime | None = None


class SuggestionList(BaseModel):
    items: list[LexiconSuggestionOut]
    total: int
    page: int
    page_size: int


class SuggestionAccept(BaseModel):
    """Correções do palpite da mineração (tudo opcional)."""

    niche: str | None = None
    key: str | None = None
    kind: str | None = None
    collect: bool | None = None
    display: str | None = None
    dimension: str | None = None
    lang: str | None = None


class SuggestionAccepted(BaseModel):
    suggestion: LexiconSuggestionOut
    term: LexiconTermOut | None = None
    lexicon_version: int


class SuggestionRejected(BaseModel):
    suggestion: LexiconSuggestionOut


class SubnicheNode(BaseModel):
    key: str | None = None
    terms: int = 0
    ads: int = 0


class NicheNode(BaseModel):
    niche: str
    group: str
    priority: bool = False
    terms: int = 0
    inactive: int = 0
    ads: int = 0
    subniches: list[SubnicheNode] = []


class DimensionKey(BaseModel):
    key: str | None = None
    terms: int = 0
    ads: int = 0


class DimensionNode(BaseModel):
    dimension: str
    terms: int = 0
    keys: list[DimensionKey] = []


class LexiconTree(BaseModel):
    version: int
    groups: list[str]
    niches: list[NicheNode]
    dimensions: list[DimensionNode]


class LexiconTestBody(BaseModel):
    text: str = Field(max_length=20000)
    url: str | None = None
    lang: str | None = None
    page_name: str | None = None
    link_description: str | None = None


class NicheScore(BaseModel):
    niche: str
    score: float
    subniches: list[str] = []


class LexiconTestOut(BaseModel):
    status: str
    score: float
    primary_niche: str | None = None
    primary_subniche: str | None = None
    niches: list[NicheScore] = []
    matched: list[MatchedTerm] = []
    funnel_type: str | None = None
    funnel_signals: list[str] = []
    risk_flags: list[RiskFlag] = []
    reg_risk: str | None = None
    do_not_model: bool = False
    reasons: list[str] = []
    formats: list[str] = []
    ingredients: list[str] = []
    concepts: list[str] = []
    hooks: list[str] = []
    offer_flags: list[str] = []
    audience: list[str] = []
    obfuscated: bool = False
    lexicon_version: int


class ReclassifyOut(BaseModel):
    queued: bool
    job_id: int | None = None
