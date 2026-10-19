"""Precificação: `GET/PUT /products/{id}/pricing` e `POST /pricing/simulate` (plano v4, T1).

O PUT troca os custos informados do produto (`products.pricing_input`, o que faltar vale o
padrão de `settings.pricing_defaults`) e recalcula na hora a conta e a nota de oportunidade.
O simulador não grava nada. Conta em `adspy.pricing.calc`; ver [[auditoria-filtros-produtos]].
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from adspy.api.routes._opportunity import (
    live_pricing,
    market_price_brl,
    pricing_defaults,
    sale_price_brl,
)
from adspy.api.routes.products import MSG_NAO_ACHADO
from adspy.db import get_db
from adspy.models import Product
from adspy.pricing import calc
from adspy.schemas.opportunity import PricingIn, PricingOut, SimulateIn, SimulateOut
from adspy.scoring.opportunity_tasks import score_product_ids

router = APIRouter(tags=["precificacao"])


def _get(db: Session, product_id: int) -> Product:
    p = db.get(Product, product_id)
    if p is None:
        raise HTTPException(status_code=404, detail=MSG_NAO_ACHADO)
    return p


def _out(db: Session, p: Product, pricing: dict) -> PricingOut:
    return PricingOut(
        product_id=p.id,
        price=float(p.price) if p.price is not None else None,
        currency=p.currency,
        price_brl=market_price_brl(db, p),
        inputs=dict(p.pricing_input or {}),
        defaults=pricing_defaults(db),
        pricing=pricing,
        opportunity=p.opportunity,
    )


@router.get("/products/{product_id}/pricing", response_model=PricingOut)
def get_pricing(product_id: int, db: Session = Depends(get_db)):
    """Conta de agora: custos informados + padrões em vigor."""
    p = _get(db, product_id)
    return _out(db, p, live_pricing(db, p))


@router.put("/products/{product_id}/pricing", response_model=PricingOut)
def put_pricing(product_id: int, body: PricingIn, db: Session = Depends(get_db)):
    """Troca os custos informados (`{}` volta tudo para o padrão) e recalcula na hora."""
    p = _get(db, product_id)
    p.pricing_input = body.model_dump(exclude_none=True)
    p.updated_at = func.now()
    db.flush()
    if p.hidden:
        # produto oculto não tem nota; a conta fica gravada mesmo assim
        p.pricing = live_pricing(db, p)
    else:
        score_product_ids(db, [p.id])
    db.commit()
    db.refresh(p)
    return _out(db, p, p.pricing or live_pricing(db, p))


@router.post("/pricing/simulate", response_model=SimulateOut)
def simulate_pricing(body: SimulateIn, db: Session = Depends(get_db)):
    """Conta avulsa, sem gravar. Com `product_id`, os campos do corpo vão por cima dos custos já
    informados no produto e, sem `sale_price_brl`, vale o preço do produto."""
    campos = body.model_dump(exclude_none=True, exclude={"product_id"})
    inputs = campos
    preco = body.sale_price_brl
    if body.product_id is not None:
        p = _get(db, body.product_id)
        inputs = {**(p.pricing_input or {}), **campos}
        preco = sale_price_brl(db, p, inputs)
    return SimulateOut(
        sale_price_brl=preco,
        inputs=inputs,
        pricing=calc.compute(preco, inputs, pricing_defaults(db)),
    )
