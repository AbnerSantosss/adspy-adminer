"""Valores para os filtros da interface (`GET /meta/options`)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, literal_column, select
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session
from sqlalchemy.types import Text

from adspy.api.routes._creative_filters import (
    LANDING_STATUS_LABELS,
    LANDING_STATUSES,
    OFFER_TYPE_LABELS,
    OFFER_TYPES,
)
from adspy.db import get_db
from adspy.ingest.language import LANGUAGES
from adspy.markets import GLOBAL, GROUP_LABELS, MARKET_CODES, MARKETS
from adspy.models import Creative, Keyword, LandingPage, Page, Product
from adspy.schemas.meta import CountOption, MarketOption, MetaOptions, NicheTopic, SortOption
from adspy.seeds.data import (
    ADULT_NICHE_ALL,
    ADULT_NICHES,
    HEALTH_NICHE_ALL,
    HEALTH_NICHES,
    NICHES,
    TRIGGERS,
)

router = APIRouter(tags=["meta"])

BADGES = ["campeao", "ascensao", "validado", "teste", "ex_campeao"]
BADGE_LABELS = {
    "campeao": "Campeão",
    "ascensao": "Em ascensão",
    "validado": "Validado",
    "teste": "Em teste",
    "ex_campeao": "Ex-campeão",
}
DESTINATIONS = ["site", "whatsapp", "social", "app", "marketplace", "sem_link"]
DESTINATION_LABELS = {
    "site": "Site",
    "whatsapp": "WhatsApp",
    "social": "Redes sociais",
    "app": "Aplicativo",
    "marketplace": "Loja online (marketplace)",
    "sem_link": "Sem link",
}
SORTS = [
    SortOption(value="score", label="Mais pontuados"),
    SortOption(value="newest", label="Mais recentes"),
    SortOption(value="days", label="Mais tempo ativo"),
    SortOption(value="active_ads", label="Mais variações"),
    SortOption(value="replicas", label="Mais copiados"),
    SortOption(value="growth", label="Maior crescimento"),
    SortOption(value="impressions", label="Mais impressões"),
    SortOption(value="eu_reach", label="Maior alcance na Europa"),
]
FORMAT_LABELS = {
    "video": "Vídeo",
    "image": "Imagem",
    "carousel": "Carrossel",
    "multi_images": "Várias imagens",
    "multi_videos": "Vários vídeos",
    "multi_medias": "Várias mídias",
    "dpa": "Catálogo dinâmico",
    "dco": "Dinâmico",
    "page_like": "Curtir página",
    "event": "Evento",
    "text": "Só texto",
}
CATEGORY_LIMIT = 20
BANDS = [
    SortOption(value="teste", label="Em teste"),
    SortOption(value="aquecendo", label="Aquecendo"),
    SortOption(value="muito_quente", label="Muito quente"),
    SortOption(value="fervendo", label="Fervendo"),
]
PRODUCT_SORTS = [
    SortOption(value="temperature", label="Mais quentes"),
    SortOption(value="active_ads", label="Mais anúncios ativos"),
    SortOption(value="active_creatives", label="Mais criativos ativos"),
    SortOption(value="growth", label="Maior crescimento"),
    SortOption(value="newest", label="Mais recentes"),
]
CTA_LIMIT = 30


def _distinct(db: Session, column, *where) -> list[str]:
    stmt = select(column).where(column.is_not(None), column != "", *where).distinct()
    return sorted(v for v in db.execute(stmt).scalars() if v)


def _markets(db: Session) -> list[MarketOption]:
    """Os 15 mercados, sempre, com a contagem de criativos ativos e qualificados de cada um.

    Criativo marcado `GLOBAL` conta em todos, igual ao filtro.
    """
    visiveis = (Creative.qualified.is_(True), Creative.is_active.is_(True))
    contagens = db.execute(
        select(
            *(
                func.count()
                .filter(Creative.countries.overlap(func.cast([m.code, GLOBAL], ARRAY(Text))))
                .label(m.code)
                for m in MARKETS
            )
        ).where(*visiveis)
    ).one()
    palavras = dict(
        db.execute(
            select(Keyword.country, func.count())
            .where(Keyword.active.is_(True))
            .group_by(Keyword.country)
        ).all()
    )
    return [
        MarketOption(
            code=m.code,
            name=m.name,
            group=m.group,
            group_label=GROUP_LABELS[m.group],
            active_creatives=int(getattr(contagens, m.code) or 0),
            active_keywords=int(palavras.get(m.code, 0)),
        )
        for m in MARKETS
    ]


def _page_categories(db: Session) -> list[CountOption]:
    """As categorias de página mais comuns entre os criativos ativos (o "nicho" da Meta)."""
    cat = func.unnest(Page.categories).label("cat")
    sub = (
        select(cat, Creative.id.label("cid"))
        .join(Creative, Creative.page_id == Page.id)
        .where(Creative.qualified.is_(True), Creative.is_active.is_(True))
        .subquery()
    )
    rows = db.execute(
        select(sub.c.cat, func.count().label("n"))
        .where(sub.c.cat.is_not(None), sub.c.cat != "")
        .group_by(sub.c.cat)
        .order_by(literal_column("n").desc(), sub.c.cat)
        .limit(CATEGORY_LIMIT)
    ).all()
    return [CountOption(value=c, label=c, count=int(n)) for c, n in rows]


def _languages(db: Session) -> list[CountOption]:
    contagem = dict(
        db.execute(
            select(Creative.language, func.count())
            .where(
                Creative.language.is_not(None),
                Creative.qualified.is_(True),
                Creative.is_active.is_(True),
            )
            .group_by(Creative.language)
        ).all()
    )
    return [
        CountOption(value=cod, label=nome, count=int(contagem.get(cod, 0)))
        for cod, nome in LANGUAGES.items()
    ]


@router.get("/meta/options", response_model=MetaOptions)
def meta_options(db: Session = Depends(get_db)):
    paises_criativos = db.execute(
        select(func.unnest(Creative.countries).label("c")).distinct()
    ).scalars()
    extras = sorted(
        ({p for p in paises_criativos if p} | set(_distinct(db, Keyword.country)))
        - set(MARKET_CODES)
        - {GLOBAL}
    )
    paises = [*MARKET_CODES, *extras]
    ctas = db.execute(
        select(Creative.cta_text, func.count().label("n"))
        .where(
            Creative.cta_text.is_not(None), Creative.cta_text != "", Creative.qualified.is_(True)
        )
        .group_by(Creative.cta_text)
        .order_by(literal_column("n").desc(), Creative.cta_text)
        .limit(CTA_LIMIT)
    ).all()
    return MetaOptions(
        countries=paises,
        markets=_markets(db),
        page_categories=_page_categories(db),
        triggers=[SortOption(value=k, label=v["label"]) for k, v in TRIGGERS.items()],
        adult_niches=[
            SortOption(value=ADULT_NICHE_ALL, label="Todo o nicho adulto"),
            *(SortOption(value=k, label=v["label"]) for k, v in ADULT_NICHES.items()),
        ],
        health_niches=[
            SortOption(value=HEALTH_NICHE_ALL, label="Todo o nicho black de saúde"),
            *(SortOption(value=k, label=v["label"]) for k, v in HEALTH_NICHES.items()),
        ],
        languages=_languages(db),
        offer_types=[SortOption(value=t, label=OFFER_TYPE_LABELS[t]) for t in OFFER_TYPES],
        landing_statuses=[
            SortOption(value=t, label=LANDING_STATUS_LABELS[t]) for t in LANDING_STATUSES
        ],
        format_labels=FORMAT_LABELS,
        formats=_distinct(db, Creative.display_format),
        destinations=DESTINATIONS,
        badges=BADGES,
        sorts=SORTS,
        destination_labels=DESTINATION_LABELS,
        badge_labels=BADGE_LABELS,
        checkouts=_distinct(db, LandingPage.checkout),
        info_platforms=_distinct(db, LandingPage.info_platform),
        store_platforms=_distinct(db, LandingPage.store_platform),
        vsl_players=_distinct(db, LandingPage.vsl_player),
        # nichos gravados à mão (palavra-chave ou produto) que não estão na taxonomia
        niches=sorted(
            (set(_distinct(db, Keyword.niche)) | set(_distinct(db, Product.niche)))
            - set(NICHES)
        ),
        niche_topics=[
            NicheTopic(value=k, label=v["label"], group=v["group"]) for k, v in NICHES.items()
        ],
        ctas=[c for c, _ in ctas],
        bands=BANDS,
        product_sorts=PRODUCT_SORTS,
    )
