"""Produtos digitais (plano v7, migração 0009): classificação de oferta digital por criativo.

`creative_digital` guarda, 1:1 com o criativo e só para quem pontuou, se o anúncio vende um
produto digital (ebook, guia, receita, protocolo, desafio, curso...) ou se o ângulo dele dá
para virar um ebook (truque, receita ou ritual vendido junto de um produto físico).
Ver [[plano-v7-escalando-e-digitais]].
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import REAL, BigInteger, ForeignKey, Index, Integer, Numeric, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from adspy.models.base import NOW, ONE, TSTZ, ZERO, Base

EMPTY_JSONB_LIST = text("'[]'::jsonb")


class CreativeDigital(Base):
    """Resultado do classificador de produto digital para um criativo.

    - `origin`: `digital` (o anúncio já vende um produto digital) ou `angulo` (vende outra coisa,
      mas o ângulo é um truque, receita ou ritual que cabe num ebook).
    - `format`: ebook | guia | receita | protocolo | desafio | plano | curso | planilha | app |
      audio | comunidade | outro.
    - `score`: certeza de 0 a 100 de que a classificação está certa.
    - `ebook_score`: de 0 a 100, o quanto é fácil transformar em ebook e vender só modelando o
      criativo (conteúdo simples de escrever, preço baixo, sem entrega física nem aula gravada).
    - `signals`: lista de textos curtos em português com o que pesou (aparece na tela).
    """

    __tablename__ = "creative_digital"
    __table_args__ = (
        Index("ix_creative_digital_origin", "origin"),
        Index("ix_creative_digital_format", "format"),
        Index("ix_creative_digital_ebook", "ebook_score"),
    )

    creative_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("creatives.id", ondelete="CASCADE"), primary_key=True
    )
    origin: Mapped[str] = mapped_column(Text, nullable=False)
    format: Mapped[str] = mapped_column(Text, nullable=False)
    score: Mapped[float] = mapped_column(REAL, nullable=False, server_default=ZERO)
    ebook_score: Mapped[float] = mapped_column(REAL, nullable=False, server_default=ZERO)
    lang: Mapped[str | None] = mapped_column(Text)
    platform: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str | None] = mapped_column(Text)
    signals: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=EMPTY_JSONB_LIST)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ONE)
    classified_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
