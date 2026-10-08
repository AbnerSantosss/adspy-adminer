"""mercados, em alta e alcance (plano v3 / F6)

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-07 04:30:00

Colunas novas:
- creatives: crescimento real (7 dias e 72 h), idioma, faixa de impressões agregada;
- ads: faixa de impressões, tempo ativo, alcance estimado, países de entrega e alcance na Europa;
- landing_pages: último erro de leitura e observação do preço ("catálogo").

Correções de dados (uma vez só):
- criativos e produtos sem país (coleta de página em `country=ALL`) recebem o país da página
  ou o marcador `GLOBAL`;
- palavras-chave dos EUA e do México, que nasceram desligadas, passam a ficar ativas.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('creatives', sa.Column('growth_7d_pct', sa.Numeric(9, 1), nullable=True))
    op.add_column('creatives', sa.Column('growth_72h_delta', sa.Integer(), nullable=True))
    op.add_column('creatives', sa.Column('language', sa.Text(), nullable=True))
    op.add_column('creatives', sa.Column('impressions_index', sa.Integer(), nullable=True))
    op.add_column('creatives', sa.Column('impressions_text', sa.Text(), nullable=True))
    op.create_index(
        'ix_creatives_growth', 'creatives', [sa.text('growth_7d_pct DESC NULLS LAST')],
        postgresql_where=sa.text('qualified AND is_active'),
    )

    op.add_column('ads', sa.Column('impressions_text', sa.Text(), nullable=True))
    op.add_column('ads', sa.Column('impressions_index', sa.Integer(), nullable=True))
    op.add_column('ads', sa.Column('total_active_time_s', sa.BigInteger(), nullable=True))
    op.add_column('ads', sa.Column('reach_estimate_text', sa.Text(), nullable=True))
    op.add_column('ads', sa.Column('target_countries', postgresql.ARRAY(sa.Text()), nullable=True))
    op.add_column('ads', sa.Column('eu_reach', postgresql.JSONB(astext_type=sa.Text()), nullable=True))

    op.add_column('landing_pages', sa.Column('last_error', sa.Text(), nullable=True))
    op.add_column('landing_pages', sa.Column('price_note', sa.Text(), nullable=True))

    # criativos sem país: país da página, senão GLOBAL (vale para todos os mercados)
    op.execute(
        """
        UPDATE creatives c
           SET countries = ARRAY[COALESCE(NULLIF(upper(p.home_country), ''), 'GLOBAL')]
          FROM pages p
         WHERE p.id = c.page_id AND cardinality(c.countries) = 0
        """
    )
    op.execute(
        """
        UPDATE products pr
           SET countries = COALESCE(
               (SELECT ARRAY(SELECT DISTINCT u FROM creatives c, unnest(c.countries) AS u
                              WHERE c.product_id = pr.id ORDER BY u)),
               ARRAY[]::text[])
         WHERE cardinality(pr.countries) = 0
        """
    )
    op.execute("UPDATE products SET countries = ARRAY['GLOBAL'] WHERE cardinality(countries) = 0")

    # faixa de impressões dos anúncios já guardados (a Meta só publica em alguns anúncios)
    op.execute(
        """
        UPDATE ads
           SET impressions_text = NULLIF(raw #>> '{impressions_with_index,impressions_text}', ''),
               impressions_index = (raw #>> '{impressions_with_index,impressions_index}')::int,
               reach_estimate_text = CASE WHEN jsonb_typeof(raw -> 'reach_estimate') = 'string'
                                          THEN NULLIF(raw ->> 'reach_estimate', '') END
         WHERE jsonb_typeof(raw #> '{impressions_with_index,impressions_index}') = 'number'
           AND (raw #>> '{impressions_with_index,impressions_index}')::numeric >= 0
        """
    )
    op.execute(
        """
        UPDATE creatives c
           SET impressions_index = m.idx, impressions_text = m.txt
          FROM (
            SELECT DISTINCT ON (creative_id) creative_id,
                   impressions_index AS idx, impressions_text AS txt
              FROM ads WHERE impressions_index IS NOT NULL
             ORDER BY creative_id, impressions_index DESC
          ) m
         WHERE m.creative_id = c.id
        """
    )

    # EUA e México entram na coleta (as demais praças novas vêm da carga inicial)
    op.execute(
        "UPDATE keywords SET active = true, next_run_at = now() "
        "WHERE country IN ('US', 'MX') AND NOT active"
    )


def downgrade() -> None:
    op.drop_column('landing_pages', 'price_note')
    op.drop_column('landing_pages', 'last_error')
    for coluna in (
        'eu_reach', 'target_countries', 'reach_estimate_text', 'total_active_time_s',
        'impressions_index', 'impressions_text',
    ):
        op.drop_column('ads', coluna)
    op.drop_index('ix_creatives_growth', table_name='creatives')
    for coluna in (
        'impressions_text', 'impressions_index', 'language', 'growth_72h_delta', 'growth_7d_pct',
    ):
        op.drop_column('creatives', coluna)
