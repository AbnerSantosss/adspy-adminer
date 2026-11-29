"""produtos digitais (plano v7): classificação de oferta digital por criativo

`creative_digital`: 1:1 com o criativo, só para quem pontuou. Diz se o anúncio vende um produto
digital ou se o ângulo dele dá para virar ebook.

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-29 14:00:00
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'creative_digital',
        sa.Column('creative_id', sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(['creative_id'], ['creatives.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('creative_id'),
        sa.Column('origin', sa.Text(), nullable=False),
        sa.Column('format', sa.Text(), nullable=False),
        sa.Column('score', sa.REAL(), nullable=False, server_default=sa.text('0')),
        sa.Column('ebook_score', sa.REAL(), nullable=False, server_default=sa.text('0')),
        sa.Column('lang', sa.Text()),
        sa.Column('platform', sa.Text()),
        sa.Column('price', sa.Numeric(12, 2)),
        sa.Column('currency', sa.Text()),
        sa.Column('signals', postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'[]'::jsonb")),
        sa.Column('version', sa.Integer(), nullable=False, server_default=sa.text('1')),
        sa.Column('classified_at', sa.TIMESTAMP(timezone=True), nullable=False,
                  server_default=sa.text('now()')),
    )
    op.create_index('ix_creative_digital_origin', 'creative_digital', ['origin'])
    op.create_index('ix_creative_digital_format', 'creative_digital', ['format'])
    op.create_index('ix_creative_digital_ebook', 'creative_digital', ['ebook_score'])


def downgrade() -> None:
    op.drop_index('ix_creative_digital_ebook', table_name='creative_digital')
    op.drop_index('ix_creative_digital_format', table_name='creative_digital')
    op.drop_index('ix_creative_digital_origin', table_name='creative_digital')
    op.drop_table('creative_digital')
