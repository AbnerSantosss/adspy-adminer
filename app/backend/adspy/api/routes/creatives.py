"""Criativos: grade, dossiê, edição (`PATCH`) e ações (arquivar mídia, analisar página de venda)."""

from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import BigInteger, case, cast, func, or_, select
from sqlalchemy.orm import Session

from adspy.api.routes._ai_http import BLOCKING_ERRORS, ai_http_error
from adspy.api.routes._creative_filters import (
    QUICK_TAB_RESET,
    QUICK_TABS,
    CreativeFilters,
    creative_filters,
)
from adspy.api.routes._sensitive_query import sensitive_info
from adspy.api.routes._shared import (
    MANUAL_PRIORITY,
    enqueue_manual,
    funnel_of,
    landing_info,
    media_url,
    today,
)
from adspy.api.routes._shared import flatten as _flatten  # noqa: F401  (usado por outras rotas)
from adspy.api.routes._shared import like_escape as _like_escape  # noqa: F401
from adspy.db import get_db
from adspy.ingest.destination import host_of, registrable_domain
from adspy.jobs.queue import enqueue
from adspy.markets import MARKET_CODES
from adspy.modeling import llm
from adspy.modeling.transcribe import has_archived_video
from adspy.modeling.verdict import verdicts_for
from adspy.models import (
    Ad,
    Collection,
    CollectionItem,
    Creative,
    CreativeAnalysis,
    CreativeSensitive,
    CreativeSnapshot,
    Job,
    LandingPage,
    MediaAsset,
    Page,
    Product,
)
from adspy.schemas.creatives import (
    AdOut,
    AnalysisOut,
    AnalyzeBody,
    CollectionRef,
    CreativeCard,
    CreativeDetail,
    CreativeFull,
    CreativeList,
    CreativePatch,
    EuReach,
    MediaOut,
    ModelingVerdict,
    PageFull,
    PageRef,
    ProductFull,
    ProductRef,
    ReachInfo,
    SnapshotOut,
    TabCounts,
)
from adspy.schemas.keywords import JobQueued

router = APIRouter(tags=["criativos"])

SORTS = (
    "score", "newest", "days", "active_ads", "replicas", "growth", "impressions", "eu_reach",
)
SIDE_LIMIT = 24
ADS_LIMIT = 500


def _card_select():
    """SELECT base dos cartões: criativo + página + produto + página de venda + miniatura."""
    return (
        select(Creative, Page, Product, LandingPage, MediaAsset.path)
        .join(Page, Page.id == Creative.page_id)
        .outerjoin(Product, Product.id == Creative.product_id)
        .outerjoin(LandingPage, LandingPage.id == Creative.landing_page_id)
        .outerjoin(
            MediaAsset,
            (MediaAsset.creative_id == Creative.id)
            & (MediaAsset.kind == "thumb")
            & (MediaAsset.position == 0)
            & (MediaAsset.status == "ok")
            & MediaAsset.path.is_not(None),
        )
    )


