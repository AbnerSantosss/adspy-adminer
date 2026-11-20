"""Filtros da grade de criativos (plano v3, blocos A a E).

Um lugar só para `GET /creatives` e `GET /creatives/counts` montarem as mesmas condições. As
consultas que usam estas condições precisam juntar `Page` (obrigatória) e `LandingPage`
(opcional) ao criativo.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Literal

from fastapi import Query
from sqlalchemy import and_, exists, func, or_
from sqlalchemy.orm import aliased

from adspy.api.routes._shared import country_condition, flatten, like_escape, market_codes
from adspy.lexicon.static import subject_terms
from adspy.models import (
    Ad,
    CollectionItem,
    Creative,
    CreativeAnalysis,
    LandingPage,
    Page,
    Product,
)
from adspy.seeds.data import (
    ADULT_NICHE_ALL,
    ADULT_NICHES,
    HEALTH_NICHE_ALL,
    HEALTH_NICHES,
    TRIGGERS,
)

OFFER_TYPES = ("dropshipping", "infoproduto", "outros")
OFFER_TYPE_LABELS = {
    "dropshipping": "Dropshipping",
    "infoproduto": "Infoproduto",
    "outros": "Outros",
}
LANDING_STATUSES = ("lida", "com_erro", "nao_lida")
LANDING_STATUS_LABELS = {
    "lida": "Página de venda lida",
    "com_erro": "Página de venda com erro",
    "nao_lida": "Página de venda ainda não lida",
}
EM_ALTA_MAX_DAYS = 14
EM_ALTA_MIN_ADS = 3


def offer_type_condition(tipo: str):
    """Tipo de oferta pelo funil detectado na página de venda.

    - dropshipping: tem plataforma de loja ou checkout e não tem plataforma de infoproduto;
    - infoproduto: tem plataforma de infoproduto ou player de VSL;
    - outros: nada detectado (inclui criativo sem página de venda lida).
    """
    loja = or_(LandingPage.store_platform.is_not(None), LandingPage.checkout.is_not(None))
    info = or_(LandingPage.info_platform.is_not(None), LandingPage.vsl_player.is_not(None))
    match tipo:
        case "dropshipping":
            return and_(loja, LandingPage.info_platform.is_(None))
        case "infoproduto":
            return info
        case "outros":
            return and_(
                LandingPage.store_platform.is_(None),
                LandingPage.checkout.is_(None),
                LandingPage.info_platform.is_(None),
                LandingPage.vsl_player.is_(None),
            )
    return None


def trigger_condition(gatilhos: list[str]):
    """Texto do anúncio com pelo menos um termo dos gatilhos pedidos (`search_text` minúsculo)."""
    termos: list[str] = []
    for g in gatilhos:
        termos.extend(TRIGGERS.get(g, {}).get("terms", []))
    return _any_term_condition(termos)


def adult_niche_condition(assuntos: list[str]):
    """Texto do anúncio com pelo menos um termo dos assuntos pedidos do nicho adulto."""
    if ADULT_NICHE_ALL in assuntos:
        assuntos = list(ADULT_NICHES)
    termos: list[str] = []
    for a in assuntos:
        termos.extend(subject_terms(ADULT_NICHES.get(a, {})))
    return _any_term_condition(termos)


def health_niche_condition(assuntos: list[str]):
    """Texto do anúncio com pelo menos um termo dos assuntos pedidos do nicho black de saúde."""
    if HEALTH_NICHE_ALL in assuntos:
        assuntos = list(HEALTH_NICHES)
    termos: list[str] = []
    for a in assuntos:
        termos.extend(subject_terms(HEALTH_NICHES.get(a, {})))
    return _any_term_condition(termos)


def health_niches_valid(valores: list[str]) -> list[str]:
    """Só os assuntos conhecidos do nicho black (ou `todos`)."""
    return [a for a in valores if a in HEALTH_NICHES or a == HEALTH_NICHE_ALL]


def _any_term_condition(termos: list[str]):
    if not termos:
        return None
    return or_(
        *(
            Creative.search_text.like(f"%{like_escape(t.lower())}%", escape="\\")
            for t in dict.fromkeys(termos)
        )
    )


def landing_status_condition(valor: str):
    match valor:
        case "lida":
            return LandingPage.status == "ok"
        case "com_erro":
            return LandingPage.status == "failed"
        case "nao_lida":
            return or_(
                Creative.landing_page_id.is_(None),
                LandingPage.status.is_(None),
                LandingPage.status.not_in(("ok", "failed")),
            )
    return None


def growing_condition():
    """Cresceu de verdade: variações subiram em 7 dias ou em 72 horas (foto do dia)."""
    return or_(Creative.growth_7d_pct > 0, Creative.growth_72h_delta > 0)


@dataclass
class CreativeFilters:
    """Filtros pedidos na URL. `conditions()` vira a lista de condições SQL."""

    q: str | None = None
    country: list[str] = field(default_factory=list)
    format: list[str] = field(default_factory=list)
    status: str = "active"
    destination: str | None = None
    include_unqualified: bool = False
    page_id: int | None = None
    badge: list[str] = field(default_factory=list)
    min_days: int | None = None
    max_days: int | None = None
    min_active_ads: int | None = None
    min_replicas: int | None = None
    favorite: bool | None = None
    checkout: list[str] = field(default_factory=list)
    info_platform: list[str] = field(default_factory=list)
    store_platform: list[str] = field(default_factory=list)
    vsl_player: list[str] = field(default_factory=list)
    product_id: int | None = None
    competitor_id: int | None = None
    has_video_archived: bool | None = None
    has_analysis: bool | None = None
    has_transcript: bool | None = None
    collection_id: int | None = None
    started_after: date | None = None
    # plano v3
    offer_type: str | None = None
    trigger: list[str] = field(default_factory=list)
    adult_niche: list[str] = field(default_factory=list)
    health_niche: list[str] = field(default_factory=list)
    page_category: list[str] = field(default_factory=list)
    cta: list[str] = field(default_factory=list)
    landing_status: str | None = None
    language: list[str] = field(default_factory=list)
    min_impressions_index: int | None = None
    min_page_likes: int | None = None
    min_growth_pct: float | None = None
    growing: bool | None = None
    has_eu_reach: bool | None = None
    # plano v4: categoria da taxonomia, ruído e preço do produto em reais
    category: list[str] = field(default_factory=list)
    exclude_noise: bool = False
    min_price_brl: float | None = None
    max_price_brl: float | None = None

    def with_(self, **campos) -> CreativeFilters:
        return replace(self, **campos)

    def conditions(self, hoje: date) -> list:
        conds = []
        if not self.include_unqualified:
            conds.append(Creative.qualified.is_(True))
        if self.status == "active":
            conds.append(Creative.is_active.is_(True))
        elif self.status == "inactive":
            conds.append(Creative.is_active.is_(False))
        if self.q and self.q.strip():
            for termo in self.q.lower().split():
                conds.append(Creative.search_text.like(f"%{like_escape(termo)}%", escape="\\"))
        if self.country:
            conds.append(country_condition(Creative.countries, self.country))
        if self.format:
            conds.append(func.lower(Creative.display_format).in_(self.format))
        if self.destination and self.destination.lower() != "all":
            conds.append(Creative.destination == self.destination.lower())
        if self.page_id is not None:
            conds.append(Creative.page_id == self.page_id)
        if self.badge:
            conds.append(Creative.badge.in_(self.badge))
        if self.min_days is not None:
            conds.append(Creative.start_date <= hoje - timedelta(days=self.min_days))
        if self.max_days is not None:
            conds.append(Creative.start_date >= hoje - timedelta(days=self.max_days))
        if self.min_active_ads:
            conds.append(Creative.active_ads >= self.min_active_ads)
        if self.min_replicas:
            conds.append(Creative.replicas >= self.min_replicas)
        if self.favorite:
            conds.append(Creative.favorite.is_(True))
        for coluna, nomes in (
            (LandingPage.checkout, self.checkout),
            (LandingPage.info_platform, self.info_platform),
            (LandingPage.store_platform, self.store_platform),
            (LandingPage.vsl_player, self.vsl_player),
            (Creative.cta_text, self.cta),
        ):
            if nomes:
                conds.append(func.lower(coluna).in_(nomes))
        if self.product_id is not None:
            conds.append(Creative.product_id == self.product_id)
        if self.competitor_id is not None:
            conds.append(Page.competitor_id == self.competitor_id)
        if self.has_video_archived is not None:
            conds.append(
                Creative.media_status == "full"
                if self.has_video_archived
                else Creative.media_status != "full"
            )
        if self.has_analysis is not None:
            com_anatomia = exists().where(
                CreativeAnalysis.creative_id == Creative.id,
                CreativeAnalysis.anatomy.is_not(None),
            )
            conds.append(com_anatomia if self.has_analysis else ~com_anatomia)
        if self.has_transcript is not None:
            com_texto = exists().where(
                CreativeAnalysis.creative_id == Creative.id,
                CreativeAnalysis.transcript.is_not(None),
                CreativeAnalysis.transcript != "",
            )
            conds.append(com_texto if self.has_transcript else ~com_texto)
        if self.collection_id is not None:
            conds.append(
                exists().where(
                    CollectionItem.creative_id == Creative.id,
                    CollectionItem.collection_id == self.collection_id,
                )
            )
        if self.started_after is not None:
            conds.append(Creative.start_date >= self.started_after)

        if self.offer_type:
            cond = offer_type_condition(self.offer_type)
            if cond is not None:
                conds.append(cond)
        if self.trigger:
            cond = trigger_condition(self.trigger)
            if cond is not None:
                conds.append(cond)
        if self.adult_niche:
            cond = adult_niche_condition(self.adult_niche)
            if cond is not None:
                conds.append(cond)
        if self.health_niche:
            cond = health_niche_condition(self.health_niche)
            if cond is not None:
                conds.append(cond)
        if self.page_category:
            conds.append(Page.categories.overlap(self.page_category))
        if self.landing_status:
            cond = landing_status_condition(self.landing_status)
            if cond is not None:
                conds.append(cond)
        if self.language:
            conds.append(Creative.language.in_(self.language))
        if self.min_impressions_index is not None:
            # criativo sem a faixa publicada fica de fora: "sem dado" não é zero
            conds.append(Creative.impressions_index >= self.min_impressions_index)
        if self.min_page_likes is not None:
            conds.append(Page.like_count >= self.min_page_likes)
        if self.min_growth_pct is not None:
            conds.append(Creative.growth_7d_pct >= self.min_growth_pct)
        if self.growing:
            conds.append(growing_condition())
        if self.has_eu_reach is not None:
            com_alcance = exists().where(
                Ad.creative_id == Creative.id, Ad.eu_reach.is_not(None)
            )
            conds.append(com_alcance if self.has_eu_reach else ~com_alcance)
        if self.category:
            conds.append(Creative.category.in_(self.category))
        if self.exclude_noise:
            conds.append(Creative.is_noise.is_(False))
        if self.min_price_brl is not None or self.max_price_brl is not None:
            # alias: a grade já junta `Product` (outer join) e a contagem não junta
            prod = aliased(Product)
            preco = [prod.id == Creative.product_id]
            if self.min_price_brl is not None:
                preco.append(prod.price_brl >= self.min_price_brl)
            if self.max_price_brl is not None:
                preco.append(prod.price_brl <= self.max_price_brl)
            conds.append(exists().where(*preco))
        return conds


def creative_filters(
    q: str | None = None,
    country: list[str] | None = Query(None),
    format: list[str] | None = Query(None),
    status: Literal["active", "inactive", "all"] = "active",
    destination: str | None = None,
    include_unqualified: bool = False,
    page_id: int | None = None,
    badge: list[str] | None = Query(None),
    min_days: int | None = Query(None, ge=0),
    max_days: int | None = Query(None, ge=0),
    min_active_ads: int | None = Query(None, ge=0),
    min_ads: int | None = Query(None, ge=0),
    min_replicas: int | None = Query(None, ge=0),
    favorite: bool | None = None,
    checkout: list[str] | None = Query(None),
    info_platform: list[str] | None = Query(None),
    store_platform: list[str] | None = Query(None),
    vsl_player: list[str] | None = Query(None),
    product_id: int | None = None,
    competitor_id: int | None = None,
    has_video_archived: bool | None = None,
    has_analysis: bool | None = None,
    has_transcript: bool | None = None,
    collection_id: int | None = None,
    started_after: date | None = None,
    offer_type: Literal["dropshipping", "infoproduto", "outros"] | None = None,
    trigger: list[str] | None = Query(None),
    adult_niche: list[str] | None = Query(None),
    health_niche: list[str] | None = Query(None),
    page_category: list[str] | None = Query(None),
    cta: list[str] | None = Query(None),
    landing_status: Literal["lida", "com_erro", "nao_lida"] | None = None,
    language: list[str] | None = Query(None),
    min_impressions_index: int | None = Query(None, ge=0),
    min_page_likes: int | None = Query(None, ge=0),
    min_growth_pct: float | None = None,
    growing: bool | None = None,
    has_eu_reach: bool | None = None,
    category: list[str] | None = Query(None),
    exclude_noise: bool = False,
    min_price_brl: float | None = Query(None, ge=0),
    max_price_brl: float | None = Query(None, ge=0),
) -> CreativeFilters:
    """Dependência do FastAPI: lê a query string e devolve os filtros já normalizados."""
    minimo_ads = max(v for v in (min_active_ads, min_ads, 0) if v is not None)
    return CreativeFilters(
        q=q,
        country=market_codes(country),
        format=[f.lower() for f in flatten(format)],
        status=status,
        destination=destination,
        include_unqualified=include_unqualified,
        page_id=page_id,
        badge=flatten(badge),
        min_days=min_days,
        max_days=max_days,
        min_active_ads=minimo_ads or None,
        min_replicas=min_replicas,
        favorite=favorite,
        checkout=[v.lower() for v in flatten(checkout)],
        info_platform=[v.lower() for v in flatten(info_platform)],
        store_platform=[v.lower() for v in flatten(store_platform)],
        vsl_player=[v.lower() for v in flatten(vsl_player)],
        product_id=product_id,
        competitor_id=competitor_id,
        has_video_archived=has_video_archived,
        has_analysis=has_analysis,
        has_transcript=has_transcript,
        collection_id=collection_id,
        started_after=started_after,
        offer_type=offer_type,
        trigger=[t for t in flatten(trigger) if t in TRIGGERS],
        adult_niche=[
            a for a in flatten(adult_niche) if a in ADULT_NICHES or a == ADULT_NICHE_ALL
        ],
        health_niche=health_niches_valid(flatten(health_niche)),
        page_category=_split_categories(page_category),
        cta=[v.lower() for v in flatten(cta)],
        landing_status=landing_status,
        language=[v.lower() for v in flatten(language)],
        min_impressions_index=min_impressions_index,
        min_page_likes=min_page_likes,
        min_growth_pct=min_growth_pct,
        growing=growing,
        has_eu_reach=has_eu_reach,
        category=[c.strip().lower() for c in flatten(category) if c and c.strip()],
        exclude_noise=exclude_noise,
        min_price_brl=min_price_brl,
        max_price_brl=max_price_brl,
    )


def _split_categories(values: list[str] | None) -> list[str]:
    """Categorias de página vêm inteiras (o nome pode ter vírgula); várias usam `a=1&a=2`."""
    return [v.strip() for v in values or [] if v and v.strip()]


# --------------------------------------------------------------------------- abas rápidas

# filtros que cada aba rápida da grade liga por cima dos filtros da linha 1 (mercado, tipo de
# oferta, formato, idioma e busca); a tela usa a mesma lista em `lib/filters.ts`
QUICK_TABS: dict[str, dict] = {
    "campeoes": {"status": "active", "badge": ["campeao"]},
    "em_alta": {
        "status": "active", "badge": [], "growing": True,
        "min_active_ads": EM_ALTA_MIN_ADS, "max_days": EM_ALTA_MAX_DAYS,
    },
    "ascensao": {"status": "active", "badge": ["ascensao"]},
    "validados": {"status": "active", "badge": ["validado"]},
    "agressivas": {
        "status": "active", "badge": [], "format": ["video"], "offer_type": "dropshipping",
        "min_active_ads": 5, "min_days": 3, "max_days": 45,
    },
    "vsl_agressiva": {
        "status": "active", "badge": [], "offer_type": "infoproduto", "min_active_ads": 3,
    },
    "todos": {"status": "active", "badge": []},
    "acervo": {"status": "inactive", "badge": []},
}
# o que a aba zera antes de ligar os próprios filtros (os demais filtros são mantidos)
QUICK_TAB_RESET: dict = {
    "badge": [], "growing": None, "min_active_ads": None, "min_days": None, "max_days": None,
}
