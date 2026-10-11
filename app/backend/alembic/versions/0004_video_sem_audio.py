"""vídeo sem áudio na transcrição

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-11 09:30:00

Coluna nova:
- creative_analyses.no_audio: o vídeo não tem faixa de áudio (anúncio mudo, só texto na tela).
  A transcrição fica vazia de propósito e a tarefa termina com sucesso em vez de falhar.
"""
from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'creative_analyses',
        sa.Column('no_audio', sa.Boolean(), nullable=False, server_default=sa.text('false')),
    )


def downgrade() -> None:
    op.drop_column('creative_analyses', 'no_audio')
