"""Assinaturas, regras de domínio, filtros salvos, fila de tarefas e configurações."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, Index, Integer, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from adspy.models.base import EMPTY_JSONB, FALSE, NOW, TRUE, TSTZ, ZERO, Base, pk_col


class TechSignature(Base):
    __tablename__ = "tech_signatures"

    id: Mapped[int] = pk_col()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    pattern: Mapped[str] = mapped_column(Text, nullable=False)
    match_in: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'html'"))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)


class DomainRule(Base):
    __tablename__ = "domain_rules"

    domain: Mapped[str] = mapped_column(Text, primary_key=True)
    destination: Mapped[str] = mapped_column(Text, nullable=False)


class SavedFilter(Base):
    __tablename__ = "saved_filters"

    id: Mapped[int] = pk_col()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    scope: Mapped[str] = mapped_column(Text, nullable=False)
    params: Mapped[dict] = mapped_column(JSONB, nullable=False)
    builtin: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        Index(
            "ix_jobs_pick",
            "queue",
            "priority",
            "run_after",
            postgresql_where=text("status = 'pending'"),
        ),
        Index(
            "ux_jobs_dedupe",
            "dedupe_key",
            unique=True,
            postgresql_where=text("status IN ('pending','running')"),
        ),
    )

    id: Mapped[int] = pk_col()
    queue: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=EMPTY_JSONB)
    dedupe_key: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pending'"))
    priority: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("100"))
    run_after: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("3"))
    locked_at: Mapped[datetime | None] = mapped_column(TSTZ)
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    finished_at: Mapped[datetime | None] = mapped_column(TSTZ)


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[object] = mapped_column(JSONB, nullable=False)
