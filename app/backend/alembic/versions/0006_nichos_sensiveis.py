"""nichos sensíveis (plano v5 / N0)

Revision ID: 0006
Revises: 0005
Create Date: 2026-10-23 04:00:00

Tabelas novas:
- lexicon_terms: léxico único de nichos sensíveis, formatos, ganchos, ofertas, público, risco e
  funil, em vários idiomas. Único por (dimension, coalesce(niche,''), lang, term, kind);
- lexicon_suggestions: termos sugeridos pela mineração, pelas correções e pelos produtos;
- creative_sensitive: classificação de nicho sensível de cada criativo que pontuou (1:1);
- concept_markets: presença de cada conceito (ex.: `sal_azul`) por país.

Colunas novas:
- creatives: `sens_tracked` (índice parcial);
- keywords: `sens_niche`, `sens_key`, `source`, `exact_phrase`, `ads_sensitive_total`,
  `recent_yield`, `zero_runs`, `auto_paused_at`;
- pages: `sens_niches` (GIN), `sens_ads`, `sens_promoted_at`;
- products: `sens_niches` (GIN), `sens_primary`;
- landing_pages: `funnel_type`, `funnel_signals`, `sens_niches`.

O downgrade remove só o que esta migração criou; os dados que já existiam ficam intactos.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None

_FALSE = sa.text('false')
_TRUE = sa.text('true')
_ZERO = sa.text('0')
_NOW = sa.text('now()')
_EMPTY_ARRAY = sa.text("'{}'::text[]")
_EMPTY_JSONB = sa.text("'{}'::jsonb")
_ARRAYS_SENSIVEIS = (
    'niches', 'subniches', 'formats', 'ingredients', 'concepts', 'hooks', 'offer_flags',
    'audience', 'risk_flags',
)


def _array(nome: str) -> sa.Column:
    return sa.Column(
        nome, postgresql.ARRAY(sa.Text()), nullable=False, server_default=_EMPTY_ARRAY
    )


def _tstz(nome: str, *, agora: bool = False) -> sa.Column:
    if agora:
        return sa.Column(
            nome, sa.TIMESTAMP(timezone=True), nullable=False, server_default=_NOW
        )
    return sa.Column(nome, sa.TIMESTAMP(timezone=True), nullable=True)


def upgrade() -> None:
    # ------------------------------------------------------------ lexicon_terms
    op.create_table(
        'lexicon_terms',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('concept', sa.Text(), nullable=True),
        sa.Column('dimension', sa.Text(), nullable=False),
        sa.Column('niche', sa.Text(), nullable=True),
        sa.Column('key', sa.Text(), nullable=True),
        sa.Column('lang', sa.Text(), nullable=False),
        sa.Column('term', sa.Text(), nullable=False),
        sa.Column('display', sa.Text(), nullable=False),
        sa.Column('kind', sa.Text(), nullable=False),
        sa.Column('weight', sa.REAL(), nullable=False),
        sa.Column('is_prefix', sa.Boolean(), nullable=False, server_default=_FALSE),
        sa.Column('short_guard', sa.Boolean(), nullable=False, server_default=_FALSE),
        sa.Column('collect', sa.Boolean(), nullable=False, server_default=_FALSE),
        sa.Column('exact_phrase', sa.Boolean(), nullable=False, server_default=_FALSE),
        sa.Column('verified', sa.Boolean(), nullable=False, server_default=_TRUE),
        sa.Column('source', sa.Text(), nullable=False, server_default=sa.text("'semente'")),
        sa.Column('active', sa.Boolean(), nullable=False, server_default=_TRUE),
        sa.Column('hits_7d', sa.Integer(), nullable=False, server_default=_ZERO),
        _tstz('last_hit_at'),
        _tstz('created_at', agora=True),
        _tstz('updated_at', agora=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ux_lexicon_terms_expr', 'lexicon_terms',
        ['dimension', sa.text("coalesce(niche, '')"), 'lang', 'term', 'kind'], unique=True,
    )
    op.create_index('ix_lexicon_terms_niche_key', 'lexicon_terms', ['niche', 'key'])
    op.create_index('ix_lexicon_terms_concept', 'lexicon_terms', ['concept'])
    op.create_index('ix_lexicon_terms_active', 'lexicon_terms', ['active'])

    # ------------------------------------------------------------ lexicon_suggestions
    op.create_table(
        'lexicon_suggestions',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('term', sa.Text(), nullable=False),
        sa.Column('display', sa.Text(), nullable=True),
        sa.Column('lang', sa.Text(), nullable=False, server_default=sa.text("'*'")),
        sa.Column('niche_guess', sa.Text(), nullable=True),
        sa.Column('key_guess', sa.Text(), nullable=True),
        sa.Column('kind_guess', sa.Text(), nullable=False, server_default=sa.text("'medio'")),
        sa.Column('support', sa.Integer(), nullable=False, server_default=_ZERO),
        sa.Column('pages', sa.Integer(), nullable=False, server_default=_ZERO),
        sa.Column('lift', sa.REAL(), nullable=True),
        _array('countries'),
        sa.Column(
            'examples', postgresql.ARRAY(sa.BigInteger()), nullable=False,
            server_default=sa.text("'{}'::bigint[]"),
        ),
        sa.Column('origin', sa.Text(), nullable=False),
        sa.Column('status', sa.Text(), nullable=False, server_default=sa.text("'pendente'")),
        _tstz('created_at', agora=True),
        _tstz('decided_at'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('term', 'lang', 'kind_guess', name='ux_lexicon_suggestions_term'),
    )
    op.create_index('ix_lexicon_suggestions_status', 'lexicon_suggestions', ['status'])

    # ------------------------------------------------------------ creative_sensitive
    op.create_table(
        'creative_sensitive',
        sa.Column('creative_id', sa.BigInteger(), nullable=False),
        _array('niches'),
        _array('subniches'),
        sa.Column('primary_niche', sa.Text(), nullable=True),
        sa.Column('primary_subniche', sa.Text(), nullable=True),
        sa.Column('score', sa.REAL(), nullable=False, server_default=_ZERO),
        sa.Column(
            'scores', postgresql.JSONB(astext_type=sa.Text()), nullable=False,
            server_default=_EMPTY_JSONB,
        ),
        sa.Column('status', sa.Text(), nullable=False, server_default=sa.text("'fora'")),
        sa.Column('funnel_type', sa.Text(), nullable=True),
        _array('formats'),
        _array('ingredients'),
        _array('concepts'),
        _array('hooks'),
        _array('offer_flags'),
        _array('audience'),
        _array('risk_flags'),
        sa.Column('reg_risk', sa.Text(), nullable=True),
        sa.Column('do_not_model', sa.Boolean(), nullable=False, server_default=_FALSE),
        sa.Column('obfuscated', sa.Boolean(), nullable=False, server_default=_FALSE),
        sa.Column(
            'matched', postgresql.JSONB(astext_type=sa.Text()), nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column('method', sa.Text(), nullable=False, server_default=sa.text("'regra'")),
        sa.Column('lexicon_version', sa.Integer(), nullable=False, server_default=_ZERO),
        sa.Column('ocr_text', sa.Text(), nullable=True),
        _tstz('ocr_at'),
        sa.Column('user_verdict', sa.Text(), nullable=True),
        _tstz('classified_at', agora=True),
        sa.ForeignKeyConstraint(['creative_id'], ['creatives.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('creative_id'),
    )
    for coluna in _ARRAYS_SENSIVEIS:
        op.create_index(
            f'ix_cs_{coluna}', 'creative_sensitive', [coluna], postgresql_using='gin'
        )
    op.create_index('ix_cs_primary_niche', 'creative_sensitive', ['primary_niche'])
    op.create_index('ix_cs_funnel_type', 'creative_sensitive', ['funnel_type'])
    op.create_index('ix_cs_status', 'creative_sensitive', ['status'])
    op.create_index('ix_cs_score', 'creative_sensitive', [sa.text('score DESC')])

    # ------------------------------------------------------------ concept_markets
    op.create_table(
        'concept_markets',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('concept', sa.Text(), nullable=False),
        sa.Column('niche', sa.Text(), nullable=True),
        sa.Column('country', sa.Text(), nullable=False),
        sa.Column('ads_active', sa.Integer(), nullable=False, server_default=_ZERO),
        sa.Column('creatives', sa.Integer(), nullable=False, server_default=_ZERO),
        sa.Column('pages', sa.Integer(), nullable=False, server_default=_ZERO),
        sa.Column('first_seen', sa.Date(), nullable=True),
        sa.Column('last_seen', sa.Date(), nullable=True),
        _tstz('updated_at', agora=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('concept', 'country', name='ux_concept_markets'),
    )
    op.create_index('ix_concept_markets_niche', 'concept_markets', ['niche'])

    # ------------------------------------------------------------ creatives
    op.add_column(
        'creatives',
        sa.Column('sens_tracked', sa.Boolean(), nullable=False, server_default=_FALSE),
    )
    op.create_index(
        'ix_creatives_sens_tracked', 'creatives', ['sens_tracked'],
        postgresql_where=sa.text('sens_tracked'),
    )

    # ------------------------------------------------------------ keywords
    op.add_column('keywords', sa.Column('sens_niche', sa.Text(), nullable=True))
    op.add_column('keywords', sa.Column('sens_key', sa.Text(), nullable=True))
    op.add_column(
        'keywords',
        sa.Column('source', sa.Text(), nullable=False, server_default=sa.text("'manual'")),
    )
    op.add_column(
        'keywords',
        sa.Column('exact_phrase', sa.Boolean(), nullable=False, server_default=_FALSE),
    )
    op.add_column(
        'keywords',
        sa.Column('ads_sensitive_total', sa.Integer(), nullable=False, server_default=_ZERO),
    )
    op.add_column('keywords', sa.Column('recent_yield', sa.REAL(), nullable=True))
    op.add_column(
        'keywords', sa.Column('zero_runs', sa.Integer(), nullable=False, server_default=_ZERO)
    )
    op.add_column('keywords', _tstz('auto_paused_at'))

    # ------------------------------------------------------------ pages
    op.add_column('pages', _array('sens_niches'))
    op.add_column(
        'pages', sa.Column('sens_ads', sa.Integer(), nullable=False, server_default=_ZERO)
    )
    op.add_column('pages', _tstz('sens_promoted_at'))
    op.create_index('ix_pages_sens_niches', 'pages', ['sens_niches'], postgresql_using='gin')

    # ------------------------------------------------------------ products
    op.add_column('products', _array('sens_niches'))
    op.add_column('products', sa.Column('sens_primary', sa.Text(), nullable=True))
    op.create_index(
        'ix_products_sens_niches', 'products', ['sens_niches'], postgresql_using='gin'
    )

    # ------------------------------------------------------------ landing_pages
    op.add_column('landing_pages', sa.Column('funnel_type', sa.Text(), nullable=True))
    op.add_column(
        'landing_pages',
        sa.Column('funnel_signals', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column('landing_pages', _array('sens_niches'))


def downgrade() -> None:
    for coluna in ('sens_niches', 'funnel_signals', 'funnel_type'):
        op.drop_column('landing_pages', coluna)

    op.drop_index('ix_products_sens_niches', table_name='products')
    for coluna in ('sens_primary', 'sens_niches'):
        op.drop_column('products', coluna)

    op.drop_index('ix_pages_sens_niches', table_name='pages')
    for coluna in ('sens_promoted_at', 'sens_ads', 'sens_niches'):
        op.drop_column('pages', coluna)

    for coluna in (
        'auto_paused_at', 'zero_runs', 'recent_yield', 'ads_sensitive_total', 'exact_phrase',
        'source', 'sens_key', 'sens_niche',
    ):
        op.drop_column('keywords', coluna)

    op.drop_index('ix_creatives_sens_tracked', table_name='creatives')
    op.drop_column('creatives', 'sens_tracked')

    op.drop_index('ix_concept_markets_niche', table_name='concept_markets')
    op.drop_table('concept_markets')

    for indice in ('ix_cs_score', 'ix_cs_status', 'ix_cs_funnel_type', 'ix_cs_primary_niche'):
        op.drop_index(indice, table_name='creative_sensitive')
    for coluna in _ARRAYS_SENSIVEIS:
        op.drop_index(f'ix_cs_{coluna}', table_name='creative_sensitive')
    op.drop_table('creative_sensitive')

    op.drop_index('ix_lexicon_suggestions_status', table_name='lexicon_suggestions')
    op.drop_table('lexicon_suggestions')

    for indice in (
        'ix_lexicon_terms_active', 'ix_lexicon_terms_concept', 'ix_lexicon_terms_niche_key',
        'ux_lexicon_terms_expr',
    ):
        op.drop_index(indice, table_name='lexicon_terms')
    op.drop_table('lexicon_terms')
