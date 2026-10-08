"""Assinaturas de tecnologia editáveis (`/api/signatures`).

O `enrich` procura o `pattern` como trecho de texto (sem diferenciar maiúsculas de minúsculas)
no HTML ou na URL final; por isso o padrão NÃO é uma expressão regular e símbolos como `(` valem
como letras (`fbq(`, `gtag(`). Depois de criar, alterar ou apagar, o cache de assinaturas do
processo da API é invalidado; os processos de coleta releem a tabela em até 5 minutos.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.db import get_db
from adspy.enrich.signatures import CATEGORIES, PIXEL_CATEGORY, invalidate_signatures
from adspy.models import TechSignature
from adspy.schemas.signatures import (
    SignatureCreate,
    SignatureList,
    SignatureOut,
    SignaturePatch,
)

router = APIRouter(tags=["assinaturas"])

SIGNATURE_CATEGORIES = (*CATEGORIES, PIXEL_CATEGORY)
CATEGORY_LABELS = {
    "checkout": "Checkout",
    "info_platform": "Plataforma de infoproduto",
    "store_platform": "Plataforma de loja",
    "vsl_player": "Player de VSL",
    "pixel": "Pixel",
}
MATCH_IN = ("html", "url")

MSG_NAO_ACHADO = "Assinatura não encontrada."
MSG_DUPLICADA = "Já existe uma assinatura com esse nome."
MSG_CATEGORIA = "Categoria inválida. Use: " + ", ".join(SIGNATURE_CATEGORIES) + "."
MSG_MATCH_IN = "Onde procurar inválido. Use: " + ", ".join(MATCH_IN) + "."
MSG_NOME_VAZIO = "O nome da assinatura não pode ficar vazio."
MSG_PADRAO_VAZIO = "Informe o trecho a procurar."


def _out(s: TechSignature) -> SignatureOut:
    return SignatureOut(
        id=s.id, name=s.name, category=s.category, pattern=s.pattern, match_in=s.match_in,
        active=s.active,
    )


def _get(db: Session, signature_id: int) -> TechSignature:
    s = db.get(TechSignature, signature_id)
    if s is None:
        raise HTTPException(status_code=404, detail=MSG_NAO_ACHADO)
    return s


def _validate(name: str, category: str, pattern: str, match_in: str) -> tuple[str, str, str]:
    nome = " ".join(name.split())
    if not nome:
        raise HTTPException(status_code=422, detail=MSG_NOME_VAZIO)
    if category not in SIGNATURE_CATEGORIES:
        raise HTTPException(status_code=422, detail=MSG_CATEGORIA)
    if match_in not in MATCH_IN:
        raise HTTPException(status_code=422, detail=MSG_MATCH_IN)
    trecho = pattern.strip()
    if not trecho:
        raise HTTPException(status_code=422, detail=MSG_PADRAO_VAZIO)
    return nome, trecho, match_in


def _duplicate(
    db: Session, name: str, category: str, pattern: str, match_in: str, except_id: int | None
) -> bool:
    """Mesma assinatura (nome, categoria, trecho e onde procurar). Uma plataforma pode ter vários
    trechos, então só a repetição exata conta."""
    q = select(TechSignature.id).where(
        func.lower(TechSignature.name) == name.lower(),
        TechSignature.category == category,
        func.lower(TechSignature.pattern) == pattern.lower(),
        TechSignature.match_in == match_in,
    )
    if except_id is not None:
        q = q.where(TechSignature.id != except_id)
    return db.execute(q.limit(1)).first() is not None


@router.get("/signatures", response_model=SignatureList)
def list_signatures(
    category: str | None = Query(None), db: Session = Depends(get_db)
):
    q = select(TechSignature)
    if category:
        q = q.where(TechSignature.category == category)
    rows = db.execute(
        q.order_by(TechSignature.category, func.lower(TechSignature.name), TechSignature.id)
    ).scalars()
    return SignatureList(
        items=[_out(s) for s in rows],
        categories=list(SIGNATURE_CATEGORIES),
        category_labels=CATEGORY_LABELS,
        match_in_options=list(MATCH_IN),
    )


@router.post("/signatures", response_model=SignatureOut, status_code=201)
def create_signature(body: SignatureCreate, db: Session = Depends(get_db)):
    nome, trecho, onde = _validate(body.name, body.category, body.pattern, body.match_in)
    if _duplicate(db, nome, body.category, trecho, onde, None):
        raise HTTPException(status_code=409, detail=MSG_DUPLICADA)
    s = TechSignature(
        name=nome, category=body.category, pattern=trecho, match_in=onde, active=body.active
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    invalidate_signatures()
    return _out(s)


@router.patch("/signatures/{signature_id}", response_model=SignatureOut)
def patch_signature(signature_id: int, body: SignaturePatch, db: Session = Depends(get_db)):
    s = _get(db, signature_id)
    campos = body.model_dump(exclude_unset=True, exclude_none=True)
    nome, trecho, onde = _validate(
        campos.get("name", s.name),
        campos.get("category", s.category),
        campos.get("pattern", s.pattern),
        campos.get("match_in", s.match_in),
    )
    categoria = campos.get("category", s.category)
    if _duplicate(db, nome, categoria, trecho, onde, s.id):
        raise HTTPException(status_code=409, detail=MSG_DUPLICADA)
    s.name, s.category, s.pattern, s.match_in = nome, categoria, trecho, onde
    if "active" in campos:
        s.active = campos["active"]
    db.commit()
    db.refresh(s)
    invalidate_signatures()
    return _out(s)


@router.delete("/signatures/{signature_id}", status_code=204)
def delete_signature(signature_id: int, db: Session = Depends(get_db)):
    s = _get(db, signature_id)
    db.delete(s)
    db.commit()
    invalidate_signatures()
    return Response(status_code=204)
