"""Schemas da aba "Para modelar" (`GET /modelable`)."""

from __future__ import annotations

from pydantic import BaseModel

from adspy.schemas.creatives import CreativeCard


class ModelingBreakdown(BaseModel):
    """Pontos da nota de modelagem, separados em "vende" e "dá para modelar"."""

    sale: int  # até 60: nota do criativo, selo, crescimento, réplicas
    modeling: int  # até 40: formato, vídeo arquivado, transcrição, anatomia, página de venda…
    reasons: list[str] = []  # o que conta a favor, em português, na ordem de peso
    missing: list[str] = []  # o que ainda falta para modelar com tudo na mão


class ModelableCard(CreativeCard):
    """Cartão de criativo com a nota de modelagem (0 a 100) e os motivos."""

    modeling_score: int
    modeling_breakdown: ModelingBreakdown
    has_transcript: bool = False
    ready: bool = False  # vídeo arquivado e transcrito: dá para modelar agora


class ModelableList(BaseModel):
    items: list[ModelableCard]
    total: int
    ready_total: int  # quantos dos `total` já estão prontos (vídeo + transcrição)
    page: int
    page_size: int
    # anúncios "não modelar" que os filtros pegariam e a lista deixou de fora (0 = nenhum,
    # ou a lista já está mostrando os bloqueados)
    blocked_hidden: int = 0
    # regra do "ativo confirmado": só entra o que a coleta viu nos últimos `seen_days` dias
    # (0 = regra desligada); `unconfirmed_total` = quantos ficaram de fora por causa dela
    seen_days: int = 0
    unconfirmed_total: int = 0
