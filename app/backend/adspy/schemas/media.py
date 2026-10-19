"""Schemas da miniatura sob demanda (`POST /api/media/thumbs/ensure`)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from adspy.media.ensure import ENSURE_MAX_IDS


class EnsureThumbsIn(BaseModel):
    creative_ids: list[int] = Field(default_factory=list, max_length=ENSURE_MAX_IDS)


class EnsureThumbsOut(BaseModel):
    queued: int
    already_ok: int
    no_source: int
    failed: int
    # criativo -> endereço público da miniatura já baixada (chaves em texto no JSON)
    thumbs: dict[int, str]
    # ainda baixando: a interface pergunta de novo daqui a pouco
    pending: list[int]
    # sem link de imagem ou falha definitiva: a interface mostra um bloco neutro
    unavailable: list[int]
