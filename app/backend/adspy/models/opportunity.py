"""Resultados de IA e resultados reais de campanha (plano v4, migração 0005)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from adspy.models.base import NOW, TSTZ, ZERO, Base, pk_col


class AiResult(Base):
    """Uma resposta de IA (`opportunity_verdict`, `executive_summary`, `translate_adapt`...).

    A mesma pergunta (`subject_type`, `subject_id`, `task`, `input_hash`) só é paga uma vez:
    `input_hash` resume a entrada e o `prompt_version`, então mudar o prompt gera resultado novo.
    """

    __tablename__ = "ai_results"
    __table_args__ = (
        UniqueConstraint(
            "subject_type", "subject_id", "task", "input_hash", name="ux_ai_results_subject"
        ),
    )

    id: Mapped[int] = pk_col()
    subject_type: Mapped[str] = mapped_column(Text, nullable=False)  # creative | product
    subject_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    task: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version: Mapped[str] = mapped_column(Text, nullable=False)
    input_hash: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    # ok | erro
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'ok'"))
    output: Mapped[dict | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 5), nullable=False, server_default=text("0")
    )
    created_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)


class CampaignResult(Base):
    """Resultado real de uma campanha lançada, para comparar com o previsto.

    `predicted` guarda nota, CPA máximo e cenário no momento do teste. CTR, CPC, CPA, conversão e
    lucro são calculados na leitura. `refunds` é a quantidade de pedidos reembolsados.
    """

    __tablename__ = "campaign_results"
    __table_args__ = (
        Index("ix_campaign_results_product", "product_id"),
        Index("ix_campaign_results_creative", "creative_id"),
    )

    id: Mapped[int] = pk_col()
    product_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("products.id", ondelete="SET NULL")
    )
    creative_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("creatives.id", ondelete="SET NULL")
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    started_on: Mapped[date | None] = mapped_column(Date)
    ended_on: Mapped[date | None] = mapped_column(Date)
    spend_brl: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, server_default=ZERO)
    impressions: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=ZERO)
    clicks: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=ZERO)
    conversions: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    revenue_brl: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, server_default=ZERO
    )
    refunds: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    predicted: Mapped[dict | None] = mapped_column(JSONB)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