def _card_data(row, hoje: date) -> dict:
    creative, page, product, landing, thumb_path = row
    return {
        "id": creative.id,
        "creative_key": creative.creative_key,
        "page": PageRef(
            id=page.id,
            page_id=page.page_id,
            name=page.name,
            like_count=page.like_count,
            categories=list(page.categories or []),
        ),
        "product": (
            ProductRef(
                id=product.id,
                title=product.title,
                domain=product.domain,
                price=float(product.price) if product.price is not None else None,
                currency=product.currency,
                checkout=landing.checkout if landing is not None else None,
                temperature=float(product.temperature),
                image_url=media_url(product.image_path),
            )
            if product is not None
            else None
        ),
        "display_format": creative.display_format,
        "body_text": creative.body_text,
        "title": creative.title,
        "cta_text": creative.cta_text,
        "link_url": creative.link_url,
        "destination": creative.destination,
        "domain": registrable_domain(host_of(creative.link_url)),
        "qualified": creative.qualified,
        "countries": list(creative.countries or []),
        "start_date": creative.start_date,
        "days_active": (
            max((hoje - creative.start_date).days, 0) if creative.start_date else None
        ),
        "is_active": creative.is_active,
        "ended_at": creative.inactive_since,
        "active_ads": creative.active_ads,
        "peak_active_ads": creative.peak_active_ads,
        "replicas": creative.replicas,
        "score": float(creative.score),
        "badge": creative.badge,
        "confidence": creative.confidence,
        "peak_badge": creative.peak_badge,
        "score_breakdown": creative.score_breakdown or {},
        "favorite": creative.favorite,
        "not_champion": creative.not_champion,
        "thumb_url": media_url(thumb_path),
        "media_status": creative.media_status,
        "has_video": creative.media_status == "full",
        "funnel": funnel_of(landing),
        "first_seen_at": creative.first_seen_at,
        "last_seen_at": creative.last_seen_at,
        "growth_7d_pct": (
            float(creative.growth_7d_pct) if creative.growth_7d_pct is not None else None
        ),
        "growth_72h_delta": creative.growth_72h_delta,
        "impressions_text": creative.impressions_text,
        "impressions_index": creative.impressions_index,
        "language": creative.language,
        "landing_url": (
            (landing.final_url or landing.first_url) if landing is not None else None
        ) or creative.link_url,
        "landing_status": landing.status if landing is not None else None,
        "price_note": landing.price_note if landing is not None else None,
        "category": creative.category,
        "is_noise": creative.is_noise,
        "opportunity": product.opportunity if product is not None else None,
        "price_brl": (
            float(product.price_brl)
            if product is not None and product.price_brl is not None
            else None
        ),
        "evidence_level": product.evidence_level if product is not None else None,
    }


def _card(row, hoje: date) -> CreativeCard:
    return CreativeCard(**_card_data(row, hoje))


def _mark_verdict(db: Session, cards: list[CreativeCard]) -> list[CreativeCard]:
    """Preenche o veredito de modelagem nos cartões, com uma consulta só."""
    vereditos = verdicts_for(db, [c.id for c in cards])
    for c in cards:
        v = vereditos.get(c.id)
        c.verdict = ModelingVerdict(**v) if v else None
    return cards


def _mark_analysis(db: Session, cards: list[CreativeCard]) -> list[CreativeCard]:
    """Preenche `has_analysis` (anatomia gravada) e o veredito de modelagem nos cartões, com
    uma consulta para cada."""
    if not cards:
        return cards
    _mark_verdict(db, cards)
    feitos = set(
        db.execute(
            select(CreativeAnalysis.creative_id).where(
                CreativeAnalysis.creative_id.in_([c.id for c in cards]),
                CreativeAnalysis.anatomy.is_not(None),
            )
        ).scalars()
    )
    for c in cards:
        c.has_analysis = c.id in feitos
    return cards


def _order_by(sort: str):
    match sort:
        case "newest":
            return (
                Creative.start_date.desc().nulls_last(),
                Creative.first_seen_at.desc(),
                Creative.id.desc(),
            )
        case "days":
            return (Creative.start_date.asc().nulls_last(), Creative.score.desc(), Creative.id)
        case "active_ads":
            return (Creative.active_ads.desc(), Creative.score.desc(), Creative.id.desc())
        case "replicas":
            return (Creative.replicas.desc(), Creative.score.desc(), Creative.id.desc())
        case "growth":
            # só crescimento de verdade puxa para cima; quem caiu, ficou igual ou ainda não tem
            # foto vai junto para o fim, pela nota
            subiu_7d = case((Creative.growth_7d_pct > 0, Creative.growth_7d_pct))
            subiu_72h = case((Creative.growth_72h_delta > 0, Creative.growth_72h_delta))
            return (
                subiu_7d.desc().nulls_last(),
                subiu_72h.desc().nulls_last(),
                Creative.score.desc(),
                Creative.id.desc(),
            )
        case "impressions":
            return (
                Creative.impressions_index.desc().nulls_last(),
                Creative.score.desc(),
                Creative.id.desc(),
            )
        case "eu_reach":
            alcance = (
                select(func.max(cast(Ad.eu_reach["total"].as_string(), BigInteger)))
                .where(Ad.creative_id == Creative.id, Ad.eu_reach.is_not(None))
                .correlate(Creative)
                .scalar_subquery()
            )
            return (alcance.desc().nulls_last(), Creative.score.desc(), Creative.id.desc())
        case _:  # score
            return (Creative.score.desc(), Creative.id.desc())


