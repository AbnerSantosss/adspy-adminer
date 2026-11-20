"""Bloco `sensitive` (classificação de nicho sensível) do cartão e do dossiê do criativo.

Fica num módulo próprio, sem importar `schemas.creatives`, para o dossiê (`CreativeDetail`) poder
usar o bloco sem ciclo de importação (plano v5, N5).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class MatchedTerm(BaseModel):
    """Um termo do léxico que bateu (o "por que caiu aqui")."""

    term: str
    field: str  # ad | link_description | page_name | page_category | ocr | landing | domain | ia
    weight: float = 0.0
    kind: str | None = None
    dimension: str | None = None
    niche: str | None = None
    key: str | None = None
    concept: str | None = None
    via_deobfuscation: bool = False
    flags: list[str] = []  # bandeiras que a IA sugeriu (só nos itens `field = "ia"`)


class RiskFlag(BaseModel):
    """Bandeira de risco com o motivo em português."""

    flag: str
    label: str
    level: str  # alto | medio | baixo
    blocks: bool  # bandeira grave: liga o "não modelar"
    terms: list[str] = []  # termos do léxico que acenderam a bandeira


class SensitiveInfo(BaseModel):
    """Resultado da classificação (`creative_sensitive`) pronto para a tela."""

    status: str  # sensivel | duvidoso | fora
    score: float
    niches: list[str] = []
    subniches: list[str] = []
    primary_niche: str | None = None
    primary_subniche: str | None = None
    scores: dict[str, float] = {}
    funnel_type: str | None = None
    formats: list[str] = []
    ingredients: list[str] = []
    concepts: list[str] = []
    hooks: list[str] = []
    offer_flags: list[str] = []
    audience: list[str] = []
    risk_flags: list[RiskFlag] = []
    reg_risk: str | None = None  # baixo | medio | alto
    do_not_model: bool = False
    do_not_model_reasons: list[str] = []
    obfuscated: bool = False
    matched: list[MatchedTerm] = []
    method: str = "regra"  # regra | ia | manual
    user_verdict: str | None = None  # certo | nicho_errado | nao_sensivel
    lexicon_version: int = 0
    classified_at: datetime | None = None
    has_ocr: bool = False
