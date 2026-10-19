"""Schemas das rotas de operação (`/ops`)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class OkOut(BaseModel):
    ok: bool = True


class RetryLandingsOut(BaseModel):
    """Resultado de "reler as páginas de venda com erro"."""

    failed: int  # páginas de venda com erro neste momento
    queued: int  # leituras novas colocadas na fila


class CollectNowOut(BaseModel):
    """Resultado de "varrer agora" (todas as palavras-chave e páginas voltam à fila)."""

    keywords: int  # coletas de palavra-chave enfileiradas
    pages: int  # coletas de página enfileiradas
    skipped: str | None = None  # motivo de nada ter entrado (pausa por bloqueio)


class DigestTestOut(BaseModel):
    sent: bool
    path: str | None = None
    message: str


class BackupOut(BaseModel):
    path: str
    size_bytes: int
    created_at: datetime


class BackupItem(BaseModel):
    name: str
    size_bytes: int
    created_at: datetime


class BackupList(BaseModel):
    items: list[BackupItem]
    dir: str
