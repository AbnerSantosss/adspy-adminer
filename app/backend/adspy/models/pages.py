"""Concorrentes, páginas anunciantes, palavras-chave e execuções de coleta."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from adspy.models.base import (
    FALSE,
    NOW,
    TEXT_ARRAY,
    TRUE,
    TSTZ,
    ZERO,
    Base,
    pk_col,
)


class Competitor(Base):
    __tablename__ = "competitors"

    id: Mapped[int] = pk_col()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)


class Page(Base):
    __tablename__ = "pages"
    __table_args__ = (
        Index("ix_pages_due", "next_collect_at", postgresql_where=text("tracking <> 'none'")),
    )

    id: Mapped[int] = pk_col()
    page_id: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    profile_uri: Mapped[str | None] = mapped_column(Text)
    like_count: Mapped[int | None] = mapped_column(Integer)
    categories: Mapped[list[str] | None] = mapped_column(TEXT_ARRAY)
    picture_path: Mapped[str | None] = mapped_column(Text)
    home_country: Mapped[str | None] = mapped_column(Text)
    tracking: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'none'"))
    competitor_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("competitors.id", ondelete="SET NULL")
    )
    collect_interval_h: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("24")
    )
    next_collect_at: Mapped[datetime | None] = mapped_column(TSTZ)
    last_complete_collect_at: Mapped[datetime | None] = mapped_column(TSTZ)
    priority: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, server_default=text("0")
    )
    first_seen_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)


class Keyword(Base):
    __tablename__ = "keywords"
    __table_args__ = (UniqueConstraint("term", "country"),)

    id: Mapped[int] = pk_col()
    term: Mapped[str] = mapped_column(Text, nullable=False)
    country: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(Text, nullable=False)
    niche: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)
    interval_h: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("24"))
    max_ads: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("500"))
    next_run_at: Mapped[datetime | None] = mapped_column(TSTZ)
    last_run_at: Mapped[datetime | None] = mapped_column(TSTZ)
    ads_seen_total: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    ads_qualified_total: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)


class CollectRun(Base):
    __tablename__ = "collect_runs"

    id: Mapped[int] = pk_col()
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    keyword_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("keywords.id", ondelete="SET NULL")
    )
    page_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("pages.id", ondelete="SET NULL")
    )
    country: Mapped[str] = mapped_column(Text, nullable=False)
    started_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    finished_at: Mapped[datetime | None] = mapped_column(TSTZ)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'running'"))
    complete: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    ads_seen: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    ads_new: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    ads_qualified: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    error: Mapped[str | None] = mapped_column(Text)
