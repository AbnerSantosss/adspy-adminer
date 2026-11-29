"""prova de loja (plano v6, E5): catálogo Shopify diário e posição na lista Tranco

`store_catalog_items`: um produto do `/products.json` de cada loja Shopify, com as datas de
quando apareceu, mudou de preço, esgotou e voltou ao estoque.
`store_snapshots`: foto diária por domínio (posição Tranco e resumo do catálogo).

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-23 18:00:00
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'store_catalog_items',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.Column('domain', sa.Text(), nullable=False),
        sa.Column('handle', sa.Text(), nullable=False),
        sa.Column('shopify_id', sa.BigInteger()),
        sa.Column('title', sa.Text()),
        sa.Column('price', sa.Numeric(12, 2)),
        sa.Column('prev_price', sa.Numeric(12, 2)),
        sa.Column('available', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('variants', postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'{}'::jsonb")),
        sa.Column('published_at', sa.Date()),
        sa.Column('first_seen', sa.Date(), nullable=False),
        sa.Column('last_seen', sa.Date(), nullable=False),
        sa.Column('baseline', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('price_changed_at', sa.Date()),
        sa.Column('restocked_at', sa.Date()),
        sa.Column('sold_out_at', sa.Date()),
        sa.UniqueConstraint('domain', 'handle', name='ux_store_catalog_item'),
    )
    op.create_table(
        'store_snapshots',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.Column('domain', sa.Text(), nullable=False),
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('tranco_rank', sa.Integer()),
        sa.Column('catalog_ok', sa.Boolean()),
        sa.Column('catalog_error', sa.Text()),
        sa.Column('products_count', sa.Integer()),
        sa.Column('catalog_truncated', sa.Boolean()),
        sa.Column('new_count', sa.Integer()),
        sa.Column('price_changes', sa.Integer()),
        sa.Column('restocks', sa.Integer()),
        sa.Column('sold_outs', sa.Integer()),
        sa.UniqueConstraint('domain', 'day', name='ux_store_snapshot_day'),
    )
    op.create_index('ix_store_snapshots_day', 'store_snapshots', ['day'])


def downgrade() -> None:
    op.drop_index('ix_store_snapshots_day', table_name='store_snapshots')
    op.drop_table('store_snapshots')
    op.drop_table('store_catalog_items')
