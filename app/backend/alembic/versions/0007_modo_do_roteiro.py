"""modo do roteiro modelado (plano v6, E1): gravar ou gerar com IA

`modeling_briefs.mode`: "gravar" (a quinta seção do roteiro é "Cenas para gravar") ou "ia"
(a quinta seção é "Kit de vídeo com IA", só prompts). Os roteiros que já existem ficam "gravar".

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-23 04:30:00
"""

from alembic import op
import sqlalchemy as sa

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'modeling_briefs',
        sa.Column('mode', sa.Text(), nullable=False, server_default=sa.text("'gravar'")),
    )


def downgrade() -> None:
    op.drop_column('modeling_briefs', 'mode')