def _count(db: Session, conds: list) -> int:
    return db.execute(
        select(func.count(Creative.id))
        .select_from(Creative)
        .join(Page, Page.id == Creative.page_id)
        .outerjoin(LandingPage, LandingPage.id == Creative.landing_page_id)
        .where(*conds)
    ).scalar_one()


@router.get("/creatives", response_model=CreativeList)
def list_creatives(
    filtros: CreativeFilters = Depends(creative_filters),
    sort: Literal[
        "score", "newest", "days", "active_ads", "replicas", "growth", "impressions", "eu_reach"
    ] = "score",
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=100),
    db: Session = Depends(get_db),
):
    hoje = today()
    conds = filtros.conditions(hoje)
    rows = db.execute(
        _card_select()
        .where(*conds)
        .order_by(*_order_by(sort))
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return CreativeList(
        items=_mark_analysis(db, [_card(r, hoje) for r in rows]),
        total=_count(db, conds),
        page=page,
        page_size=page_size,
    )


@router.get("/creatives/counts", response_model=TabCounts)
def creative_counts(
    filtros: CreativeFilters = Depends(creative_filters),
    db: Session = Depends(get_db),
):
    """Quantos criativos cada aba rápida tem, respeitando os filtros da linha 1 (mercado, tipo de
    oferta, formato, idioma e busca). A própria aba decide selo, situação e escala."""
    hoje = today()
    return TabCounts(
        counts={
            aba: _count(db, filtros.with_(**{**QUICK_TAB_RESET, **preset}).conditions(hoje))
            for aba, preset in QUICK_TABS.items()
        }
    )


def _get_card_row(db: Session, creative_id: int):
    return db.execute(_card_select().where(Creative.id == creative_id)).first()


def _detail_cards(db: Session, *where, hoje: date) -> list[CreativeCard]:
    rows = db.execute(
        _card_select()
        .where(*where)
        .order_by(Creative.score.desc(), Creative.id.desc())
        .limit(SIDE_LIMIT)
    ).all()
    return _mark_analysis(db, [_card(r, hoje) for r in rows])


def _reach_info(creative: Creative, page: Page, ads: list[Ad]) -> ReachInfo:
    """Junta o que a Meta publicou sobre alcance nos anúncios do criativo. Nada é estimado."""
    tempos = [a.total_active_time_s for a in ads if a.total_active_time_s]
    estimativas = [a.reach_estimate_text for a in ads if a.reach_estimate_text]
    confirmados = sorted({p for a in ads for p in (a.target_countries or []) if p})
    eu = None
    com_eu = [a.eu_reach for a in ads if isinstance(a.eu_reach, dict)]
    if com_eu:
        por_pais: dict[str, int] = {}
        por_idade: dict[str, dict[str, int]] = {}
        totais = []
        for bloco in com_eu:
            if isinstance(bloco.get("total"), int):
                totais.append(bloco["total"])
            for pais, n in (bloco.get("by_country") or {}).items():
                por_pais[pais] = max(por_pais.get(pais, 0), int(n or 0))
            for idade, generos in (bloco.get("by_age_gender") or {}).items():
                linha = por_idade.setdefault(idade, {})
                for genero, n in (generos or {}).items():
                    linha[genero] = max(linha.get(genero, 0), int(n or 0))
        eu = EuReach(
            # vale o maior anúncio em cada número: somar contaria a mesma pessoa de novo
            total=max(totais) if totais else None,
            by_country=por_pais,
            by_age_gender=por_idade,
            ads=len(com_eu),
        )
    return ReachInfo(
        impressions_text=creative.impressions_text,
        impressions_index=creative.impressions_index,
        ads_with_impressions=sum(1 for a in ads if a.impressions_index is not None),
        total_active_time_s=max(tempos) if tempos else None,
        reach_estimate_text=estimativas[0] if estimativas else None,
        page_like_count=page.like_count,
        confirmed_countries=[c for c in confirmados if c in MARKET_CODES or len(c) == 2],
        eu=eu,
    )


@router.get("/creatives/{creative_id}", response_model=CreativeDetail)
def get_creative(creative_id: int, db: Session = Depends(get_db)):
    hoje = today()
    row = _get_card_row(db, creative_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Criativo não encontrado.")
    creative, page, product, landing, _thumb = row
    analysis = db.get(CreativeAnalysis, creative.id)
    ads = list(
        db.execute(
            select(Ad)
            .where(Ad.creative_id == creative.id)
            .order_by(Ad.start_date.desc().nulls_last(), Ad.id.desc())
            .limit(ADS_LIMIT)
        ).scalars()
    )
    full = CreativeFull(
        **_card_data(row, hoje),
        has_analysis=bool(analysis is not None and analysis.anatomy),
        link_description=creative.link_description,
        caption=creative.caption,
        platforms=list(creative.platforms or []),
        media_cluster_id=creative.media_cluster_id,
        product_id=creative.product_id,
        landing_page_id=creative.landing_page_id,
    )

    medias = db.execute(
        select(MediaAsset)
        .where(MediaAsset.creative_id == creative.id)
        .order_by(MediaAsset.kind, MediaAsset.position)
    ).scalars()
    snapshots = db.execute(
        select(CreativeSnapshot)
        .where(CreativeSnapshot.creative_id == creative.id)
        .order_by(CreativeSnapshot.day)
    ).scalars()

    replicas = (
        _detail_cards(
            db,
            Creative.media_cluster_id == creative.media_cluster_id,
            Creative.id != creative.id,
            hoje=hoje,
        )
        if creative.media_cluster_id is not None
        else []
    )
    return CreativeDetail(
        creative=full,
        page=PageFull.model_validate(page),
        product=ProductFull.model_validate(product) if product is not None else None,
        landing_page=landing_info(landing),
        media=[
            MediaOut(
                id=m.id,
                kind=m.kind,
                position=m.position,
                url=media_url(m.path) if m.status == "ok" else None,
                source_url=m.source_url,
                status=m.status,
                width=m.width,
                height=m.height,
                bytes=m.bytes,
                duration_s=float(m.duration_s) if m.duration_s is not None else None,
                time_s=float(m.time_s) if m.time_s is not None else None,
                downloaded_at=m.downloaded_at,
            )
            for m in medias
        ],
        snapshots=[SnapshotOut(day=s.day, is_active=s.is_active, active_ads=s.active_ads)
                   for s in snapshots],
        analysis=AnalysisOut.model_validate(analysis) if analysis is not None else None,
        siblings=_detail_cards(
            db,
            # irmãos: mesmo produto (qualquer página) ou mesma página
            or_(
                Creative.page_id == creative.page_id,
                Creative.product_id == creative.product_id
                if creative.product_id is not None
                else False,
            ),
            Creative.id != creative.id,
            hoje=hoje,
        ),
        replicas=replicas,
        collections=[
            CollectionRef(id=cid, name=nome)
            for cid, nome in db.execute(
                select(Collection.id, Collection.name)
                .join(CollectionItem, CollectionItem.collection_id == Collection.id)
                .where(CollectionItem.creative_id == creative.id)
                .order_by(Collection.name, Collection.id)
            ).all()
        ],
        ads=[
            AdOut(
                ad_archive_id=a.ad_archive_id,
                start_date=a.start_date,
                end_date=a.end_date,
                is_active=a.is_active,
                impressions_text=a.impressions_text,
                total_active_time_s=a.total_active_time_s,
                target_countries=a.target_countries,
            )
            for a in ads
        ],
        reach=_reach_info(creative, page, ads),
        sensitive=sensitive_info(db, db.get(CreativeSensitive, creative.id)),
    )


@router.patch("/creatives/{creative_id}", response_model=CreativeCard)
def patch_creative(creative_id: int, body: CreativePatch, db: Session = Depends(get_db)):
    campos = body.model_dump(exclude_unset=True, exclude_none=True)
    if not campos:
        raise HTTPException(status_code=422, detail="Informe favorite ou not_champion.")
    creative = db.get(Creative, creative_id)
    if creative is None:
        raise HTTPException(status_code=404, detail="Criativo não encontrado.")
    for campo, valor in campos.items():
        setattr(creative, campo, valor)
    db.commit()
    row = _get_card_row(db, creative_id)
    return _card(row, today())


@router.post("/creatives/{creative_id}/archive", response_model=JobQueued)
def archive_creative(creative_id: int, db: Session = Depends(get_db)):
    """Baixa o vídeo (ou a imagem) do criativo agora, sem esperar a promoção automática.

    Vale para qualquer criativo, com qualquer selo e `media_status` (none, thumb, failed ou
    vídeo já apagado pela cota): é o "Baixar e assistir" do play. Se a promoção automática já
    tinha enfileirado o mesmo download e ele ainda espera, passa para a frente da fila e vira
    pedido manual (tenta de novo depois de uma coleta se o link tiver expirado).
    """
    if db.get(Creative, creative_id) is None:
        raise HTTPException(status_code=404, detail="Criativo não encontrado.")
    payload = {"creative_id": creative_id, "manual": True}
    out = enqueue_manual(
        db, "media", "fetch_media", payload, dedupe_key=f"fetch_media:{creative_id}"
    )
    if not out.queued and out.job_id is not None:
        job = db.get(Job, out.job_id)
        if job is not None and job.status == "pending":
            job.priority = min(job.priority, MANUAL_PRIORITY)
            job.payload = {**(job.payload or {}), **payload}
            db.commit()
    return out


@router.post("/creatives/{creative_id}/enrich", response_model=JobQueued)
def enrich_creative_landing(creative_id: int, db: Session = Depends(get_db)):
    """Reanalisa a página de venda do criativo (checkout, plataformas, preço)."""
    creative = db.get(Creative, creative_id)
    if creative is None:
        raise HTTPException(status_code=404, detail="Criativo não encontrado.")
    if creative.landing_page_id is None:
        raise HTTPException(
            status_code=409, detail="Este criativo ainda não tem página de venda para analisar."
        )
    lp = creative.landing_page_id
    return enqueue_manual(
        db, "enrich", "enrich_landing", {"landing_page_id": lp, "force": True},
        dedupe_key=f"enrich_landing:{lp}",
    )


@router.post("/creatives/{creative_id}/transcribe", response_model=JobQueued)
def transcribe_creative_route(creative_id: int, db: Session = Depends(get_db)):
    """Transcreve (local, sem IA paga) o vídeo arquivado do criativo."""
    if db.get(Creative, creative_id) is None:
        raise HTTPException(status_code=404, detail="Criativo não encontrado.")
    if not has_archived_video(db, creative_id):
        raise HTTPException(status_code=409, detail="Arquive o vídeo antes de transcrever.")
    return enqueue_manual(
        db, "analyze", "transcribe", {"creative_id": creative_id},
        dedupe_key=f"transcribe:{creative_id}",
    )


@router.post("/creatives/{creative_id}/analyze", response_model=JobQueued)
def analyze_creative_route(
    creative_id: int,
    body: AnalyzeBody | None = Body(default=None),
    db: Session = Depends(get_db),
):
    """Gera a anatomia do criativo com IA. 409 se a IA está desligada ou o teto foi atingido."""
    if db.get(Creative, creative_id) is None:
        raise HTTPException(status_code=404, detail="Criativo não encontrado.")
    try:
        llm.check_available(db, task="anatomy")
    except BLOCKING_ERRORS as exc:
        raise ai_http_error(exc) from exc
    payload: dict = {"creative_id": creative_id}
    if body is not None and body.force:
        payload["force"] = True
    job = enqueue(
        db, "analyze", "analyze_creative", payload,
        dedupe_key=f"analyze:{creative_id}", priority=MANUAL_PRIORITY, max_attempts=2,
    )
    if job is not None:
        db.commit()
        return JobQueued(queued=True, job_id=job.id)
    db.rollback()
    existente = db.execute(
        select(Job.id)
        .where(Job.dedupe_key == f"analyze:{creative_id}", Job.status.in_(("pending", "running")))
        .order_by(Job.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    return JobQueued(queued=False, job_id=existente)
