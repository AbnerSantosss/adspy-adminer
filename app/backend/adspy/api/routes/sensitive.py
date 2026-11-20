"""Nichos sensíveis (plano v5, N5a): grade, facetas, ofertas, anunciantes, ângulos, "lá fora ×
Brasil", cobertura da coleta e correção manual. Contrato: wiki `contrato-api.md`.

Os filtros comuns, o bloco `sensitive` e as facetas ficam em `_sensitive_query.py`.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, case, distinct, func, or_, select
from sqlalchemy.dialects.postgresql import aggregate_order_by, array_agg
from sqlalchemy.orm import Session

from adspy.api.routes._sensitive_query import (
    PRIORITY_NICHES,
    TREE_NICHES,
    SensitiveFilters,
    cached_facets,
    clear_facets_cache,
    count_sensitive,
    lexicon_niches,
    sensitive_filters,
    sensitive_from,
    sensitive_info,
    tz_now,
)
from adspy.api.routes._shared import flatten, media_url, today
from adspy.api.routes.creatives import _card_data, _card_select, _mark_analysis, _order_by
from adspy.db import get_db
from adspy.lexicon import concepts as gaps_mod
from adspy.lexicon.coverage import matrix
from adspy.lexicon.store import get_version
from adspy.lexicon.tasks import MANUAL, refresh_pages, refresh_products
from adspy.markets import GLOBAL
from adspy.models import (
    ConceptMarket,
    Creative,
    CreativeSensitive,
    LandingPage,
    LexiconTerm,
    MediaAsset,
    Page,
    Product,
)
from adspy.schemas.creatives import PageRef, ProductRef
from adspy.schemas.sensitive import (
    AngleList,
    AngleOut,
    CountryCount,
    CoverageCell,
    CoverageOut,
    ExampleCard,
    FeedbackBody,
    GapList,
    GapOut,
    OfferLanding,
    SensitiveAdvertiser,
    SensitiveAdvertiserList,
    SensitiveCard,
    SensitiveFacets,
    SensitiveList,
    SensitiveOffer,
    SensitiveOfferList,
)

router = APIRouter(tags=["nichos sensíveis"])

# ordem da grade -> ordem de `/creatives` (`_order_by`)
SORTS = {
    "score": "score",
    "recentes": "newest",
    "dias_ativo": "days",
    "variacoes": "active_ads",
    "crescimento": "growth",
    "anunciantes": "replicas",
}
LANG_ORDER = ("pt", "es", "en", "it", "fr", "de", "*")
ANGLE_KINDS = ("truque", "produto", "remedio", "ingrediente")
DEFAULT_ANGLE_KINDS = ("truque", "produto")
NOT_FOUND = "Criativo não encontrado."


# ------------------------------------------------------------------ ajudantes


def _sensitive_select():
    return _card_select().add_columns(CreativeSensitive).join(
        CreativeSensitive, CreativeSensitive.creative_id == Creative.id
    )


def _sensitive_card(db: Session, row, hoje) -> SensitiveCard:
    *base, cs = row
    pagina = base[1]
    return SensitiveCard(
        **_card_data(tuple(base), hoje),
        sensitive=sensitive_info(db, cs),
        page_sens_ads=int(pagina.sens_ads or 0),
        page_tracking=pagina.tracking or "none",
    )


def _thumbs(db: Session, creative_ids: list[int]) -> dict[int, str | None]:
    """Miniatura (primeira imagem baixada) de cada criativo, numa consulta só."""
    if not creative_ids:
        return {}
    return {
        cid: media_url(path)
        for cid, path in db.execute(
            select(MediaAsset.creative_id, MediaAsset.path).where(
                MediaAsset.creative_id.in_(creative_ids),
                MediaAsset.kind == "thumb",
                MediaAsset.position == 0,
                MediaAsset.status == "ok",
                MediaAsset.path.is_not(None),
            )
        )
    }


def _product_ref(product: Product, landing: LandingPage | None) -> ProductRef:
    """Mesmo formato do `product` do cartão de criativo."""
    return ProductRef(
        id=product.id,
        title=product.title,
        domain=product.domain,
        price=float(product.price) if product.price is not None else None,
        currency=product.currency,
        checkout=landing.checkout if landing is not None else None,
        temperature=float(product.temperature),
        image_url=media_url(product.image_path),
    )


def _offer_landing(lp: LandingPage) -> OfferLanding:
    return OfferLanding(
        id=lp.id,
        domain=lp.domain,
        final_url=lp.final_url or lp.first_url,
        title=lp.title,
        checkout=lp.checkout,
        store_platform=lp.store_platform,
        vsl_player=lp.vsl_player,
        funnel_type=lp.funnel_type,
        cloaker_suspect=bool(lp.cloaker_suspect),
    )


def _frequent(contagem: Counter[str]) -> list[str]:
    return [v for v, _n in sorted(contagem.items(), key=lambda kv: (-kv[1], kv[0]))]


def _page_ref(page: Page) -> PageRef:
    return PageRef(
        id=page.id,
        page_id=page.page_id,
        name=page.name,
        like_count=page.like_count,
        categories=list(page.categories or []),
    )


def _concept_labels(db: Session) -> dict[str, tuple[str, str | None, str | None]]:
    """conceito -> (rótulo, tipo, nicho), pelo termo ligado do léxico (português primeiro)."""
    linhas = db.execute(
        select(
            LexiconTerm.concept, LexiconTerm.display, LexiconTerm.kind, LexiconTerm.niche,
            LexiconTerm.lang, LexiconTerm.id,
        ).where(LexiconTerm.concept.is_not(None), LexiconTerm.active.is_(True))
    ).all()

    def ordem(r) -> tuple[int, int]:
        idioma = LANG_ORDER.index(r.lang) if r.lang in LANG_ORDER else len(LANG_ORDER)
        return (idioma, r.id)

    saida: dict[str, tuple[str, str | None, str | None]] = {}
    for r in sorted(linhas, key=ordem):
        saida.setdefault(r.concept, (r.display, r.kind, r.niche))
    return saida


def _fallback_label(concept: str) -> str:
    return concept.rsplit(":", 1)[-1].replace("_", " ").strip() or concept


# ------------------------------------------------------------------ grade e facetas


@router.get("/sensitive/creatives", response_model=SensitiveList)
def list_sensitive_creatives(
    filtros: SensitiveFilters = Depends(sensitive_filters),
    sort: Literal[
        "score", "recentes", "dias_ativo", "variacoes", "crescimento", "anunciantes"
    ] = "score",
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=100),
    db: Session = Depends(get_db),
):
    hoje = today()
    conds = filtros.conditions(hoje)
    rows = db.execute(
        _sensitive_select()
        .where(*conds)
        .order_by(*_order_by(SORTS[sort]))
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    cards = [_sensitive_card(db, r, hoje) for r in rows]
    return SensitiveList(
        items=_mark_analysis(db, cards),
        total=count_sensitive(db, conds),
        page=page,
        page_size=page_size,
    )


@router.get("/sensitive/facets", response_model=SensitiveFacets)
def sensitive_facets(
    filtros: SensitiveFilters = Depends(sensitive_filters),
    db: Session = Depends(get_db),
):
    return cached_facets(db, filtros, today())


# ------------------------------------------------------------------ ofertas


@router.get("/sensitive/offers", response_model=SensitiveOfferList)
def list_sensitive_offers(
    filtros: SensitiveFilters = Depends(sensitive_filters),
    sort: Literal["criativos", "anunciantes", "ativos", "recentes"] = "criativos",
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Criativos filtrados agrupados por produto (sem produto: pela página de venda)."""
    hoje = today()
    conds = [
        *filtros.conditions(hoje),
        or_(Creative.product_id.is_not(None), Creative.landing_page_id.is_not(None)),
    ]
    lp_chave = case((Creative.product_id.is_(None), Creative.landing_page_id))
    criativos = func.count(Creative.id)
    anunciantes = func.count(distinct(Creative.page_id))
    ativos = func.coalesce(func.sum(Creative.active_ads), 0)
    primeira = func.min(Creative.first_seen_at)
    ordem = {
        "criativos": (criativos.desc(), ativos.desc()),
        "anunciantes": (anunciantes.desc(), criativos.desc()),
        "ativos": (ativos.desc(), criativos.desc()),
        "recentes": (primeira.desc(), criativos.desc()),
    }[sort]
    agrupado = (
        sensitive_from(
            select(
                Creative.product_id.label("pid"),
                lp_chave.label("lid"),
                criativos.label("creatives"),
                anunciantes.label("advertisers"),
                ativos.label("active_ads"),
                primeira.label("first_seen"),
                func.max(Creative.last_seen_at).label("last_seen"),
                func.bool_or(CreativeSensitive.do_not_model).label("dnm"),
                array_agg(
                    aggregate_order_by(Creative.id, Creative.score.desc(), Creative.id.desc())
                )[1].label("top_id"),
            )
        )
        .where(*conds)
        .group_by(Creative.product_id, lp_chave)
    )
    total = db.execute(select(func.count()).select_from(agrupado.subquery())).scalar_one()
    linhas = db.execute(
        agrupado.order_by(*ordem, Creative.product_id, lp_chave)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    if not linhas:
        return SensitiveOfferList(items=[], total=total, page=page, page_size=page_size)

    pids = [r.pid for r in linhas if r.pid is not None]
    lids = [r.lid for r in linhas if r.pid is None and r.lid is not None]
    extras: dict[tuple[str, int], dict[str, Counter[str]]] = defaultdict(
        lambda: {"countries": Counter(), "niches": Counter(), "funnels": Counter()}
    )
    grupo = []
    if pids:
        grupo.append(Creative.product_id.in_(pids))
    if lids:
        grupo.append(and_(Creative.product_id.is_(None), Creative.landing_page_id.in_(lids)))
    for pid, lid, paises, nichos, funil in db.execute(
        sensitive_from(
            select(
                Creative.product_id, Creative.landing_page_id, Creative.countries,
                CreativeSensitive.niches, CreativeSensitive.funnel_type,
            )
        ).where(*conds, or_(*grupo))
    ):
        e = extras[("p", pid) if pid is not None else ("l", lid)]
        e["countries"].update(p for p in paises or [] if p != GLOBAL)
        e["niches"].update(nichos or [])
        if funil:
            e["funnels"][funil] += 1

    produtos = {
        p.id: p for p in db.scalars(select(Product).where(Product.id.in_(pids)))
    } if pids else {}
    tops = {
        c.id: c
        for c in db.scalars(select(Creative).where(Creative.id.in_([r.top_id for r in linhas])))
    }
    lp_ids = set(lids)
    lp_ids.update(p.landing_page_id for p in produtos.values() if p.landing_page_id)
    lp_ids.update(c.landing_page_id for c in tops.values() if c.landing_page_id)
    paginas_venda = {
        lp.id: lp for lp in db.scalars(select(LandingPage).where(LandingPage.id.in_(lp_ids)))
    } if lp_ids else {}
    miniaturas = _thumbs(db, list(tops))

    itens: list[SensitiveOffer] = []
    for r in linhas:
        produto = produtos.get(r.pid) if r.pid is not None else None
        top = tops.get(r.top_id)
        lp_id = r.lid if r.pid is None else (
            (produto.landing_page_id if produto is not None else None)
            or (top.landing_page_id if top is not None else None)
        )
        lp = paginas_venda.get(lp_id) if lp_id is not None else None
        e = extras[("p", r.pid) if r.pid is not None else ("l", r.lid)]
        itens.append(
            SensitiveOffer(
                key=f"p:{r.pid}" if r.pid is not None else f"l:{r.lid}",
                product=_product_ref(produto, lp) if produto is not None else None,
                landing=_offer_landing(lp) if lp is not None else None,
                creatives=int(r.creatives),
                advertisers=int(r.advertisers),
                active_ads=int(r.active_ads or 0),
                countries=_frequent(e["countries"]),
                niches=_frequent(e["niches"]),
                funnel_types=_frequent(e["funnels"]),
                first_seen=r.first_seen,
                last_seen=r.last_seen,
                price_brl=(
                    float(produto.price_brl)
                    if produto is not None and produto.price_brl is not None
                    else None
                ),
                checkout=(lp.checkout or lp.store_platform) if lp is not None else None,
                top_creative_id=int(r.top_id),
                thumb_url=miniaturas.get(r.top_id),
                do_not_model=bool(r.dnm),
            )
        )
    return SensitiveOfferList(items=itens, total=total, page=page, page_size=page_size)


# ------------------------------------------------------------------ anunciantes


@router.get("/sensitive/advertisers", response_model=SensitiveAdvertiserList)
def list_sensitive_advertisers(
    filtros: SensitiveFilters = Depends(sensitive_filters),
    sort: Literal["sens_ads", "criativos", "ativos", "recentes"] = "sens_ads",
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Anunciantes com pelo menos um criativo que passa nos filtros."""
    hoje = today()
    conds = filtros.conditions(hoje)
    criativos = func.count(Creative.id)
    ativos = func.coalesce(func.sum(Creative.active_ads), 0)
    ordem = {
        "sens_ads": (Page.sens_ads.desc(), criativos.desc()),
        "criativos": (criativos.desc(), Page.sens_ads.desc()),
        "ativos": (ativos.desc(), criativos.desc()),
        "recentes": (func.max(Creative.first_seen_at).desc(), criativos.desc()),
    }[sort]
    agrupado = (
        sensitive_from(
            select(
                Page,
                criativos.label("creatives"),
                ativos.label("active_ads"),
                func.max(Creative.last_seen_at).label("last_seen"),
                array_agg(
                    aggregate_order_by(Creative.id, Creative.score.desc(), Creative.id.desc())
                )[1].label("top_id"),
            )
        )
        .where(*conds)
        .group_by(Page.id)
    )
    total = db.execute(
        select(func.count()).select_from(
            sensitive_from(select(Page.id)).where(*conds).group_by(Page.id).subquery()
        )
    ).scalar_one()
    linhas = db.execute(
        agrupado.order_by(*ordem, Page.id).limit(page_size).offset((page - 1) * page_size)
    ).all()
    if not linhas:
        return SensitiveAdvertiserList(items=[], total=total, page=page, page_size=page_size)

    ids = [r.Page.id for r in linhas]
    paises: dict[int, Counter[str]] = defaultdict(Counter)
    for page_id, lista in db.execute(
        sensitive_from(select(Creative.page_id, Creative.countries)).where(
            *conds, Creative.page_id.in_(ids)
        )
    ):
        paises[page_id].update(p for p in lista or [] if p != GLOBAL)
    miniaturas = _thumbs(db, [r.top_id for r in linhas])
    itens = [
        SensitiveAdvertiser(
            page=_page_ref(r.Page),
            sens_ads=int(r.Page.sens_ads or 0),
            sens_niches=list(r.Page.sens_niches or []),
            creatives=int(r.creatives),
            active_ads=int(r.active_ads or 0),
            countries=_frequent(paises[r.Page.id]),
            last_seen=r.last_seen,
            tracking=r.Page.tracking or "none",
            sens_promoted_at=r.Page.sens_promoted_at,
            competitor_id=r.Page.competitor_id,
            next_collect_at=r.Page.next_collect_at,
            top_creative_id=int(r.top_id),
            thumb_url=miniaturas.get(r.top_id),
        )
        for r in linhas
    ]
    return SensitiveAdvertiserList(items=itens, total=total, page=page, page_size=page_size)


# ------------------------------------------------------------------ ângulos


@router.get("/sensitive/angles", response_model=AngleList)
def list_sensitive_angles(
    filtros: SensitiveFilters = Depends(sensitive_filters),
    kinds: list[str] | None = Query(None),
    sort: Literal["criativos", "ativos", "crescimento", "novos"] = "criativos",
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Ranking dos conceitos (truques, produtos...) dos criativos filtrados."""
    tipos = [k.lower() for k in flatten(kinds)] or list(DEFAULT_ANGLE_KINDS)
    ruins = [k for k in tipos if k not in ANGLE_KINDS]
    if ruins:
        raise HTTPException(
            status_code=422,
            detail=f"Valor inválido em kinds: {', '.join(ruins)}. Use: {', '.join(ANGLE_KINDS)}.",
        )
    rotulos = _concept_labels(db)
    permitidos = sorted(c for c, (_r, kind, _n) in rotulos.items() if kind in tipos)
    if not permitidos:
        return AngleList(items=[], total=0)

    hoje = today()
    conds = filtros.conditions(hoje)
    cs = CreativeSensitive
    agora = tz_now()
    sete, catorze = agora - timedelta(days=7), agora - timedelta(days=14)
    base = (
        sensitive_from(
            select(
                func.unnest(cs.concepts).label("concept"),
                Creative.page_id.label("page_id"),
                Creative.active_ads.label("active_ads"),
                Creative.first_seen_at.label("first_seen"),
            )
        )
        .where(*conds, cs.concepts.overlap(permitidos))
        .subquery("b")
    )
    linhas = db.execute(
        select(
            base.c.concept,
            func.count().label("creatives"),
            func.coalesce(func.sum(base.c.active_ads), 0).label("active_ads"),
            func.count(distinct(base.c.page_id)).label("pages"),
            func.count().filter(base.c.first_seen >= sete).label("new_7d"),
            func.count()
            .filter(and_(base.c.first_seen >= catorze, base.c.first_seen < sete))
            .label("prev_7d"),
        )
        .where(base.c.concept.in_(permitidos))
        .group_by(base.c.concept)
    ).all()

    def crescimento(r) -> float | None:
        return round((r.new_7d - r.prev_7d) / r.prev_7d * 100, 1) if r.prev_7d else None

    chave = {
        "criativos": lambda r: (-r.creatives, -r.active_ads, r.concept),
        "ativos": lambda r: (-r.active_ads, -r.creatives, r.concept),
        "crescimento": lambda r: (
            crescimento(r) is None, -(crescimento(r) or 0), -r.new_7d, r.concept
        ),
        "novos": lambda r: (-r.new_7d, -r.creatives, r.concept),
    }[sort]
    escolhidos = sorted(linhas, key=chave)[:limit]
    if not escolhidos:
        return AngleList(items=[], total=0)

    nomes = [r.concept for r in escolhidos]
    por_pais: dict[str, Counter[str]] = defaultdict(Counter)
    sub = (
        sensitive_from(
            select(func.unnest(cs.concepts).label("concept"), Creative.countries.label("cc"))
        )
        .where(*conds, cs.concepts.overlap(nomes))
        .subquery("s")
    )
    pais_sub = (
        select(sub.c.concept, func.unnest(sub.c.cc).label("country"))
        .where(sub.c.concept.in_(nomes))
        .subquery("p")
    )
    for conceito, pais, n in db.execute(
        select(pais_sub.c.concept, pais_sub.c.country, func.count())
        .where(pais_sub.c.country != GLOBAL)
        .group_by(pais_sub.c.concept, pais_sub.c.country)
    ):
        por_pais[conceito][pais] += int(n)

    itens = []
    for r in escolhidos:
        rotulo, kind, nicho = rotulos.get(r.concept, (None, None, None))
        itens.append(
            AngleOut(
                concept=r.concept,
                label=rotulo or _fallback_label(r.concept),
                kind=kind,
                niche=nicho,
                creatives=int(r.creatives),
                active_ads=int(r.active_ads or 0),
                pages=int(r.pages),
                new_7d=int(r.new_7d),
                prev_7d=int(r.prev_7d),
                growth_7d_pct=crescimento(r),
                countries=[
                    CountryCount(country=p, creatives=n)
                    for p, n in sorted(por_pais[r.concept].items(), key=lambda kv: (-kv[1], kv[0]))
                ],
            )
        )
    return AngleList(items=itens, total=len(linhas))


# ------------------------------------------------------------------ lá fora x Brasil


@router.get("/sensitive/gaps", response_model=GapList)
def list_sensitive_gaps(
    status: list[str] | None = Query(None),
    niche: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    examples: int = Query(3, ge=0, le=10),
    db: Session = Depends(get_db),
):
    """A visão "Lá fora × Brasil" (`concept_markets`, ver `lexicon/concepts.py`)."""
    situacoes = [s.lower() for s in flatten(status)]
    ruins = [s for s in situacoes if s not in gaps_mod.STATUSES]
    if ruins:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Valor inválido em status: {', '.join(ruins)}. "
                f"Use: {', '.join(gaps_mod.STATUSES)}."
            ),
        )
    hoje = today()
    filtro = situacoes or None
    nicho = niche.strip() if niche and niche.strip() else None
    total = len(gaps_mod.load_gaps(db, hoje, statuses=filtro, niche=nicho, examples=0))
    gaps = gaps_mod.load_gaps(
        db, hoje, statuses=filtro, niche=nicho, limit=limit, examples=examples
    )
    rotulos = _concept_labels(db)

    def rotulo(g) -> str:
        for c in [g.concept, *(g.members or [])]:
            if c in rotulos:
                return rotulos[c][0]
        return _fallback_label(g.concept)

    ids = sorted({i for g in gaps for i in g.examples or []})
    cartoes: dict[int, ExampleCard] = {}
    if ids:
        miniaturas = _thumbs(db, ids)
        for c, nome in db.execute(
            select(Creative, Page.name)
            .join(Page, Page.id == Creative.page_id)
            .where(Creative.id.in_(ids))
        ):
            cartoes[c.id] = ExampleCard(
                id=c.id,
                thumb_url=miniaturas.get(c.id),
                title=c.title,
                body_text=c.body_text,
                page_name=nome,
                countries=list(c.countries or []),
            )
    itens = [
        GapOut(
            **g.as_dict(),
            label=rotulo(g),
            example_cards=[cartoes[i] for i in g.examples or [] if i in cartoes],
        )
        for g in gaps
    ]
    return GapList(
        items=itens,
        total=total,
        updated_at=db.scalar(select(func.max(ConceptMarket.updated_at))),
    )


