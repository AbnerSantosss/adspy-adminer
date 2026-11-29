"""Transcrição, análise, roteiros, meus produtos, coleções e esteira."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    ForeignKey,
    Integer,
    Numeric,
    PrimaryKeyConstraint,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from adspy.models.base import NOW, TSTZ, ZERO, Base, pk_col


class CreativeAnalysis(Base):
    __tablename__ = "creative_analyses"

    creative_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("creatives.id", ondelete="CASCADE"), primary_key=True
    )
    transcript: Mapped[str | None] = mapped_column(Text)
    segments: Mapped[list | None] = mapped_column(JSONB)
    language: Mapped[str | None] = mapped_column(Text)
    transcript_pt: Mapped[str | None] = mapped_column(Text)
    # vídeo sem faixa de áudio (anúncio mudo): transcrição gravada vazia de propósito
    no_audio: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    anatomy: Mapped[dict | None] = mapped_column(JSONB)
    model: Mapped[str | None] = mapped_column(Text)
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 5), nullable=False, server_default=text("0")
    )
    transcribed_at: Mapped[datetime | None] = mapped_column(TSTZ)
    analyzed_at: Mapped[datetime | None] = mapped_column(TSTZ)


class ModelingBrief(Base):
    __tablename__ = "modeling_briefs"

    id: Mapped[int] = pk_col()
    creative_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("creatives.id", ondelete="CASCADE"), nullable=False
    )
    my_product: Mapped[dict] = mapped_column(JSONB, nullable=False)
    # "gravar" (cenas para gravar) ou "ia" (kit de vídeo com IA): plano v6, E1
    mode: Mapped[str] = mapped_column(
        Text, nullable=False, default="gravar", server_default=text("'gravar'")
    )
    output_md: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str | None] = mapped_column(Text)
    cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 5), nullable=False, server_default=text("0")
    )
    created_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)


class MyProduct(Base):
    __tablename__ = "my_products"

    id: Mapped[int] = pk_col()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    data: Mapped[dict] = mapped_column(JSONB, nullable=False)


class Collection(Base):
    __tablename__ = "collections"

    id: Mapped[int] = pk_col()
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)


class CollectionItem(Base):
    __tablename__ = "collection_items"
    __table_args__ = (PrimaryKeyConstraint("collection_id", "creative_id"),)

    collection_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("collections.id", ondelete="CASCADE"), nullable=False
    )
    creative_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("creatives.id", ondelete="CASCADE"), nullable=False
    )
    note: Mapped[str | None] = mapped_column(Text)
    added_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)


class PipelineCard(Base):
    __tablename__ = "pipeline_cards"

    id: Mapped[int] = pk_col()
    product_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("products.id", ondelete="CASCADE")
    )
    creative_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("creatives.id", ondelete="SET NULL")
    )
    stage: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'minerado'"))
    position: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    priority: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'media'"))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
