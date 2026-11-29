"""Prova de loja (plano v6, E5, migração 0008): catálogo Shopify e posição na lista Tranco.

É sinal, não número de vendas: produto novo, preço que mudou e variação que esgotou e voltou
mostram uma loja viva; aparecer na lista Tranco mostra tráfego acima do comum.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, Date, Index, Integer, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from adspy.models.base import EMPTY_JSONB, FALSE, Base, pk_col


class StoreCatalogItem(Base):
    """Um produto do catálogo público (`/products.json`) de uma loja Shopify."""

    __tablename__ = "store_catalog_items"
    __table_args__ = (UniqueConstraint("domain", "handle", name="ux_store_catalog_item"),)

    id: Mapped[int] = pk_col()
    domain: Mapped[str] = mapped_column(Text, nullable=False)
    handle: Mapped[str] = mapped_column(Text, nullable=False)
    shopify_id: Mapped[int | None] = mapped_column(BigInteger)
    title: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    prev_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    available: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    # {id da variação: tem estoque?}
    variants: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=EMPTY_JSONB)
    published_at: Mapped[date | None] = mapped_column(Date)  # data que a loja informa
    first_seen: Mapped[date] = mapped_column(Date, nullable=False)
    last_seen: Mapped[date] = mapped_column(Date, nullable=False)
    # visto já na primeira foto da loja: não conta como "novo"
    baseline: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    price_changed_at: Mapped[date | None] = mapped_column(Date)
    restocked_at: Mapped[date | None] = mapped_column(Date)
    sold_out_at: Mapped[date | None] = mapped_column(Date)


class StoreSnapshot(Base):
    """Foto diária de um domínio: posição Tranco e resumo do catálogo (se for Shopify).

    A linha só existe quando há algo a guardar: o domínio está na lista Tranco do dia ou o
    catálogo foi lido. O dia em que a lista foi conferida fica em `settings` (`tranco_last_day`),
    então domínio sem linha nesse dia está fora da lista.
    """

    __tablename__ = "store_snapshots"
    __table_args__ = (
        UniqueConstraint("domain", "day", name="ux_store_snapshot_day"),
        Index("ix_store_snapshots_day", "day"),
    )

    id: Mapped[int] = pk_col()
    domain: Mapped[str] = mapped_column(Text, nullable=False)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    tranco_rank: Mapped[int | None] = mapped_column(Integer)  # None = fora da lista
    catalog_ok: Mapped[bool | None] = mapped_column(Boolean)  # None = catálogo não lido no dia
    catalog_error: Mapped[str | None] = mapped_column(Text)
    products_count: Mapped[int | None] = mapped_column(Integer)
    catalog_truncated: Mapped[bool | None] = mapped_column(Boolean)
    new_count: Mapped[int | None] = mapped_column(Integer)
    price_changes: Mapped[int | None] = mapped_column(Integer)
    restocks: Mapped[int | None] = mapped_column(Integer)
    sold_outs: Mapped[int | None] = mapped_column(Integer)