# ------------------------------------------------------------------ cobertura da coleta


def _niche_order(niche: str) -> tuple[int, int, str]:
    if niche in PRIORITY_NICHES:
        return (0, PRIORITY_NICHES.index(niche), niche)
    arvore = list(TREE_NICHES)
    return (1, arvore.index(niche), niche) if niche in arvore else (2, 0, niche)


@router.get("/sensitive/coverage", response_model=CoverageOut)
def sensitive_coverage(
    hours: int = Query(24, ge=1, le=720), db: Session = Depends(get_db)
):
    """Matriz nicho × país da coleta (`lexicon/coverage.py`)."""
    desde = tz_now() - timedelta(hours=hours)
    celulas = matrix(db, desde)
    return CoverageOut(
        since=desde,
        niches=sorted({c.niche for c in celulas}, key=_niche_order),
        countries=sorted({c.country for c in celulas}, key=lambda p: (p != "BR", p)),
        cells=[CoverageCell(**asdict(c)) for c in celulas],
    )


# ------------------------------------------------------------------ correção manual


@router.post("/sensitive/creatives/{creative_id}/feedback", response_model=SensitiveCard)
def sensitive_feedback(
    creative_id: int, body: FeedbackBody, db: Session = Depends(get_db)
):
    """Corrige a classificação; `method = manual` e a reclassificação automática não desfaz."""
    criativo = db.get(Creative, creative_id)
    if criativo is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    linha = db.get(CreativeSensitive, creative_id)
    nicho = body.niche.strip() if body.niche and body.niche.strip() else None
    sub = body.subniche.strip() if body.subniche and body.subniche.strip() else None
    conhecidos = lexicon_niches(db)
    if nicho is not None and nicho not in conhecidos:
        raise HTTPException(status_code=422, detail=f"Nicho desconhecido: {nicho}.")
    if sub is not None:
        if nicho is None:
            raise HTTPException(status_code=422, detail="Informe o nicho do subnicho.")
        if sub not in conhecidos[nicho]:
            raise HTTPException(
                status_code=422, detail=f"O subnicho {sub} não é do nicho {nicho}."
            )

    # "certo" num criativo sem nicho e "nicho_errado" precisam do nicho (confere antes de gravar)
    troca_nicho = body.verdict == "nicho_errado" or (
        body.verdict == "certo" and (linha is None or not linha.niches)
    )
    if troca_nicho and nicho is None:
        raise HTTPException(status_code=422, detail="Informe o nicho.")
    if linha is None:
        linha = CreativeSensitive(creative_id=creative_id, lexicon_version=get_version(db))
        db.add(linha)

    def vira_nicho() -> None:
        linha.niches = [nicho]
        linha.subniches = [sub] if sub else []
        linha.primary_niche = nicho
        linha.primary_subniche = sub
        linha.scores = {nicho: 1.0}

    if body.verdict == "nao_sensivel":
        linha.niches, linha.subniches = [], []
        linha.primary_niche = linha.primary_subniche = None
        linha.scores = {}
        linha.score = 0.0
        linha.status = "fora"
    else:
        if troca_nicho:
            vira_nicho()
        linha.score = 1.0
        linha.status = "sensivel"
    linha.method = MANUAL
    linha.user_verdict = body.verdict
    linha.classified_at = datetime.now(UTC)
    db.flush()
    refresh_pages(db, [criativo.page_id])
    if criativo.product_id is not None:
        refresh_products(db, [criativo.product_id])
    db.commit()
    clear_facets_cache()

    hoje = today()
    row = db.execute(_sensitive_select().where(Creative.id == creative_id)).first()
    return _mark_analysis(db, [_sensitive_card(db, row, hoje)])[0]
