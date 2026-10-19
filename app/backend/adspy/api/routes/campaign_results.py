"""Resultados reais de campanha: CRUD em `/campaign-results` (plano v4, T1).

Na criação, `predicted` guarda a foto do que o app previa para o produto naquele momento (nota,
confiança, veredito de regra, CPA máximo, CPA esperado, custo por venda e o cenário moderado).
Na leitura, CTR, CPC, CPM, CPA, conversão, ROAS e lucro são calculados e comparados com o
previsto. Ver [[auditoria-filtros-produtos]] §8.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.api.routes._opportunity import thresholds, verdict_of
from adspy.db import get_db
from adspy.models import CampaignResult, Creative, Product
from adspy.schemas.opportunity import (
    CampaignComparison,
    CampaignMetrics,
    CampaignResultIn,
    CampaignResultList,
    CampaignResultOut,
    CampaignResultPatch,
)
from adspy.scoring.opportunity import brl

router = APIRouter(tags=["resultados de campanha"])

MSG_NAO_ACHADO = "Resultado de campanha não encontrado."


def _div(a: float, b: float, fator: float = 1.0) -> float | None:
    return round(a / b * fator, 2) if b else None


def _f(v: Any) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def predicted_of(db: Session, p: Product | None) -> dict | None:
    """Foto do previsto para o produto agora (None sem produto)."""
    if p is None:
        return None
    pricing = p.pricing or {}
    custos = pricing.get("costs") or {}
    total = _f(pricing.get("total_cost"))
    reembolso = _f((custos.get("refund") or {}).get("value")) or 0.0
    veredito = verdict_of(p, thresholds(db))
    return {
        "opportunity": p.opportunity,
        "confidence": p.opp_confidence,
        "evidence_level": p.evidence_level,
        "verdict": veredito["verdict"] if veredito else None,
        "sale_price": pricing.get("sale_price"),
        "recommended_price": pricing.get("recommended_price"),
        "cpa_max": pricing.get("cpa_max"),
        "expected_cpa": pricing.get("expected_cpa"),
        # custo por venda sem o reembolso previsto (o reembolso real entra à parte)
        "unit_cost": round(total - reembolso, 2) if total is not None else None,
        "scenario": (pricing.get("scenarios") or {}).get("moderado"),
        "scored_at": p.opp_scored_at.isoformat() if p.opp_scored_at else None,
        "saved_at": datetime.now(UTC).isoformat(),
    }


def metrics_of(r: CampaignResult, predicted: dict | None) -> CampaignMetrics:
    gasto = float(r.spend_brl or 0)
    receita = float(r.revenue_brl or 0)
    vendas = int(r.conversions or 0)
    ticket = _div(receita, vendas)
    if r.refunds:
        reembolso = round(r.refunds * ticket, 2) if ticket is not None else None
    else:
        reembolso = 0.0
    lucro_ads = round(receita - (reembolso or 0) - gasto, 2)
    unitario = _f((predicted or {}).get("unit_cost"))
    custos = round(vendas * unitario, 2) if unitario is not None else None
    lucro = round(lucro_ads - custos, 2) if custos is not None else None
    return CampaignMetrics(
        ctr_pct=_div(r.clicks, r.impressions, 100),
        cpc=_div(gasto, r.clicks),
        cpm=_div(gasto, r.impressions, 1000),
        cpa=_div(gasto, vendas),
        conversion_pct=_div(vendas, r.clicks, 100),
        ticket=ticket,
        roas=_div(receita, gasto),
        refund_brl=reembolso,
        ad_profit=lucro_ads,
        product_costs=custos,
        profit=lucro,
        margin_pct=_div(lucro, receita, 100) if lucro is not None else None,
    )


def comparison_of(
    r: CampaignResult, m: CampaignMetrics, predicted: dict | None
) -> CampaignComparison:
    prev = predicted or {}
    cpa_max = _f(prev.get("cpa_max"))
    esperado = _f(prev.get("expected_cpa"))
    lucro_prev = _f((prev.get("scenario") or {}).get("profit"))
    vendas = int(r.conversions or 0)
    lucro_real = round(m.profit / vendas, 2) if m.profit is not None and vendas else None
    gasto = float(r.spend_brl or 0)

    if not predicted or cpa_max is None:
        return CampaignComparison(
            cpa_max=cpa_max, expected_cpa=esperado, predicted_profit_per_sale=lucro_prev,
            real_profit_per_sale=lucro_real, outcome="sem_dados",
            summary="Sem previsão guardada para comparar (produto sem conta de precificação).",
        )
    if m.cpa is None:
        if gasto > cpa_max:
            return CampaignComparison(
                cpa_max=cpa_max, cpa_within_max=False, expected_cpa=esperado,
                predicted_profit_per_sale=lucro_prev, outcome="pior",
                summary=(
                    f"Gastou {brl(gasto)} sem nenhuma venda: já passou do CPA máximo de "
                    f"{brl(cpa_max)}."
                ),
            )
        return CampaignComparison(
            cpa_max=cpa_max, expected_cpa=esperado, predicted_profit_per_sale=lucro_prev,
            outcome="sem_dados", summary="Ainda sem vendas para calcular o CPA.",
        )

    dentro = m.cpa <= cpa_max
    folga = round(cpa_max - m.cpa, 2)
    if lucro_real is not None and lucro_prev is not None and lucro_real >= lucro_prev and dentro:
        resultado = "melhor"
    elif dentro:
        resultado = "dentro"
    else:
        resultado = "pior"
    partes = [f"CPA real de {brl(m.cpa)} contra o máximo de {brl(cpa_max)}"]
    partes.append(
        f"sobraram {brl(folga)} por venda" if dentro else f"passou {brl(-folga)} por venda"
    )
    if lucro_real is not None and lucro_prev is not None:
        partes.append(
            f"lucro por venda de {brl(lucro_real)} (previsto {brl(lucro_prev)} no cenário moderado)"
        )
    return CampaignComparison(
        cpa_max=cpa_max,
        cpa_within_max=dentro,
        cpa_gap=folga,
        expected_cpa=esperado,
        predicted_profit_per_sale=lucro_prev,
        real_profit_per_sale=lucro_real,
        outcome=resultado,
        summary="; ".join(partes) + ".",
    )


def _out(r: CampaignResult, titulo: str | None) -> CampaignResultOut:
    m = metrics_of(r, r.predicted)
    return CampaignResultOut(
        id=r.id,
        name=r.name,
        product_id=r.product_id,
        product_title=titulo,
        creative_id=r.creative_id,
        started_on=r.started_on,
        ended_on=r.ended_on,
        spend_brl=float(r.spend_brl or 0),
        impressions=r.impressions,
        clicks=r.clicks,
        conversions=r.conversions,
        revenue_brl=float(r.revenue_brl or 0),
        refunds=r.refunds,
        notes=r.notes,
        predicted=r.predicted,
        metrics=m,
        comparison=comparison_of(r, m, r.predicted),
        created_at=r.created_at,
    )


def _one(db: Session, r: CampaignResult) -> CampaignResultOut:
    p = db.get(Product, r.product_id) if r.product_id else None
    return _out(r, p.title if p is not None else None)


def _get(db: Session, result_id: int) -> CampaignResult:
    r = db.get(CampaignResult, result_id)
    if r is None:
        raise HTTPException(status_code=404, detail=MSG_NAO_ACHADO)
    return r


def _check(dados: dict, db: Session) -> None:
    """Valida nome, datas e referências; completa o produto pelo criativo."""
    if "name" in dados:
        nome = " ".join((dados["name"] or "").split())
        if not nome:
            raise HTTPException(status_code=422, detail="Dê um nome para a campanha.")
        dados["name"] = nome
    if "notes" in dados:
        dados["notes"] = (dados["notes"] or "").strip() or None
    if dados.get("creative_id") is not None:
        c = db.get(Creative, dados["creative_id"])
        if c is None:
            raise HTTPException(status_code=422, detail="Criativo não encontrado.")
        if dados.get("product_id") is None and c.product_id is not None:
            dados["product_id"] = c.product_id
    if dados.get("product_id") is not None and db.get(Product, dados["product_id"]) is None:
        raise HTTPException(status_code=422, detail="Produto não encontrado.")


def _dates_ok(inicio, fim) -> None:
    if inicio is not None and fim is not None and fim < inicio:
        raise HTTPException(
            status_code=422, detail="A data de fim não pode ser antes da data de início."
        )


@router.get("/campaign-results", response_model=CampaignResultList)
def list_campaign_results(
    product_id: int | None = None,
    creative_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=100),
    db: Session = Depends(get_db),
):
    conds = []
    if product_id is not None:
        conds.append(CampaignResult.product_id == product_id)
    if creative_id is not None:
        conds.append(CampaignResult.creative_id == creative_id)
    total = db.execute(select(func.count(CampaignResult.id)).where(*conds)).scalar_one()
    rows = db.execute(
        select(CampaignResult, Product.title)
        .outerjoin(Product, Product.id == CampaignResult.product_id)
        .where(*conds)
        .order_by(
            CampaignResult.started_on.desc().nulls_last(),
            CampaignResult.created_at.desc(),
            CampaignResult.id.desc(),
        )
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return CampaignResultList(
        items=[_out(r, titulo) for r, titulo in rows], total=total, page=page, page_size=page_size
    )


@router.post("/campaign-results", response_model=CampaignResultOut, status_code=201)
def create_campaign_result(body: CampaignResultIn, db: Session = Depends(get_db)):
    """Grava o resultado e a foto do previsto do produto agora (`predicted`)."""
    dados = body.model_dump()
    _check(dados, db)
    _dates_ok(dados.get("started_on"), dados.get("ended_on"))
    p = db.get(Product, dados["product_id"]) if dados.get("product_id") else None
    for chave in ("spend_brl", "revenue_brl"):
        dados[chave] = Decimal(str(dados[chave]))
    r = CampaignResult(**dados, predicted=predicted_of(db, p))
    db.add(r)
    db.commit()
    db.refresh(r)
    return _one(db, r)


@router.get("/campaign-results/{result_id}", response_model=CampaignResultOut)
def get_campaign_result(result_id: int, db: Session = Depends(get_db)):
    return _one(db, _get(db, result_id))


@router.patch("/campaign-results/{result_id}", response_model=CampaignResultOut)
def patch_campaign_result(
    result_id: int, body: CampaignResultPatch, db: Session = Depends(get_db)
):
    """Corrige números ou dados da campanha. O previsto guardado na criação não muda."""
    campos = body.model_dump(exclude_unset=True)
    if not campos:
        raise HTTPException(status_code=422, detail="Informe pelo menos um campo para alterar.")
    r = _get(db, result_id)
    for obrigatorio in (
        "name", "spend_brl", "impressions", "clicks", "conversions", "revenue_brl", "refunds",
    ):
        if obrigatorio in campos and campos[obrigatorio] is None:
            raise HTTPException(status_code=422, detail=f"O campo {obrigatorio} não pode ser nulo.")
    _check(campos, db)
    _dates_ok(campos.get("started_on", r.started_on), campos.get("ended_on", r.ended_on))
    for chave in ("spend_brl", "revenue_brl"):
        if chave in campos:
            campos[chave] = Decimal(str(campos[chave]))
    for campo, valor in campos.items():
        setattr(r, campo, valor)
    db.commit()
    db.refresh(r)
    return _one(db, r)


@router.delete("/campaign-results/{result_id}", status_code=204)
def delete_campaign_result(result_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, result_id))
    db.commit()
    return None
