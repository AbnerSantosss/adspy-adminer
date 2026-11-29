"""Prova de loja (`GET /store-proof/{domain}`, plano v6, E5).

Catálogo Shopify dos últimos 30 dias (produto novo, preço que mudou, variação que voltou ao
estoque) e posição na lista Tranco. É sinal, não número de vendas.
"""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.api.routes._shared import today
from adspy.db import get_db
from adspy.enrich.store_proof import store_proof
from adspy.ingest.destination import registrable_domain
from adspy.models import LandingPage
from adspy.schemas.store_proof import StoreProofOut

router = APIRouter(tags=["lojas"])

_DOMINIO_RE = re.compile(r"^[a-z0-9.-]{3,253}$")


@router.get("/store-proof/{domain}", response_model=StoreProofOut)
def get_store_proof(domain: str, db: Session = Depends(get_db)):
    dominio = domain.strip().lower().removeprefix("www.")
    if not _DOMINIO_RE.match(dominio) or "." not in dominio:
        raise HTTPException(status_code=422, detail="Domínio inválido.")
    base = registrable_domain(dominio) or dominio  # a landing guarda o domínio registrável
    plataforma = db.execute(
        select(LandingPage.store_platform)
        .where(LandingPage.domain == base, LandingPage.store_platform.is_not(None))
        .limit(1)
    ).scalar()
    return {**store_proof(db, dominio, today()), "platform": plataforma}
