"""Schemas de criativos (lista, dossiê e edição)."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from adspy.schemas.sensitive_block import SensitiveInfo


class PageRef(BaseModel):
    id: int
    page_id: str
    name: str
    like_count: int | None = None  # curtidas da página (None = a Meta não informou)
    categories: list[str] = []


class ProductRef(BaseModel):
    id: int
    title: str | None = None
    domain: str | None = None
    price: float | None = None
    currency: str | None = None
    checkout: str | None = None
    temperature: float | None = None
    image_url: str | None = None


class Funnel(BaseModel):
    """Funil detectado na página de venda (nulo no cartão quando o criativo não tem página)."""

    checkout: str | None = None
    info_platform: str | None = None
    store_platform: str | None = None
    vsl_player: str | None = None
    cloaker_suspect: bool = False


class ModelingVerdict(BaseModel):
    """Veredito de modelagem do cartão (`adspy.modeling.verdict`)."""

    level: str  # pode | cuidado | nao
    label: str
    reasons: list[str] = []


class CreativeCard(BaseModel):
    """Item da grade de criativos (`GET /creatives`)."""

    id: int
    creative_key: str
    page: PageRef | None = None
    product: ProductRef | None = None
    display_format: str
    body_text: str | None = None
    title: str | None = None
    cta_text: str | None = None
    link_url: str | None = None
    destination: str
    domain: str | None = None
    qualified: bool
    countries: list[str] = []
    start_date: date | None = None
    days_active: int | None = None
    is_active: bool
    ended_at: date | None = None
    active_ads: int
    peak_active_ads: int
    replicas: int
    score: float
    badge: str
    confidence: str
    peak_badge: str | None = None
    score_breakdown: dict = {}
    favorite: bool = False
    not_champion: bool = False
    thumb_url: str | None = None
    media_status: str
    has_video: bool = False  # vídeo arquivado em disco (media_status = "full")
    has_analysis: bool = False  # anatomia gravada (`creative_analyses.anatomy`)
    funnel: Funnel | None = None
    first_seen_at: datetime
    last_seen_at: datetime
    # plano v3: tudo aqui é dado medido; None quer dizer "sem dado", nunca zero
    growth_7d_pct: float | None = None  # variação das variações ativas em 7 dias, em %
    growth_72h_delta: int | None = None  # variações a mais (ou a menos) em 72 horas
    impressions_text: str | None = None  # faixa de impressões publicada pela Meta
    impressions_index: int | None = None
    language: str | None = None
    landing_url: str | None = None  # página de venda (endereço final, quando já foi lida)
    landing_status: str | None = None  # ok | failed | pending | None (sem página)
    price_note: str | None = None  # "catálogo" = página com vários preços
    # plano v4: categoria e ruído do criativo; nota de oportunidade e preço em R$ do produto
    category: str | None = None
    is_noise: bool = False
    opportunity: float | None = None
    price_brl: float | None = None
    evidence_level: str | None = None  # comprovada | sinal
    # dá para modelar, com cuidado ou não modelar; None = a rota não calculou
    verdict: ModelingVerdict | None = None


class CreativeList(BaseModel):
    items: list[CreativeCard]
    total: int
    page: int
    page_size: int


class CreativeFull(CreativeCard):
    """Criativo completo, usado no dossiê."""

    link_description: str | None = None
    caption: str | None = None
    platforms: list[str] = []
    media_cluster_id: int | None = None
    product_id: int | None = None
    landing_page_id: int | None = None


class PageFull(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    page_id: str
    name: str
    profile_uri: str | None = None
    like_count: int | None = None
    categories: list[str] | None = None
    home_country: str | None = None
    tracking: str
    first_seen_at: datetime


class ProductFull(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_key: str
    domain: str
    title: str | None = None
    price: float | None = None
    currency: str | None = None
    niche: str | None = None
    countries: list[str] = []
    active_creatives: int
    active_ads: int
    pages_count: int
    temperature: float
    confidence: str
    temp_breakdown: dict = {}
    favorite: bool
    first_seen_at: datetime


class LandingInfo(BaseModel):
    """Página de venda e o que o sistema descobriu nela."""

    id: int
    first_url: str
    final_url: str | None = None
    domain: str
    title: str | None = None
    price: float | None = None
    currency: str | None = None
    checkout: str | None = None
    info_platform: str | None = None
    store_platform: str | None = None
    vsl_player: str | None = None
    pixels: dict = {}
    text_excerpt: str | None = None
    screenshot_url: str | None = None
    cloaker_suspect: bool = False
    status: str
    http_status: int | None = None
    last_checked_at: datetime | None = None
    last_error: str | None = None
    price_note: str | None = None  # "catálogo" = página com vários preços


LandingPageOut = LandingInfo  # nome antigo


class MediaOut(BaseModel):
    id: int
    kind: str
    position: int
    url: str | None = None
    source_url: str | None = None
    status: str
    width: int | None = None
    height: int | None = None
    bytes: int | None = None
    duration_s: float | None = None
    time_s: float | None = None
    downloaded_at: datetime | None = None


class SnapshotOut(BaseModel):
    day: date
    is_active: bool
    active_ads: int


class AdOut(BaseModel):
    ad_archive_id: str
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool
    impressions_text: str | None = None
    total_active_time_s: int | None = None
    target_countries: list[str] | None = None


class EuReach(BaseModel):
    """Alcance na União Europeia, publicado pela Meta por causa da lei europeia (DSA)."""

    total: int | None = None
    by_country: dict[str, int] = {}
    by_age_gender: dict[str, dict[str, int]] = {}
    ads: int = 0  # em quantos anúncios do criativo o dado veio


class ReachInfo(BaseModel):
    """Bloco "Alcance (dado da Meta)" do dossiê. Campo vazio = a Meta não publicou."""

    impressions_text: str | None = None
    impressions_index: int | None = None
    ads_with_impressions: int = 0
    total_active_time_s: int | None = None  # maior tempo no ar entre os anúncios
    reach_estimate_text: str | None = None
    page_like_count: int | None = None
    confirmed_countries: list[str] = []  # países-alvo confirmados pela Meta (só UE)
    eu: EuReach | None = None


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    transcript: str | None = None
    segments: list | None = None
    language: str | None = None
    transcript_pt: str | None = None
    no_audio: bool = False  # vídeo sem faixa de áudio: transcrição vazia de propósito
    anatomy: dict | None = None
    model: str | None = None
    cost_usd: float = 0.0
    transcribed_at: datetime | None = None
    analyzed_at: datetime | None = None


class CreativeDetail(BaseModel):
    """Dossiê do criativo (`GET /creatives/{id}`)."""

    creative: CreativeFull
    page: PageFull | None = None
    product: ProductFull | None = None
    landing_page: LandingInfo | None = None
    media: list[MediaOut] = []
    snapshots: list[SnapshotOut] = []
    analysis: AnalysisOut | None = None
    siblings: list[CreativeCard] = []
    replicas: list[CreativeCard] = []
    collections: list[CollectionRef] = []
    ads: list[AdOut] = []
    reach: ReachInfo | None = None
    sensitive: SensitiveInfo | None = None  # nicho sensível (plano v5); None = não classificado


class TabCounts(BaseModel):
    """Quantos criativos cada aba rápida da grade tem (`GET /creatives/counts`)."""

    counts: dict[str, int]


class CollectionRef(BaseModel):
    id: int
    name: str


class AnalyzeBody(BaseModel):
    force: bool = False


class CreativePatch(BaseModel):
    favorite: bool | None = None
    not_champion: bool | None = None
