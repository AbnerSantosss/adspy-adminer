"""produto semelhante no Brasil (Shopee / Mercado Livre)

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-08 05:00:00

Coluna nova:
- products.brazil_match: o produto parecido que o usuário escolheu à mão para modelar
  (link, título, preço em reais, observação e quando foi salvo), em JSON. Vazio = nenhum.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'products',
        sa.Column('brazil_match', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('products', 'brazil_match')
