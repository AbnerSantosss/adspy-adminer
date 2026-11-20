"""Páginas de destino, produtos, criativos, anúncios, estatísticas e mídias."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    REAL,
    BigInteger,
    Boolean,
    Computed,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    PrimaryKeyConstraint,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import BIT, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from adspy.models.base import (
    EMPTY_JSONB,
    EMPTY_TEXT_ARRAY,
    FALSE,
    NOW,
    ONE,
    TEXT_ARRAY,
    TRUE,
    TSTZ,
    ZERO,
    Base,
    pk_col,
)


class LandingPage(Base):
    __tablename__ = "landing_pages"
    __table_args__ = (Index("ix_lp_domain", "domain"),)

    id: Mapped[int] = pk_col()
    url_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    first_url: Mapped[str] = mapped_column(Text, nullable=False)
    final_url: Mapped[str | None] = mapped_column(Text)
    domain: Mapped[str] = mapped_column(Text, nullable=False)
    path_norm: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'/'"))
    http_status: Mapped[int | None] = mapped_column(Integer)
    title: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str | None] = mapped_column(Text)
    checkout: Mapped[str | None] = mapped_column(Text)
    info_platform: Mapped[str | None] = mapped_column(Text)
    vsl_player: Mapped[str | None] = mapped_column(Text)
    store_platform: Mapped[str | None] = mapped_column(Text)
    pixels: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=EMPTY_JSONB)
    text_excerpt: Mapped[str | None] = mapped_column(Text)
    screenshot_path: Mapped[str | None] = mapped_column(Text)
    cloaker_suspect: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pending'"))
    last_checked_at: Mapped[datetime | None] = mapped_column(TSTZ)
    last_error: Mapped[str | None] = mapped_column(Text)  # motivo da última leitura que falhou
    price_note: Mapped[str | None] = mapped_column(Text)  # "catálogo": vários preços na página
    # --- nichos sensíveis (plano v5, migração 0006) ---
    funnel_type: Mapped[str | None] = mapped_column(Text)  # whatsapp | cod_form | vsl | loja...
    funnel_signals: Mapped[dict | None] = mapped_column(JSONB)
    sens_niches: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        Index("ix_products_landing", "landing_page_id"),
        Index("ix_products_category", "category"),
        Index("ix_products_niche_tags", "niche_tags", postgresql_using="gin"),
        Index("ix_products_sens_niches", "sens_niches", postgresql_using="gin"),
    )

    id: Mapped[int] = pk_col()
    product_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    landing_page_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("landing_pages.id", ondelete="SET NULL")
    )
    domain: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str | None] = mapped_column(Text)
    image_path: Mapped[str | None] = mapped_column(Text)
    niche: Mapped[str | None] = mapped_column(Text)
    countries: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    active_creatives: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    active_ads: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    pages_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    temperature: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, server_default=text("0")
    )
    confidence: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'baixa'"))
    temp_breakdown: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=EMPTY_JSONB)
    favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    hidden: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    # produto parecido no Brasil escolhido à mão (url, title, price_brl, note, saved_at)
    brazil_match: Mapped[dict | None] = mapped_column(JSONB)
    # --- inteligência de oportunidades (plano v4, migração 0005) ---
    category: Mapped[str | None] = mapped_column(Text)  # maioria dos criativos do produto
    niche_tags: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    # Opportunity Score 0-100 (nota nova, separada de `temperature` e de `creatives.score`)
    opportunity: Mapped[float | None] = mapped_column(REAL)
    opp_breakdown: Mapped[dict | None] = mapped_column(JSONB)
    opp_confidence: Mapped[float | None] = mapped_column(REAL)  # 0-1
    opp_scored_at: Mapped[datetime | None] = mapped_column(TSTZ)
    evidence_level: Mapped[str | None] = mapped_column(Text)  # comprovada | sinal
    br_fit: Mapped[float | None] = mapped_column(REAL)  # adequação ao Brasil, 0-1
    saturation: Mapped[float | None] = mapped_column(REAL)  # saturação no Brasil, 0-1
    reg_risk: Mapped[str | None] = mapped_column(Text)  # baixo | medio | alto
    is_noise: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    noise_reason: Mapped[str | None] = mapped_column(Text)
    price_brl: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))  # `price` convertido
    # custos informados pelo usuário (o que faltar vem de `settings.pricing_defaults`)
    pricing_input: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=EMPTY_JSONB)
    pricing: Mapped[dict | None] = mapped_column(JSONB)  # último `adspy.pricing.calc.compute`
    # --- nichos sensíveis (plano v5, migração 0006) ---
    sens_niches: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    sens_primary: Mapped[str | None] = mapped_column(Text)
    first_seen_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)


Index("ix_products_hot", Product.temperature.desc(), postgresql_where=text("NOT hidden"))
Index("ix_products_opportunity", Product.opportunity.desc().nulls_last())


class Creative(Base):
    __tablename__ = "creatives"
    __table_args__ = (
        Index("ix_creatives_grid", "qualified", "is_active", text("score DESC")),
        Index("ix_creatives_badge", "badge", postgresql_where=text("qualified")),
        Index("ix_creatives_page", "page_id"),
        Index("ix_creatives_prod", "product_id"),
        Index("ix_creatives_start", "start_date"),
        Index("ix_creatives_cluster", "media_cluster_id"),
        Index("ix_creatives_landing", "landing_page_id"),
        Index("ix_creatives_category", "category"),
        Index("ix_creatives_sens_tracked", "sens_tracked", postgresql_where=text("sens_tracked")),
        Index(
            "ix_creatives_search",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
    )

    id: Mapped[int] = pk_col()
    creative_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    page_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("pages.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("products.id", ondelete="SET NULL")
    )
    landing_page_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("landing_pages.id", ondelete="SET NULL")
    )
    display_format: Mapped[str] = mapped_column(Text, nullable=False)
    body_text: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    link_description: Mapped[str | None] = mapped_column(Text)
    caption: Mapped[str | None] = mapped_column(Text)
    cta_text: Mapped[str | None] = mapped_column(Text)
    link_url: Mapped[str | None] = mapped_column(Text)
    destination: Mapped[str] = mapped_column(Text, nullable=False)
    qualified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    countries: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    platforms: Mapped[list[str]] = mapped_column(
        TEXT_ARRAY, nullable=False, server_default=EMPTY_TEXT_ARRAY
    )
    start_date: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)
    inactive_since: Mapped[date | None] = mapped_column(Date)
    first_seen_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    last_seen_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    active_ads: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ONE)
    peak_active_ads: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ONE)
    media_phash: Mapped[str | None] = mapped_column(BIT(64))
    media_cluster_id: Mapped[int | None] = mapped_column(BigInteger)
    replicas: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ONE)
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, server_default=text("0"))
    score_breakdown: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=EMPTY_JSONB)
    confidence: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'baixa'"))
    badge: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'teste'"))
    peak_badge: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'teste'"))
    favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    not_champion: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    media_status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'none'"))
    # crescimento real pelas fotos do dia (None = sem foto na janela: "sem dado", nunca zero)
    growth_7d_pct: Mapped[Decimal | None] = mapped_column(Numeric(9, 1))
    growth_72h_delta: Mapped[int | None] = mapped_column(Integer)
    language: Mapped[str | None] = mapped_column(Text)  # pt | es | en | it | de | fr
    # maior faixa de impressões entre os anúncios do criativo (só quando a Meta publica)
    impressions_index: Mapped[int | None] = mapped_column(Integer)
    impressions_text: Mapped[str | None] = mapped_column(Text)
    # categoria detectada ao gravar (plano v4, migração 0005);
    # `category_source`: regra | ia | manual
    category: Mapped[str | None] = mapped_column(Text)
    category_score: Mapped[float | None] = mapped_column(REAL)
    category_source: Mapped[str | None] = mapped_column(Text)
    # ruído para dropshipping (catálogo `{{product.`, serviço local, imóveis...): some por padrão
    is_noise: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    noise_reason: Mapped[str | None] = mapped_column(Text)
    # nichos sensíveis (plano v5, migração 0006): veio da coleta sensível e é acompanhado
    sens_tracked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)
    search_text: Mapped[str] = mapped_column(
        Text,
        Computed(
            "lower(coalesce(body_text,'') || ' ' || coalesce(title,'') || ' ' "
            "|| coalesce(caption,''))",
            persisted=True,
        ),
    )


class Ad(Base):
    __tablename__ = "ads"
    __table_args__ = (Index("ix_ads_creative", "creative_id"),)

    id: Mapped[int] = pk_col()
    ad_archive_id: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    creative_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("creatives.id", ondelete="CASCADE"), nullable=False
    )
    page_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("pages.id", ondelete="CASCADE"), nullable=False
    )
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)
    first_seen_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    last_seen_at: Mapped[datetime] = mapped_column(TSTZ, nullable=False, server_default=NOW)
    raw: Mapped[dict] = mapped_column(JSONB, nullable=False)
    impressions_text: Mapped[str | None] = mapped_column(Text)
    impressions_index: Mapped[int | None] = mapped_column(Integer)
    total_active_time_s: Mapped[int | None] = mapped_column(BigInteger)
    reach_estimate_text: Mapped[str | None] = mapped_column(Text)
    target_countries: Mapped[list[str] | None] = mapped_column(TEXT_ARRAY)
    eu_reach: Mapped[dict | None] = mapped_column(JSONB)


class CreativeSnapshot(Base):
    __tablename__ = "creative_snapshots"
    __table_args__ = (PrimaryKeyConstraint("creative_id", "day"),)

    creative_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("creatives.id", ondelete="CASCADE"), nullable=False
    )
    day: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    active_ads: Mapped[int] = mapped_column(Integer, nullable=False)


class ProductDailyStat(Base):
    __tablename__ = "product_daily_stats"
    __table_args__ = (PrimaryKeyConstraint("product_id", "day"),)

    product_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    day: Mapped[date] = mapped_column(Date, nullable=False)
    active_creatives: Mapped[int] = mapped_column(Integer, nullable=False)
    active_ads: Mapped[int] = mapped_column(Integer, nullable=False)
    new_creatives: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)


class PageDailyStat(Base):
    __tablename__ = "page_daily_stats"
    __table_args__ = (PrimaryKeyConstraint("page_id", "day"),)

    page_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("pages.id", ondelete="CASCADE"), nullable=False
    )
    day: Mapped[date] = mapped_column(Date, nullable=False)
    active_creatives: Mapped[int] = mapped_column(Integer, nullable=False)
    active_ads: Mapped[int] = mapped_column(Integer, nullable=False)
    new_creatives: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    paused_creatives: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)


class MediaAsset(Base):
    __tablename__ = "media_assets"
    __table_args__ = (UniqueConstraint("creative_id", "kind", "position"),)

    id: Mapped[int] = pk_col()
    creative_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("creatives.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, server_default=ZERO)
    source_url: Mapped[str | None] = mapped_column(Text)
    path: Mapped[str | None] = mapped_column(Text)
    bytes: Mapped[int | None] = mapped_column(BigInteger)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    duration_s: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    time_s: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'pending'"))
    downloaded_at: Mapped[datetime | None] = mapped_column(TSTZ)
