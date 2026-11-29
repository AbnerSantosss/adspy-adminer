"""Oportunidades: `GET /products/recommended` e `GET /products/{id}/opportunity` (plano v4, T1).

O módulo se chama `opportunity` (e não `recommended`) de propósito: os routers entram em ordem
alfabética e `/products/recommended` precisa ser registrado antes de `/products/{product_id}`
(`products.py`), senão "recommended" cairia como id de produto.

Filtro "Pronto para o Brasil" (`ready_br`, plano v6, E4): junta nota alta, campeão lá fora,
pouco anunciado aqui e margem que fecha. Risco de regulação e barreira de Anatel ou Inmetro
não travam o filtro: são só aviso no produto (pedido do usuário, 23/11/2026).

Ver [[auditoria-filtros-produtos]] §8 e [[taxonomia-de-nichos]].
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Boolean, cast, exists, func, select, text
from sqlalchemy.dialects.postgresql import JSONPATH
from sqlalchemy.orm import Session

from adspy import taxonomy
from adspy.api.routes._opportunity import (
    AI_SUMMARY_TASK,
    AI_VERDICT_TASK,
    ai_summary_of,
    ai_verdict_of,
    category_label,
    factor_briefs,
    latest_ai,
    live_pricing,
    pricing_summary,
    product_market_gap,
    rule_summary_of,
    rule_verdict_model,
    thresholds,
    verdict_of,
)
from adspy.api.routes._shared import (
    country_condition,
    flatten,
    like_escape,
    market_codes,
    media_url,
)
from adspy.api.routes.creatives import today
from adspy.api.routes.products import MSG_NAO_ACHADO, _top_creatives
from adspy.db import get_db
from adspy.models import Creative, Product
from adspy.schemas.opportunity import (
    BrBarrier,
    OpportunityDetail,
    OpportunityFactor,
    ProductMarketGap,
    RecommendedItem,
    RecommendedList,
    RuleVerdict,
)

router = APIRouter(tags=["oportunidades"])

EVIDENCES = ("comprovada", "sinal")

# "Pronto para o Brasil" (plano v6, E4). Cada critério é explicado na tela de recomendados.
READY_BR_MIN = 55.0  # nota mínima, mesmo que a busca peça menos
READY_BR_MAX_PAGES_BR = 2  # anunciantes no Brasil: no máximo 2
READY_BR_MAX_SATURATION = 0.5
# campeão lá fora: 2 ou mais anunciantes, ou no ar há 30 dias ou mais
_CAMPEAO = (
    '$.factors[*] ? ((@.key == "advertisers" && @.value >= 2) || '
    '(@.key == "longevity" && @.value >= 30))'
)
_FORA_DO_BRASIL = text(
    "EXISTS (SELECT 1 FROM unnest(products.countries) AS x(pais) "
    "WHERE upper(x.pais) NOT IN ('BR', 'GLOBAL'))"
)


def _jsonpath_exists(path: str):
    return func.jsonb_path_exists(Product.opp_breakdown, cast(path, JSONPATH), type_=Boolean)


def _ready_br_conds() -> list:
    """Condições do "Pronto para o Brasil" (a nota mínima entra à parte)."""
    paginas_br = Product.opp_breakdown["inputs"]["pages_br"].as_integer()
    return [
        _FORA_DO_BRASIL,
        _jsonpath_exists(_CAMPEAO),
        func.coalesce(paginas_br, 0) <= READY_BR_MAX_PAGES_BR,
        func.coalesce(Product.saturation, 0) <= READY_BR_MAX_SATURATION,
        Product.pricing["viable"].as_boolean().is_(True),
    ]


def _barriers(inputs: dict) -> list[BrBarrier]:
    out = []
    for b in inputs.get("br_barriers") or []:
        if isinstance(b, dict) and b.get("key"):
            out.append(BrBarrier(**{k: b.get(k) for k in BrBarrier.model_fields if k in b}))
    return out


def _valid(valores: list[str] | None, conhecidos, nome: str) -> list[str]:
    """Valores da URL (aceita `a=1&a=2` e `a=1,2`); desconhecido vira 422 em português."""
    lista = [v.strip().lower() for v in flatten(valores) if v and v.strip()]
    errados = [v for v in lista if v not in conhecidos]
    if errados:
        raise HTTPException(status_code=422, detail=f"{nome} desconhecida: {', '.join(errados)}.")
    return lista


def _cpa_max():
    return Product.pricing["cpa_max"].as_float()


def _order_by(sort: str):
    match sort:
        case "confidence":
            return (
                Product.opp_confidence.desc().nulls_last(), Product.opportunity.desc(),
                Product.id.desc(),
            )
        case "br_fit":
            return (
                Product.br_fit.desc().nulls_last(), Product.opportunity.desc(), Product.id.desc()
            )
        case "saturation":  # menos saturado primeiro
            return (
                Product.saturation.asc().nulls_last(), Product.opportunity.desc(), Product.id.desc()
            )
        case "price_brl":
            return (
                Product.price_brl.asc().nulls_last(), Product.opportunity.desc(), Product.id.desc()
            )
        case "cpa_max":
            return (_cpa_max().desc().nulls_last(), Product.opportunity.desc(), Product.id.desc())
        case "active_ads":
            return (Product.active_ads.desc(), Product.opportunity.desc(), Product.id.desc())
        case "newest":
            return (Product.first_seen_at.desc(), Product.id.desc())
        case _:
            return (
                Product.opportunity.desc(), Product.opp_confidence.desc().nulls_last(),
                Product.id.desc(),
            )


def _item(p: Product, tops, lim, ai_rows) -> RecommendedItem:
    b = p.opp_breakdown or {}
    inputs = b.get("inputs") or {}
    principais = tops.get(p.id) or []
    return RecommendedItem(
        id=p.id,
        title=p.title,
        domain=p.domain,
        image_url=media_url(p.image_path),
        category=p.category,
        category_label=category_label(p.category),
        countries=list(p.countries or []),
        main_creative=principais[0] if principais else None,
        opportunity=float(p.opportunity or 0),
        confidence=p.opp_confidence,
        ups=factor_briefs(b.get("ups")),
        downs=factor_briefs(b.get("downs")),
        br_fit=p.br_fit,
        competition=int(inputs.get("pages") or p.pages_count or 0),
        saturation=p.saturation,
        price=float(p.price) if p.price is not None else None,
        currency=p.currency,
        price_brl=float(p.price_brl) if p.price_brl is not None else None,
        price_estimated=inputs.get("price_estimated"),
        pricing=pricing_summary(p.pricing),
        reg_risk=p.reg_risk,
        br_barriers=_barriers(inputs),
        evidence_level=p.evidence_level,
        is_noise=p.is_noise,
        verdict=RuleVerdict(**verdict_of(p, lim)),
        ai_verdict=ai_verdict_of(ai_rows.get(p.id)),
        active_ads=p.active_ads,
        favorite=p.favorite,
        scored_at=p.opp_scored_at,
    )


@router.get("/products/recommended", response_model=RecommendedList)
def list_recommended(
    q: str | None = None,
    category: list[str] | None = Query(None),
    min_opportunity: float | None = Query(None, ge=0, le=100),
    evidence: list[str] | None = Query(None),
    min_br_fit: float | None = Query(None, ge=0, le=1),
    max_saturation: float | None = Query(None, ge=0, le=1),
    min_price_brl: float | None = Query(None, ge=0),
    max_price_brl: float | None = Query(None, ge=0),
    has_price: bool | None = None,
    min_cpa_max: float | None = None,
    country: list[str] | None = Query(None),
    exclude_noise: bool = True,
    favorite: bool | None = None,
    ready_br: bool | None = None,
    sort: Literal[
        "opportunity", "confidence", "br_fit", "saturation", "price_brl", "cpa_max",
        "active_ads", "newest",
    ] = "opportunity",
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Produtos recomendados: nota de oportunidade calculada, não ocultos, com criativo
    qualificado. Sem `min_opportunity`, vale `opportunity_thresholds.recommended_min` (55).
    `ready_br=true`: só os "Pronto para o Brasil" (ver o topo do módulo); a nota mínima não
    fica abaixo de 55."""
    lim = thresholds(db)
    categorias = _valid(category, taxonomy.LABELS, "Categoria")
    evidencias = _valid(evidence, EVIDENCES, "Evidência")
    minimo = float(lim["recommended_min"]) if min_opportunity is None else min_opportunity
    if ready_br:
        minimo = max(minimo, READY_BR_MIN)

    conds = [
        Product.hidden.is_(False),
        Product.opportunity.is_not(None),
        Product.opportunity >= minimo,
        exists().where(Creative.product_id == Product.id, Creative.qualified.is_(True)),
    ]
    if q and q.strip():
        for termo in q.split():
            padrao = f"%{like_escape(termo)}%"
            conds.append(
                Product.title.ilike(padrao, escape="\\") | Product.domain.ilike(padrao, escape="\\")
            )
    if categorias:
        conds.append(Product.category.in_(categorias))
    if evidencias:
        conds.append(Product.evidence_level.in_(evidencias))
    if min_br_fit is not None:
        conds.append(Product.br_fit >= min_br_fit)
    if max_saturation is not None:
        conds.append(Product.saturation <= max_saturation)
    if min_price_brl is not None:
        conds.append(Product.price_brl >= min_price_brl)
    if max_price_brl is not None:
        conds.append(Product.price_brl <= max_price_brl)
    if has_price is not None:
        conds.append(Product.price_brl.is_not(None) if has_price else Product.price_brl.is_(None))
    if min_cpa_max is not None:
        conds.append(_cpa_max() >= min_cpa_max)
    paises = market_codes(country)
    if paises:
        conds.append(country_condition(Product.countries, paises))
    if exclude_noise:
        conds.append(Product.is_noise.is_(False))
    if favorite is not None:
        conds.append(Product.favorite.is_(favorite))
    if ready_br:
        conds.extend(_ready_br_conds())

    total = db.execute(select(func.count(Product.id)).where(*conds)).scalar_one()
    produtos = db.execute(
        select(Product)
        .where(*conds)
        .order_by(*_order_by(sort))
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).scalars().all()
    ids = [p.id for p in produtos]
    tops = _top_creatives(db, ids)
    ai_rows = latest_ai(db, ids, AI_VERDICT_TASK)
    return RecommendedList(
        items=[_item(p, tops, lim, ai_rows) for p in produtos],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/products/{product_id}/opportunity", response_model=OpportunityDetail)
def get_opportunity(product_id: int, db: Session = Depends(get_db)):
    """Breakdown completo da nota, conta de precificação, veredito e resumo (regra e IA)."""
    p = db.get(Product, product_id)
    if p is None:
        raise HTTPException(status_code=404, detail=MSG_NAO_ACHADO)
    lim = thresholds(db)
    b = p.opp_breakdown or {}
    inputs = b.get("inputs") or {}
    fatores = []
    for f in b.get("factors") or []:
        if isinstance(f, dict):
            campos = {k: f.get(k) for k in OpportunityFactor.model_fields}
            fatores.append(OpportunityFactor(**campos))
    veredito_ia = latest_ai(db, [p.id], AI_VERDICT_TASK).get(p.id)
    resumo_ia = latest_ai(db, [p.id], AI_SUMMARY_TASK).get(p.id)
    gap = product_market_gap(db, p.id, today())
    return OpportunityDetail(
        product_id=p.id,
        title=p.title,
        category=p.category,
        category_label=category_label(p.category),
        niche_tags=list(p.niche_tags or []),
        is_noise=p.is_noise,
        noise_reason=p.noise_reason,
        opportunity=p.opportunity,
        confidence=p.opp_confidence,
        evidence_level=p.evidence_level,
        br_fit=p.br_fit,
        br_fit_reasons=list(inputs.get("br_fit_reasons") or []),
        saturation=p.saturation,
        reg_risk=p.reg_risk,
        reg_risk_terms=list(inputs.get("reg_risk_terms") or []),
        br_barriers=_barriers(inputs),
        market_gap=ProductMarketGap(**gap) if gap else None,
        price=float(p.price) if p.price is not None else None,
        currency=p.currency,
        price_brl=float(p.price_brl) if p.price_brl is not None else None,
        factors=fatores,
        ups=factor_briefs(b.get("ups")),
        downs=factor_briefs(b.get("downs")),
        inputs=inputs,
        # ainda sem nota: mostra a conta de agora, para a tela não ficar vazia
        pricing=p.pricing if p.pricing is not None else live_pricing(db, p),
        verdict=rule_verdict_model(p, lim),
        rule_summary=rule_summary_of(p, lim),
        ai_verdict=ai_verdict_of(veredito_ia),
        ai_summary=ai_summary_of(resumo_ia),
        scored_at=p.opp_scored_at,
    )
