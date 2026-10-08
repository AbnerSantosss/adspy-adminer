"""initial

Revision ID: 0001
Revises: 
Create Date: 2026-10-04 03:47:30.079418
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Extensões usadas na busca de texto (trigram) e na normalização de acentos
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")

    op.create_table('collections',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    op.create_table('competitors',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('domain_rules',
    sa.Column('domain', sa.Text(), nullable=False),
    sa.Column('destination', sa.Text(), nullable=False),
    sa.PrimaryKeyConstraint('domain')
    )
    op.create_table('jobs',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('queue', sa.Text(), nullable=False),
    sa.Column('kind', sa.Text(), nullable=False),
    sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('dedupe_key', sa.Text(), nullable=True),
    sa.Column('status', sa.Text(), server_default=sa.text("'pending'"), nullable=False),
    sa.Column('priority', sa.Integer(), server_default=sa.text('100'), nullable=False),
    sa.Column('run_after', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('attempts', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('max_attempts', sa.Integer(), server_default=sa.text('3'), nullable=False),
    sa.Column('locked_at', sa.TIMESTAMP(timezone=True), nullable=True),
    sa.Column('last_error', sa.Text(), nullable=True),
    sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('finished_at', sa.TIMESTAMP(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_jobs_pick', 'jobs', ['queue', 'priority', 'run_after'], unique=False, postgresql_where=sa.text("status = 'pending'"))
    op.create_index('ux_jobs_dedupe', 'jobs', ['dedupe_key'], unique=True, postgresql_where=sa.text("status IN ('pending','running')"))
    op.create_table('keywords',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('term', sa.Text(), nullable=False),
    sa.Column('country', sa.Text(), nullable=False),
    sa.Column('language', sa.Text(), nullable=False),
    sa.Column('niche', sa.Text(), nullable=True),
    sa.Column('active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('interval_h', sa.Integer(), server_default=sa.text('24'), nullable=False),
    sa.Column('max_ads', sa.Integer(), server_default=sa.text('500'), nullable=False),
    sa.Column('next_run_at', sa.TIMESTAMP(timezone=True), nullable=True),
    sa.Column('last_run_at', sa.TIMESTAMP(timezone=True), nullable=True),
    sa.Column('ads_seen_total', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('ads_qualified_total', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('term', 'country')
    )
    op.create_table('landing_pages',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('url_key', sa.Text(), nullable=False),
    sa.Column('first_url', sa.Text(), nullable=False),
    sa.Column('final_url', sa.Text(), nullable=True),
    sa.Column('domain', sa.Text(), nullable=False),
    sa.Column('path_norm', sa.Text(), server_default=sa.text("'/'"), nullable=False),
    sa.Column('http_status', sa.Integer(), nullable=True),
    sa.Column('title', sa.Text(), nullable=True),
    sa.Column('price', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('currency', sa.Text(), nullable=True),
    sa.Column('checkout', sa.Text(), nullable=True),
    sa.Column('info_platform', sa.Text(), nullable=True),
    sa.Column('vsl_player', sa.Text(), nullable=True),
    sa.Column('store_platform', sa.Text(), nullable=True),
    sa.Column('pixels', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('text_excerpt', sa.Text(), nullable=True),
    sa.Column('screenshot_path', sa.Text(), nullable=True),
    sa.Column('cloaker_suspect', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('status', sa.Text(), server_default=sa.text("'pending'"), nullable=False),
    sa.Column('last_checked_at', sa.TIMESTAMP(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('url_key')
    )
    op.create_index('ix_lp_domain', 'landing_pages', ['domain'], unique=False)
    op.create_table('my_products',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('data', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('saved_filters',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('scope', sa.Text(), nullable=False),
    sa.Column('params', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('builtin', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('settings',
    sa.Column('key', sa.Text(), nullable=False),
    sa.Column('value', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.PrimaryKeyConstraint('key')
    )
    op.create_table('tech_signatures',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('category', sa.Text(), nullable=False),
    sa.Column('pattern', sa.Text(), nullable=False),
    sa.Column('match_in', sa.Text(), server_default=sa.text("'html'"), nullable=False),
    sa.Column('active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('pages',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('page_id', sa.Text(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.Column('profile_uri', sa.Text(), nullable=True),
    sa.Column('like_count', sa.Integer(), nullable=True),
    sa.Column('categories', postgresql.ARRAY(sa.Text()), nullable=True),
    sa.Column('picture_path', sa.Text(), nullable=True),
    sa.Column('home_country', sa.Text(), nullable=True),
    sa.Column('tracking', sa.Text(), server_default=sa.text("'none'"), nullable=False),
    sa.Column('competitor_id', sa.BigInteger(), nullable=True),
    sa.Column('collect_interval_h', sa.Integer(), server_default=sa.text('24'), nullable=False),
    sa.Column('next_collect_at', sa.TIMESTAMP(timezone=True), nullable=True),
    sa.Column('last_complete_collect_at', sa.TIMESTAMP(timezone=True), nullable=True),
    sa.Column('priority', sa.Numeric(precision=6, scale=2), server_default=sa.text('0'), nullable=False),
    sa.Column('first_seen_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['competitor_id'], ['competitors.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('page_id')
    )
    op.create_index('ix_pages_due', 'pages', ['next_collect_at'], unique=False, postgresql_where=sa.text("tracking <> 'none'"))
    op.create_table('products',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('product_key', sa.Text(), nullable=False),
    sa.Column('landing_page_id', sa.BigInteger(), nullable=True),
    sa.Column('domain', sa.Text(), nullable=False),
    sa.Column('title', sa.Text(), nullable=True),
    sa.Column('price', sa.Numeric(precision=12, scale=2), nullable=True),
    sa.Column('currency', sa.Text(), nullable=True),
    sa.Column('image_path', sa.Text(), nullable=True),
    sa.Column('niche', sa.Text(), nullable=True),
    sa.Column('countries', postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'::text[]"), nullable=False),
    sa.Column('active_creatives', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('active_ads', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('pages_count', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('temperature', sa.Numeric(precision=5, scale=2), server_default=sa.text('0'), nullable=False),
    sa.Column('confidence', sa.Text(), server_default=sa.text("'baixa'"), nullable=False),
    sa.Column('temp_breakdown', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('favorite', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('hidden', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('first_seen_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['landing_page_id'], ['landing_pages.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('product_key')
    )
    op.create_index('ix_products_hot', 'products', [sa.literal_column('temperature DESC')], unique=False, postgresql_where=sa.text('NOT hidden'))
    op.create_table('collect_runs',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('kind', sa.Text(), nullable=False),
    sa.Column('keyword_id', sa.BigInteger(), nullable=True),
    sa.Column('page_id', sa.BigInteger(), nullable=True),
    sa.Column('country', sa.Text(), nullable=False),
    sa.Column('started_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('finished_at', sa.TIMESTAMP(timezone=True), nullable=True),
    sa.Column('status', sa.Text(), server_default=sa.text("'running'"), nullable=False),
    sa.Column('complete', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('ads_seen', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('ads_new', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('ads_qualified', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('error', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['keyword_id'], ['keywords.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['page_id'], ['pages.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('creatives',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('creative_key', sa.Text(), nullable=False),
    sa.Column('page_id', sa.BigInteger(), nullable=False),
    sa.Column('product_id', sa.BigInteger(), nullable=True),
    sa.Column('landing_page_id', sa.BigInteger(), nullable=True),
    sa.Column('display_format', sa.Text(), nullable=False),
    sa.Column('body_text', sa.Text(), nullable=True),
    sa.Column('title', sa.Text(), nullable=True),
    sa.Column('link_description', sa.Text(), nullable=True),
    sa.Column('caption', sa.Text(), nullable=True),
    sa.Column('cta_text', sa.Text(), nullable=True),
    sa.Column('link_url', sa.Text(), nullable=True),
    sa.Column('destination', sa.Text(), nullable=False),
    sa.Column('qualified', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('countries', postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'::text[]"), nullable=False),
    sa.Column('platforms', postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'::text[]"), nullable=False),
    sa.Column('start_date', sa.Date(), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('inactive_since', sa.Date(), nullable=True),
    sa.Column('first_seen_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('last_seen_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('active_ads', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('peak_active_ads', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('media_phash', postgresql.BIT(length=64), nullable=True),
    sa.Column('media_cluster_id', sa.BigInteger(), nullable=True),
    sa.Column('replicas', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('score', sa.Numeric(precision=5, scale=2), server_default=sa.text('0'), nullable=False),
    sa.Column('score_breakdown', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('confidence', sa.Text(), server_default=sa.text("'baixa'"), nullable=False),
    sa.Column('badge', sa.Text(), server_default=sa.text("'teste'"), nullable=False),
    sa.Column('peak_badge', sa.Text(), server_default=sa.text("'teste'"), nullable=False),
    sa.Column('favorite', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('not_champion', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('media_status', sa.Text(), server_default=sa.text("'none'"), nullable=False),
    sa.Column('search_text', sa.Text(), sa.Computed("lower(coalesce(body_text,'') || ' ' || coalesce(title,'') || ' ' || coalesce(caption,''))", persisted=True), nullable=False),
    sa.ForeignKeyConstraint(['landing_page_id'], ['landing_pages.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['page_id'], ['pages.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('creative_key')
    )
    op.create_index('ix_creatives_badge', 'creatives', ['badge'], unique=False, postgresql_where=sa.text('qualified'))
    op.create_index('ix_creatives_cluster', 'creatives', ['media_cluster_id'], unique=False)
    op.create_index('ix_creatives_grid', 'creatives', ['qualified', 'is_active', sa.literal_column('score DESC')], unique=False)
    op.create_index('ix_creatives_page', 'creatives', ['page_id'], unique=False)
    op.create_index('ix_creatives_prod', 'creatives', ['product_id'], unique=False)
    op.create_index('ix_creatives_search', 'creatives', ['search_text'], unique=False, postgresql_using='gin', postgresql_ops={'search_text': 'gin_trgm_ops'})
    op.create_index('ix_creatives_start', 'creatives', ['start_date'], unique=False)
    op.create_table('page_daily_stats',
    sa.Column('page_id', sa.BigInteger(), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('active_creatives', sa.Integer(), nullable=False),
    sa.Column('active_ads', sa.Integer(), nullable=False),
    sa.Column('new_creatives', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('paused_creatives', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.ForeignKeyConstraint(['page_id'], ['pages.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('page_id', 'day')
    )
    op.create_table('product_daily_stats',
    sa.Column('product_id', sa.BigInteger(), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('active_creatives', sa.Integer(), nullable=False),
    sa.Column('active_ads', sa.Integer(), nullable=False),
    sa.Column('new_creatives', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('product_id', 'day')
    )
    op.create_table('ads',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('ad_archive_id', sa.Text(), nullable=False),
    sa.Column('creative_id', sa.BigInteger(), nullable=False),
    sa.Column('page_id', sa.BigInteger(), nullable=False),
    sa.Column('start_date', sa.Date(), nullable=True),
    sa.Column('end_date', sa.Date(), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('first_seen_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('last_seen_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('raw', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.ForeignKeyConstraint(['creative_id'], ['creatives.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['page_id'], ['pages.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('ad_archive_id')
    )
    op.create_index('ix_ads_creative', 'ads', ['creative_id'], unique=False)
    op.create_table('collection_items',
    sa.Column('collection_id', sa.BigInteger(), nullable=False),
    sa.Column('creative_id', sa.BigInteger(), nullable=False),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('added_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['collection_id'], ['collections.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['creative_id'], ['creatives.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('collection_id', 'creative_id')
    )
    op.create_table('creative_analyses',
    sa.Column('creative_id', sa.BigInteger(), nullable=False),
    sa.Column('transcript', sa.Text(), nullable=True),
    sa.Column('segments', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('language', sa.Text(), nullable=True),
    sa.Column('transcript_pt', sa.Text(), nullable=True),
    sa.Column('anatomy', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('model', sa.Text(), nullable=True),
    sa.Column('cost_usd', sa.Numeric(precision=10, scale=5), server_default=sa.text('0'), nullable=False),
    sa.Column('transcribed_at', sa.TIMESTAMP(timezone=True), nullable=True),
    sa.Column('analyzed_at', sa.TIMESTAMP(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['creative_id'], ['creatives.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('creative_id')
    )
    op.create_table('creative_snapshots',
    sa.Column('creative_id', sa.BigInteger(), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('active_ads', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['creative_id'], ['creatives.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('creative_id', 'day')
    )
    op.create_table('media_assets',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('creative_id', sa.BigInteger(), nullable=False),
    sa.Column('kind', sa.Text(), nullable=False),
    sa.Column('position', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('source_url', sa.Text(), nullable=True),
    sa.Column('path', sa.Text(), nullable=True),
    sa.Column('bytes', sa.BigInteger(), nullable=True),
    sa.Column('width', sa.Integer(), nullable=True),
    sa.Column('height', sa.Integer(), nullable=True),
    sa.Column('duration_s', sa.Numeric(precision=8, scale=2), nullable=True),
    sa.Column('time_s', sa.Numeric(precision=8, scale=2), nullable=True),
    sa.Column('status', sa.Text(), server_default=sa.text("'pending'"), nullable=False),
    sa.Column('downloaded_at', sa.TIMESTAMP(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['creative_id'], ['creatives.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('creative_id', 'kind', 'position')
    )
    op.create_table('modeling_briefs',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('creative_id', sa.BigInteger(), nullable=False),
    sa.Column('my_product', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('output_md', sa.Text(), nullable=False),
    sa.Column('model', sa.Text(), nullable=True),
    sa.Column('cost_usd', sa.Numeric(precision=10, scale=5), server_default=sa.text('0'), nullable=False),
    sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['creative_id'], ['creatives.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('pipeline_cards',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('product_id', sa.BigInteger(), nullable=True),
    sa.Column('creative_id', sa.BigInteger(), nullable=True),
    sa.Column('stage', sa.Text(), server_default=sa.text("'minerado'"), nullable=False),
    sa.Column('position', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('priority', sa.Text(), server_default=sa.text("'media'"), nullable=False),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['creative_id'], ['creatives.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('pipeline_cards')
    op.drop_table('modeling_briefs')
    op.drop_table('media_assets')
    op.drop_table('creative_snapshots')
    op.drop_table('creative_analyses')
    op.drop_table('collection_items')
    op.drop_index('ix_ads_creative', table_name='ads')
    op.drop_table('ads')
    op.drop_table('product_daily_stats')
    op.drop_table('page_daily_stats')
    op.drop_index('ix_creatives_start', table_name='creatives')
    op.drop_index('ix_creatives_search', table_name='creatives', postgresql_using='gin', postgresql_ops={'search_text': 'gin_trgm_ops'})
    op.drop_index('ix_creatives_prod', table_name='creatives')
    op.drop_index('ix_creatives_page', table_name='creatives')
    op.drop_index('ix_creatives_grid', table_name='creatives')
    op.drop_index('ix_creatives_cluster', table_name='creatives')
    op.drop_index('ix_creatives_badge', table_name='creatives', postgresql_where=sa.text('qualified'))
    op.drop_table('creatives')
    op.drop_table('collect_runs')
    op.drop_index('ix_products_hot', table_name='products', postgresql_where=sa.text('NOT hidden'))
    op.drop_table('products')
    op.drop_index('ix_pages_due', table_name='pages', postgresql_where=sa.text("tracking <> 'none'"))
    op.drop_table('pages')
    op.drop_table('tech_signatures')
    op.drop_table('settings')
    op.drop_table('saved_filters')
    op.drop_table('my_products')
    op.drop_index('ix_lp_domain', table_name='landing_pages')
    op.drop_table('landing_pages')
    op.drop_table('keywords')
    op.drop_index('ux_jobs_dedupe', table_name='jobs', postgresql_where=sa.text("status IN ('pending','running')"))
    op.drop_index('ix_jobs_pick', table_name='jobs', postgresql_where=sa.text("status = 'pending'"))
    op.drop_table('jobs')
    op.drop_table('domain_rules')
    op.drop_table('competitors')
    op.drop_table('collections')
    # As extensões ficam instaladas de propósito (outros esquemas podem usá-las)
