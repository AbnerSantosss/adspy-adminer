"""Schemas de `/digital/*`: seção Produtos digitais (plano v7).

Regra do usuário: país é filtro. Cada chamada olha um país só (`country`) e nunca mistura
listas de países diferentes. Ver [[plano-v7-escalando-e-digitais]].
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from adspy.schemas.creatives import PageRef, ProductRef
from adspy.schemas.sensitive import FacetValue, OfferLanding

DigitalOrigin = Literal["digital", "angulo"]


class DigitalCountry(BaseModel):
    country: str  # ISO de duas letras, maiúsculo
    creatives: int
    offers: int


class DigitalFacets(BaseModel):
    """Contagens para os filtros, já dentro do país escolhido."""

    country: str
    total_offers: int
    total_creatives: int
    countries: list[DigitalCountry]  # todos os países com produto digital ativo
    origins: list[FacetValue]  # digital | angulo
    formats: list[FacetValue]  # ebook, guia, receita, protocolo, desafio...
    niches: list[FacetValue]  # nicho sensível principal (pode vir vazio)
    platforms: list[FacetValue]  # Hotmart, ClickBank, Digistore24...
    langs: list[FacetValue]
    generated_at: datetime


class DigitalOffer(BaseModel):
    """Uma oferta digital (ou um ângulo que vira ebook) rodando no país escolhido.

    Os números contam só os criativos que rodam no país pedido.
    """

    key: str  # p:<product_id> | l:<landing_page_id> | g:<page_id interno>
    title: str
    domain: str | None = None
    product: ProductRef | None = None
    landing: OfferLanding | None = None
    page: PageRef | None = None  # anunciante com mais anúncios ativos na oferta
    origin: DigitalOrigin
    format: str
    niche: str | None = None  # nicho sensível principal, quando houver
    lang: str | None = None
    platform: str | None = None
    checkout: str | None = None
    has_vsl: bool = False
    price: float | None = None
    currency: str | None = None
    price_brl: float | None = None
    creatives: int
    advertisers: int
    active_ads: int
    new_creatives_7d: int = 0
    growth_7d_pct: float | None = None
    days_active: int = 0
    first_seen: datetime
    last_seen: datetime
    countries: list[str] = []
    ebook_score: float  # 0 a 100: facilidade de virar ebook
    model_score: float  # 0 a 100: ebook_score + tração do anúncio no país
    speed: Literal["rapido", "medio", "dificil"]
    ebook_idea: str | None = None  # sugestão de título/formato do ebook, em português
    reasons: list[str] = []
    warnings: list[str] = []
    signals: list[str] = []  # o que o classificador viu
    hook: str | None = None  # primeira frase do criativo com mais anúncios
    top_creative_id: int
    thumb_url: str | None = None


class DigitalOfferList(BaseModel):
    country: str
    items: list[DigitalOffer]
    total: int
    page: int
    page_size: int


class DigitalStatus(BaseModel):
    """Como está a classificação (para a tela avisar quando ainda falta processar)."""

    classified: int  # linhas em creative_digital
    pending: int  # criativos ativos ainda não olhados pela versão atual
    running: bool  # há tarefa `digital_classify` na fila ou em execução
    last_run_at: datetime | None = None


class DigitalBackfillOut(BaseModel):
    enqueued: bool
    job_id: int | None = None
