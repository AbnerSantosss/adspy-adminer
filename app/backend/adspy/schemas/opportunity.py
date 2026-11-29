"""Schemas da inteligência de oportunidades (plano v4, T1).

Rotas: `GET /products/recommended`, `GET /products/{id}/opportunity`, `GET/PUT
/products/{id}/pricing`, `POST /pricing/simulate` e o CRUD de `/campaign-results`.
Ver [[auditoria-filtros-produtos]] §8.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from adspy.schemas.products import TopCreative

# ------------------------------------------------------------------ peças comuns


class FactorBrief(BaseModel):
    """Fator que mais puxou a nota para cima (`ups`) ou para baixo (`downs`)."""

    key: str
    label: str
    delta: float
    explain: str


class OpportunityFactor(BaseModel):
    """Um fator do Opportunity Score: peso, valor medido, fator 0-1 e pontos na nota."""

    key: str
    label: str
    weight: float
    value: Any = None
    factor: float
    points: float
    delta: float
    estimated: bool  # sem dado: entrou neutro (0,5)
    explain: str


class PricingSummary(BaseModel):
    """Resumo da conta de precificação (o completo sai em `/products/{id}/pricing`)."""

    sale_price: float | None = None
    recommended_price: float | None = None
    min_price: float | None = None
    cpa_max: float | None = None
    profit: float | None = None
    margin_pct: float | None = None
    viable: bool = False
    reason: str | None = None
    estimated_fields: list[str] = []


class RuleVerdict(BaseModel):
    """Veredito de regra: `modelar`, `validar` ou `descartar`."""

    verdict: str
    label: str
    reasons: list[str] = []


class AiVerdict(BaseModel):
    """Veredito da IA (`ai_results`, tarefa `opportunity_verdict`), o mais recente que deu certo."""

    verdict: str | None = None
    label: str | None = None
    reasons: list[str] = []
    risks: list[str] = []
    br_potential: str | None = None
    br_adaptation: str | None = None
    confidence: float | str | None = None
    result_id: int
    model: str | None = None
    created_at: datetime


class ExecutiveSummary(BaseModel):
    """Resumo executivo. `fonte`: `regra` (sempre existe) ou `ia` (`executive_summary`)."""

    potencial: str | None = None
    por_que_funciona: list[str] = []
    riscos: list[str] = []
    preco_recomendado_brl: float | None = None
    cpa_maximo_brl: float | None = None
    veredito: str | None = None
    texto: str | None = None
    fonte: str
    result_id: int | None = None
    created_at: datetime | None = None


# ------------------------------------------------------------------ Brasil (plano v6, E4)


class BrBarrier(BaseModel):
    """Barreira para vender no Brasil (Anatel ou Inmetro), achada nos títulos do produto."""

    key: str  # anatel | inmetro_brinquedo | inmetro_eletro
    body: str  # órgão: Anatel | Inmetro
    label: str
    reason: str
    terms: list[str] = []


class MarketCountry(BaseModel):
    country: str
    ads_active: int = 0
    creatives: int = 0
    pages: int = 0
    first_seen: date | None = None
    last_seen: date | None = None


class ProductMarketGap(BaseModel):
    """O produto lá fora × no Brasil, contado pelos criativos dele.

    `status` usa as mesmas regras da tela de nichos sensíveis (`so_fora`, `chegando`,
    `presente`, `saturado_br`); None quando os números não bastam para nenhuma delas.
    """

    status: str | None = None
    gap_days: int | None = None
    home: str = "BR"
    home_ads_active: int = 0
    home_creatives: int = 0
    home_pages: int = 0
    home_first_seen: date | None = None
    home_last_seen: date | None = None
    abroad_ads_active: int = 0
    abroad_creatives: int = 0
    abroad_pages: int = 0
    abroad_first_seen: date | None = None
    abroad_last_seen: date | None = None
    abroad_countries: list[str] = []  # com anúncio ativo, do maior para o menor
    countries: list[MarketCountry] = []


# ------------------------------------------------------------------ recomendados


class RecommendedItem(BaseModel):
    """Item de `GET /products/recommended`."""

    id: int
    title: str | None = None
    domain: str
    image_url: str | None = None
    category: str | None = None
    category_label: str | None = None
    countries: list[str] = []
    main_creative: TopCreative | None = None
    opportunity: float
    confidence: float | None = None  # 0-1
    ups: list[FactorBrief] = []
    downs: list[FactorBrief] = []
    br_fit: float | None = None  # 0-1
    competition: int  # páginas anunciando o produto
    saturation: float | None = None  # 0-1
    price: float | None = None  # preço original, na moeda da loja
    currency: str | None = None
    price_brl: float | None = None
    price_estimated: bool | None = None  # câmbio ou moeda presumidos
    pricing: PricingSummary | None = None
    reg_risk: str | None = None  # baixo | medio | alto
    br_barriers: list[BrBarrier] = []
    evidence_level: str | None = None  # comprovada | sinal
    is_noise: bool = False
    verdict: RuleVerdict
    ai_verdict: AiVerdict | None = None
    active_ads: int
    favorite: bool = False
    scored_at: datetime | None = None


class RecommendedList(BaseModel):
    items: list[RecommendedItem]
    total: int
    page: int
    page_size: int


class OpportunityDetail(BaseModel):
    """`GET /products/{id}/opportunity`: tudo que explica a nota e o veredito."""

    product_id: int
    title: str | None = None
    category: str | None = None
    category_label: str | None = None
    niche_tags: list[str] = []
    is_noise: bool = False
    noise_reason: str | None = None
    opportunity: float | None = None  # None: ainda não calculado
    confidence: float | None = None
    evidence_level: str | None = None
    br_fit: float | None = None
    br_fit_reasons: list[str] = []
    saturation: float | None = None
    reg_risk: str | None = None
    reg_risk_terms: list[str] = []
    br_barriers: list[BrBarrier] = []
    market_gap: ProductMarketGap | None = None  # None: produto sem criativo com país
    price: float | None = None
    currency: str | None = None
    price_brl: float | None = None
    factors: list[OpportunityFactor] = []
    ups: list[FactorBrief] = []
    downs: list[FactorBrief] = []
    inputs: dict[str, Any] = {}  # números usados na conta (criativos, páginas, países...)
    pricing: dict[str, Any] | None = None  # saída completa de `adspy.pricing.calc.compute`
    verdict: RuleVerdict | None = None
    rule_summary: ExecutiveSummary | None = None
    ai_verdict: AiVerdict | None = None
    ai_summary: ExecutiveSummary | None = None
    scored_at: datetime | None = None


# ------------------------------------------------------------------ precificação


class PricingIn(BaseModel):
    """Custos por venda informados pelo usuário. Campo ausente ou nulo: vale o padrão.

    `sale_price_brl` é o preço que o usuário pretende cobrar; sem ele, a conta usa o preço da
    loja convertido para reais.
    """

    model_config = ConfigDict(extra="forbid")

    sale_price_brl: float | None = Field(None, gt=0)
    supplier_cost_brl: float | None = Field(None, ge=0)
    supplier_cost_ratio: float | None = Field(None, ge=0, le=1)
    shipping_brl: float | None = Field(None, ge=0)
    gateway_pct: float | None = Field(None, ge=0, le=100)
    gateway_fixed_brl: float | None = Field(None, ge=0)
    tax_pct: float | None = Field(None, ge=0, le=100)
    platform_pct: float | None = Field(None, ge=0, le=100)
    refund_pct: float | None = Field(None, ge=0, le=100)
    chargeback_pct: float | None = Field(None, ge=0, le=100)
    operation_brl: float | None = Field(None, ge=0)
    min_profit_brl: float | None = Field(None, ge=0)
    expected_cpa_brl: float | None = Field(None, ge=0)
    target_margin_pct: float | None = Field(None, ge=0, lt=100)
    max_price_brl: float | None = Field(None, gt=0)


class PricingOut(BaseModel):
    product_id: int
    price: float | None = None  # preço da loja, na moeda original
    currency: str | None = None
    price_brl: float | None = None  # preço da loja em reais
    inputs: dict[str, Any] = {}  # o que o usuário informou (`products.pricing_input`)
    defaults: dict[str, Any] = {}  # padrões em vigor (`settings.pricing_defaults`)
    pricing: dict[str, Any]  # conta completa
    opportunity: float | None = None  # nota depois do recálculo


class SimulateIn(PricingIn):
    """Conta avulsa. Com `product_id`, parte dos custos já informados e do preço do produto."""

    product_id: int | None = None


class SimulateOut(BaseModel):
    sale_price_brl: float | None = None
    inputs: dict[str, Any] = {}
    pricing: dict[str, Any]


# ------------------------------------------------------------------ resultados de campanha


class CampaignResultIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    product_id: int | None = None
    creative_id: int | None = None
    started_on: date | None = None
    ended_on: date | None = None
    spend_brl: float = Field(0, ge=0)
    impressions: int = Field(0, ge=0)
    clicks: int = Field(0, ge=0)
    conversions: int = Field(0, ge=0)
    revenue_brl: float = Field(0, ge=0)
    refunds: int = Field(0, ge=0)
    notes: str | None = None


class CampaignResultPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    product_id: int | None = None
    creative_id: int | None = None
    started_on: date | None = None
    ended_on: date | None = None
    spend_brl: float | None = Field(None, ge=0)
    impressions: int | None = Field(None, ge=0)
    clicks: int | None = Field(None, ge=0)
    conversions: int | None = Field(None, ge=0)
    revenue_brl: float | None = Field(None, ge=0)
    refunds: int | None = Field(None, ge=0)
    notes: str | None = None


class CampaignMetrics(BaseModel):
    """Calculado na leitura. None quando a conta não dá (divisão por zero)."""

    ctr_pct: float | None = None  # cliques ÷ impressões
    cpc: float | None = None  # gasto ÷ cliques
    cpm: float | None = None  # gasto ÷ mil impressões
    cpa: float | None = None  # gasto ÷ vendas
    conversion_pct: float | None = None  # vendas ÷ cliques
    ticket: float | None = None  # faturamento ÷ vendas
    roas: float | None = None  # faturamento ÷ gasto
    refund_brl: float | None = None  # reembolsos × ticket
    ad_profit: float  # faturamento − reembolsos − gasto
    product_costs: float | None = None  # vendas × custo por venda previsto
    profit: float | None = None  # ad_profit − custos do produto
    margin_pct: float | None = None  # lucro ÷ faturamento


class CampaignComparison(BaseModel):
    """Real × previsto (o previsto é a foto guardada na criação)."""

    cpa_max: float | None = None
    cpa_within_max: bool | None = None  # CPA real ≤ CPA máximo previsto
    cpa_gap: float | None = None  # CPA máximo − CPA real (positivo = sobrou)
    expected_cpa: float | None = None
    predicted_profit_per_sale: float | None = None  # cenário moderado
    real_profit_per_sale: float | None = None
    outcome: str  # melhor | dentro | pior | sem_dados
    summary: str


class CampaignResultOut(BaseModel):
    id: int
    name: str
    product_id: int | None = None
    product_title: str | None = None
    creative_id: int | None = None
    started_on: date | None = None
    ended_on: date | None = None
    spend_brl: float
    impressions: int
    clicks: int
    conversions: int
    revenue_brl: float
    refunds: int
    notes: str | None = None
    predicted: dict[str, Any] | None = None
    metrics: CampaignMetrics
    comparison: CampaignComparison
    created_at: datetime


class CampaignResultList(BaseModel):
    items: list[CampaignResultOut]
    total: int
    page: int
    page_size: int
