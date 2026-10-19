"""inteligência de oportunidades (plano v4 / T0)

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-18 19:00:00

Colunas novas:
- creatives: categoria detectada (`category`, `category_score`, `category_source` regra|ia|manual)
  e ruído (`is_noise`, `noise_reason`: catálogo `{{product.`, serviço local, imóveis...);
- products: categoria e etiquetas de nicho (`category`, `niche_tags`), Opportunity Score
  (`opportunity`, `opp_breakdown`, `opp_confidence`, `opp_scored_at`, `evidence_level`), sinais
  (`br_fit`, `saturation`, `reg_risk` baixo|medio|alto), ruído (`is_noise`, `noise_reason`) e
  precificação (`price_brl`, `pricing_input` com os custos informados pelo usuário, `pricing`
  com o último cálculo).

Índices novos: `creatives.category`, `creatives.landing_page_id`, `products.category`,
`products.landing_page_id`, `products.opportunity DESC NULLS LAST` e GIN em `products.niche_tags`.

Tabelas novas:
- ai_results: resultado de cada tarefa de IA (veredito, resumo, tradução), guardado por
  `input_hash` + `prompt_version` para não pagar duas vezes pela mesma pergunta;
- campaign_results: resultado real de uma campanha lançada (previsto × real). CTR, CPC, CPA,
  conversão e lucro são calculados na leitura, não gravados.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

_FALSE = sa.text('false')
_ZERO = sa.text('0')


def upgrade() -> None:
    # ------------------------------------------------------------ creatives
    op.add_column('creatives', sa.Column('category', sa.Text(), nullable=True))
    op.add_column('creatives', sa.Column('category_score', sa.REAL(), nullable=True))
    op.add_column('creatives', sa.Column('category_source', sa.Text(), nullable=True))
    op.add_column(
        'creatives', sa.Column('is_noise', sa.Boolean(), nullable=False, server_default=_FALSE)
    )
    op.add_column('creatives', sa.Column('noise_reason', sa.Text(), nullable=True))
    op.create_index('ix_creatives_category', 'creatives', ['category'])
    op.create_index('ix_creatives_landing', 'creatives', ['landing_page_id'])

    # ------------------------------------------------------------ products
    op.add_column('products', sa.Column('category', sa.Text(), nullable=True))
    op.add_column(
        'products',
        sa.Column(
            'niche_tags', postgresql.ARRAY(sa.Text()), nullable=False,
            server_default=sa.text("'{}'::text[]"),
        ),
    )
    op.add_column('products', sa.Column('opportunity', sa.REAL(), nullable=True))
    op.add_column(
        'products',
        sa.Column('opp_breakdown', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column('products', sa.Column('opp_confidence', sa.REAL(), nullable=True))
    op.add_column(
        'products', sa.Column('opp_scored_at', sa.TIMESTAMP(timezone=True), nullable=True)
    )
    op.add_column('products', sa.Column('evidence_level', sa.Text(), nullable=True))
    op.add_column('products', sa.Column('br_fit', sa.REAL(), nullable=True))
    op.add_column('products', sa.Column('saturation', sa.REAL(), nullable=True))
    op.add_column('products', sa.Column('reg_risk', sa.Text(), nullable=True))
    op.add_column(
        'products', sa.Column('is_noise', sa.Boolean(), nullable=False, server_default=_FALSE)
    )
    op.add_column('products', sa.Column('noise_reason', sa.Text(), nullable=True))
    op.add_column('products', sa.Column('price_brl', sa.Numeric(12, 2), nullable=True))
    op.add_column(
        'products',
        sa.Column(
            'pricing_input', postgresql.JSONB(astext_type=sa.Text()), nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        'products', sa.Column('pricing', postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )
    op.create_index('ix_products_category', 'products', ['category'])
    op.create_index('ix_products_landing', 'products', ['landing_page_id'])
    op.create_index(
        'ix_products_opportunity', 'products', [sa.text('opportunity DESC NULLS LAST')]
    )
    op.create_index(
        'ix_products_niche_tags', 'products', ['niche_tags'], postgresql_using='gin'
    )

    # ------------------------------------------------------------ ai_results
    op.create_table(
        'ai_results',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('subject_type', sa.Text(), nullable=False),  # creative | product
        sa.Column('subject_id', sa.BigInteger(), nullable=False),
        sa.Column('task', sa.Text(), nullable=False),
        sa.Column('prompt_version', sa.Text(), nullable=False),
        sa.Column('input_hash', sa.Text(), nullable=False),
        sa.Column('provider', sa.Text(), nullable=True),
        sa.Column('model', sa.Text(), nullable=True),
        sa.Column('status', sa.Text(), nullable=False, server_default=sa.text("'ok'")),
        sa.Column('output', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('cost_usd', sa.Numeric(10, 5), nullable=False, server_default=_ZERO),
        sa.Column(
            'created_at', sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.text('now()'),
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'subject_type', 'subject_id', 'task', 'input_hash', name='ux_ai_results_subject'
        ),
    )

    # ------------------------------------------------------------ campaign_results
    op.create_table(
        'campaign_results',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('product_id', sa.BigInteger(), nullable=True),
        sa.Column('creative_id', sa.BigInteger(), nullable=True),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('started_on', sa.Date(), nullable=True),
        sa.Column('ended_on', sa.Date(), nullable=True),
        sa.Column('spend_brl', sa.Numeric(12, 2), nullable=False, server_default=_ZERO),
        sa.Column('impressions', sa.BigInteger(), nullable=False, server_default=_ZERO),
        sa.Column('clicks', sa.BigInteger(), nullable=False, server_default=_ZERO),
        sa.Column('conversions', sa.Integer(), nullable=False, server_default=_ZERO),
        sa.Column('revenue_brl', sa.Numeric(12, 2), nullable=False, server_default=_ZERO),
        sa.Column('refunds', sa.Integer(), nullable=False, server_default=_ZERO),
        sa.Column('predicted', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column(
            'created_at', sa.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.text('now()'),
        ),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['creative_id'], ['creatives.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_campaign_results_product', 'campaign_results', ['product_id'])
    op.create_index('ix_campaign_results_creative', 'campaign_results', ['creative_id'])


def downgrade() -> None:
    op.drop_index('ix_campaign_results_creative', table_name='campaign_results')
    op.drop_index('ix_campaign_results_product', table_name='campaign_results')
    op.drop_table('campaign_results')
    op.drop_table('ai_results')

    for indice in (
        'ix_products_niche_tags', 'ix_products_opportunity', 'ix_products_landing',
        'ix_products_category',
    ):
        op.drop_index(indice, table_name='products')
    for coluna in (
        'pricing', 'pricing_input', 'price_brl', 'noise_reason', 'is_noise', 'reg_risk',
        'saturation', 'br_fit', 'evidence_level', 'opp_scored_at', 'opp_confidence',
        'opp_breakdown', 'opportunity', 'niche_tags', 'category',
    ):
        op.drop_column('products', coluna)

    op.drop_index('ix_creatives_landing', table_name='creatives')
    op.drop_index('ix_creatives_category', table_name='creatives')
    for coluna in ('noise_reason', 'is_noise', 'category_source', 'category_score', 'category'):
        op.drop_column('creatives', coluna)
