"""Para modelar (`GET /modelable`): criativos com alta chance de modelar e vender.

Junta dois sinais em uma nota de 0 a 100 (ver `[[aba-para-modelar]]` na wiki):

- **vende** (até 60 pontos): a nota do criativo, o selo, o crescimento medido e as réplicas;
- **dá para modelar** (até 40 pontos): formato, vídeo arquivado, transcrição, anatomia da IA,
  página de venda lida, preço e funil conhecidos, texto do anúncio.

Entra só criativo ativo, qualificado e não marcado como "não é campeão". Quando vários criativos
apontam para o mesmo produto, fica o de maior nota (um por produto), para a lista não repetir a
mesma oferta dez vezes.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import Integer, case, cast, func, or_, select
from sqlalchemy.orm import Session

from adspy.api.routes._creative_filters import growing_condition, offer_type_condition
from adspy.api.routes._shared import (
    country_condition,
    flatten,
    like_escape,
    market_codes,
    today,
)
from adspy.api.routes.creatives import _card_data, _card_select
from adspy.db import get_db
from adspy.models import Creative, CreativeAnalysis, LandingPage, Page
from adspy.schemas.modelable import ModelableCard, ModelableList, ModelingBreakdown

router = APIRouter(tags=["para modelar"])

SORTS = ("modeling", "score", "newest", "days")

# Pesos da nota (somam 100). Mudou aqui, mude a página `aba-para-modelar` da wiki.
PESO_NOTA = 0.35  # nota do criativo × 0,35 (até 35)
PESO_SELO = {"campeao": 15, "ascensao": 10, "validado": 6}
PESO_CRESCENDO = 5
PESO_REPLICAS = 5
MIN_REPLICAS = 2
PESO_FORMATO = {"video": 8, "image": 4}
PESO_VIDEO_ARQUIVADO = 8
PESO_TRANSCRICAO = 6
PESO_ANATOMIA = 4
PESO_PAGINA_LIDA = 5
PESO_PRECO = 3
PESO_FUNIL = 4
PESO_TEXTO = 2
MIN_TEXTO = 40

NOME_DO_SELO = {
    "campeao": "selo campeão", "ascensao": "selo em ascensão", "validado": "selo validado"
}


def _sale_points_sql():
    """Pontos de "vende", em SQL (para ordenar e filtrar no banco)."""
    selo = case(PESO_SELO, value=Creative.badge, else_=0)
    crescendo = case((growing_condition(), PESO_CRESCENDO), else_=0)
    replicas = case((Creative.replicas >= MIN_REPLICAS, PESO_REPLICAS), else_=0)
    return Creative.score * PESO_NOTA + selo + crescendo + replicas


def _modeling_points_sql():
    """Pontos de "dá para modelar", em SQL."""
    formato = case(PESO_FORMATO, value=func.lower(Creative.display_format), else_=0)
    video = case((Creative.media_status == "full", PESO_VIDEO_ARQUIVADO), else_=0)
    transcricao = case((CreativeAnalysis.transcript.is_not(None), PESO_TRANSCRICAO), else_=0)
    anatomia = case((CreativeAnalysis.anatomy.is_not(None), PESO_ANATOMIA), else_=0)
    pagina = case((LandingPage.status == "ok", PESO_PAGINA_LIDA), else_=0)
    preco = case((LandingPage.price.is_not(None), PESO_PRECO), else_=0)
    funil = case(
        (
            or_(
                LandingPage.store_platform.is_not(None),
                LandingPage.checkout.is_not(None),
                LandingPage.info_platform.is_not(None),
            ),
            PESO_FUNIL,
        ),
        else_=0,
    )
    texto = case(
        (func.length(func.coalesce(Creative.body_text, "")) >= MIN_TEXTO, PESO_TEXTO), else_=0
    )
    return formato + video + transcricao + anatomia + pagina + preco + funil + texto


def _ready_condition():
    """Pronto para modelar agora: vídeo arquivado no disco e já transcrito."""
    return (Creative.media_status == "full") & CreativeAnalysis.transcript.is_not(None)


def _breakdown(
    creative: Creative, landing: LandingPage | None, has_transcript: bool, has_anatomy: bool
) -> tuple[int, ModelingBreakdown]:
    """A mesma conta de `_sale_points_sql`/`_modeling_points_sql`, em Python, com os motivos."""
    motivos: list[str] = []
    faltas: list[str] = []
    venda = float(creative.score) * PESO_NOTA
    if creative.score >= 50:
        motivos.append(f"nota {int(creative.score)} no criativo")
    selo = PESO_SELO.get(creative.badge or "", 0)
    venda += selo
    if selo:
        motivos.append(NOME_DO_SELO[creative.badge])
    crescendo = (creative.growth_7d_pct or 0) > 0 or (creative.growth_72h_delta or 0) > 0
    if crescendo:
        venda += PESO_CRESCENDO
        motivos.append("variações crescendo")
    if creative.replicas >= MIN_REPLICAS:
        venda += PESO_REPLICAS
        motivos.append(f"{creative.replicas} anunciantes copiando")

    formato = (creative.display_format or "").lower()  # a Meta grava "VIDEO", "IMAGE"…
    modelagem = PESO_FORMATO.get(formato, 0)
    if formato == "video":
        motivos.append("é vídeo")
    if creative.media_status == "full":
        modelagem += PESO_VIDEO_ARQUIVADO
        motivos.append("vídeo arquivado")
    elif formato == "video":
        faltas.append("arquivar o vídeo")
    if has_transcript:
        modelagem += PESO_TRANSCRICAO
        motivos.append("transcrito")
    elif formato == "video":
        faltas.append("transcrever")
    if has_anatomy:
        modelagem += PESO_ANATOMIA
        motivos.append("anatomia pela IA")
    else:
        faltas.append("analisar com a IA")
    if landing is not None and landing.status == "ok":
        modelagem += PESO_PAGINA_LIDA
        motivos.append("página de venda lida")
    else:
        faltas.append("ler a página de venda")
    if landing is not None and landing.price is not None:
        modelagem += PESO_PRECO
        motivos.append("preço conhecido")
    funil = landing is not None and (
        landing.store_platform or landing.checkout or landing.info_platform
    )
    if funil:
        modelagem += PESO_FUNIL
        motivos.append("funil conhecido")
    if len(creative.body_text or "") >= MIN_TEXTO:
        modelagem += PESO_TEXTO
        motivos.append("texto do anúncio")

    total = max(0, min(100, round(venda + modelagem)))
    return total, ModelingBreakdown(
        sale=round(venda), modeling=int(modelagem), reasons=motivos, missing=faltas
    )


def _conditions(
    *,
    country: list[str],
    offer_type: str | None,
    format: list[str],
    q: str | None,
    min_days: int,
    ready: bool,
) -> list:
    conds = [
        Creative.is_active.is_(True),
        Creative.qualified.is_(True),
        Creative.not_champion.is_(False),
    ]
    paises = market_codes(country)
    if paises:
        conds.append(country_condition(Creative.countries, paises))
    if offer_type:
        cond = offer_type_condition(offer_type)
        if cond is not None:
            conds.append(cond)
    formatos = flatten(format)
    if formatos:
        conds.append(func.lower(Creative.display_format).in_([f.lower() for f in formatos]))
    if q and q.strip():
        for termo in q.lower().split():
            conds.append(Creative.search_text.like(f"%{like_escape(termo)}%", escape="\\"))
    if min_days > 0:
        conds.append(Creative.start_date <= today() - timedelta(days=min_days))
    if ready:
        conds.append(_ready_condition())
    return conds


def _ranked(conds: list, min_score: int):
    """Subconsulta: id, nota e posição dentro do produto (1 = melhor do produto)."""
    nota = cast(func.round(_sale_points_sql() + _modeling_points_sql()), Integer)
    base = (
        select(
            Creative.id.label("id"),
            nota.label("nota"),
            CreativeAnalysis.transcript.is_not(None).label("has_transcript"),
            CreativeAnalysis.anatomy.is_not(None).label("has_anatomy"),
            func.row_number()
            .over(
                partition_by=func.coalesce(Creative.product_id, -Creative.id),
                order_by=(nota.desc(), Creative.id),
            )
            .label("rn"),
        )
        .select_from(Creative)
        .join(Page, Page.id == Creative.page_id)
        .outerjoin(LandingPage, LandingPage.id == Creative.landing_page_id)
        .outerjoin(CreativeAnalysis, CreativeAnalysis.creative_id == Creative.id)
        .where(*conds)
    ).subquery("ranqueados")
    melhores = select(base).where(base.c.rn == 1)
    if min_score > 0:
        melhores = melhores.where(base.c.nota >= min_score)
    return melhores.subquery("melhores")


def _order_by(sort: str, melhores):
    match sort:
        case "score":
            return (Creative.score.desc(), melhores.c.nota.desc(), Creative.id.desc())
        case "newest":
            return (
                Creative.start_date.desc().nulls_last(), melhores.c.nota.desc(), Creative.id.desc()
            )
        case "days":
            return (
                Creative.start_date.asc().nulls_last(), melhores.c.nota.desc(), Creative.id.desc()
            )
        case _:
            return (melhores.c.nota.desc(), Creative.score.desc(), Creative.id.desc())


@router.get("/modelable", response_model=ModelableList)
def list_modelable(
    country: list[str] | None = Query(None, description="Mercado (país); vazio = todos"),
    offer_type: Literal["dropshipping", "infoproduto", "outros"] | None = None,
    format: list[str] | None = Query(None, description="video, image…"),
    q: str | None = None,
    min_days: int = Query(0, ge=0, description="Dias mínimos no ar"),
    min_score: int = Query(0, ge=0, le=100, description="Nota de modelagem mínima"),
    ready: bool = Query(False, description="Só os prontos agora (vídeo arquivado e transcrito)"),
    sort: Literal["modeling", "score", "newest", "days"] = "modeling",
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=100),
    db: Session = Depends(get_db),
) -> ModelableList:
    hoje = today()
    conds = _conditions(
        country=country or [], offer_type=offer_type, format=format or [], q=q,
        min_days=min_days, ready=ready,
    )
    melhores = _ranked(conds, min_score)
    total = db.execute(select(func.count()).select_from(melhores)).scalar_one()
    if ready:
        ready_total = total
    else:
        prontos = _ranked([*conds, _ready_condition()], min_score)
        ready_total = db.execute(select(func.count()).select_from(prontos)).scalar_one()

    rows = db.execute(
        _card_select()
        .join(melhores, melhores.c.id == Creative.id)
        .add_columns(melhores.c.has_transcript, melhores.c.has_anatomy)
        .order_by(*_order_by(sort, melhores))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items: list[ModelableCard] = []
    for row in rows:
        creative, _page, _product, landing, _thumb, has_transcript, has_anatomy = row
        nota, detalhe = _breakdown(creative, landing, bool(has_transcript), bool(has_anatomy))
        dados = _card_data(row[:5], hoje)
        dados["has_analysis"] = bool(has_anatomy)
        items.append(
            ModelableCard(
                **dados,
                modeling_score=nota,
                modeling_breakdown=detalhe,
                has_transcript=bool(has_transcript),
                ready=bool(has_transcript) and creative.media_status == "full",
            )
        )
    return ModelableList(
        items=items, total=total, ready_total=ready_total, page=page, page_size=page_size
    )
