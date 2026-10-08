"""Base declarativa e atalhos de tipos usados pelos modelos."""

from __future__ import annotations

from sqlalchemy import TIMESTAMP, BigInteger, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, mapped_column


class Base(DeclarativeBase):
    pass


TSTZ = TIMESTAMP(timezone=True)
TEXT_ARRAY = ARRAY(Text)

# valores padrão no servidor (iguais ao DDL do plano-backend §5)
NOW = text("now()")
EMPTY_JSONB = text("'{}'::jsonb")
EMPTY_TEXT_ARRAY = text("'{}'::text[]")
TRUE = text("true")
FALSE = text("false")
ZERO = text("0")
ONE = text("1")


def pk_col():
    """Chave primária BIGSERIAL."""
    return mapped_column(BigInteger, primary_key=True, autoincrement=True)


__all__ = [
    "Base",
    "JSONB",
    "TEXT_ARRAY",
    "TSTZ",
    "NOW",
    "EMPTY_JSONB",
    "EMPTY_TEXT_ARRAY",
    "TRUE",
    "FALSE",
    "ZERO",
    "ONE",
    "pk_col",
]
