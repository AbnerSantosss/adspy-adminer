"""Receitas de filtro: prontas (`builtin`) e salvas pelo usuário (`/api/saved-filters`).

`params` usa os mesmos nomes dos parâmetros de consulta de `GET /api/creatives`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.db import get_db
from adspy.models import SavedFilter
from adspy.schemas.saved_filters import (
    SCOPES,
    SavedFilterCreate,
    SavedFilterList,
    SavedFilterOut,
    SavedFilterPatch,
)
from adspy.seeds import data

router = APIRouter(tags=["receitas"])

MSG_NAO_ACHADO = "Receita não encontrada."
MSG_DUPLICADA = "Já existe uma receita com esse nome."
MSG_PRONTA_ALTERAR = "Receita pronta não pode ser alterada."
MSG_PRONTA_APAGAR = "Receita pronta não pode ser apagada."
MSG_NOME_VAZIO = "O nome da receita não pode ficar vazio."
MSG_ESCOPO = "Escopo inválido. Use: " + ", ".join(SCOPES) + "."


def _clean_name(name: str) -> str:
    limpo = " ".join(name.split())
    if not limpo:
        raise HTTPException(status_code=422, detail=MSG_NOME_VAZIO)
    return limpo


def _out(f: SavedFilter) -> SavedFilterOut:
    return SavedFilterOut(
        id=f.id, name=f.name, scope=f.scope, params=dict(f.params or {}), builtin=f.builtin
    )


def _get(db: Session, filter_id: int) -> SavedFilter:
    f = db.get(SavedFilter, filter_id)
    if f is None:
        raise HTTPException(status_code=404, detail=MSG_NAO_ACHADO)
    return f


def _name_taken(db: Session, scope: str, name: str, except_id: int | None = None) -> bool:
    q = select(SavedFilter.id).where(
        SavedFilter.scope == scope, func.lower(SavedFilter.name) == name.lower()
    )
    if except_id is not None:
        q = q.where(SavedFilter.id != except_id)
    return db.execute(q.limit(1)).first() is not None


def _sync_builtin_params(db: Session) -> None:
    """Receita pronta pertence ao código: se os `params` gravados ficaram diferentes dos atuais
    (ex.: nomes de filtro que mudaram), alinha com `seeds/data.py`."""
    atuais = {(f["scope"], f["name"]): f["params"] for f in data.SAVED_FILTERS}
    mudou = False
    for f in db.execute(select(SavedFilter).where(SavedFilter.builtin.is_(True))).scalars():
        novo = atuais.get((f.scope, f.name))
        if novo is not None and f.params != novo:
            f.params = novo
            mudou = True
    if mudou:
        db.commit()


@router.get("/saved-filters", response_model=SavedFilterList)
def list_filters(
    scope: str | None = Query(None, description="creatives ou products"),
    db: Session = Depends(get_db),
):
    if scope is not None and scope not in SCOPES:
        raise HTTPException(status_code=422, detail=MSG_ESCOPO)
    _sync_builtin_params(db)
    q = select(SavedFilter)
    if scope is not None:
        q = q.where(SavedFilter.scope == scope)
    rows = db.execute(
        q.order_by(SavedFilter.builtin.desc(), func.lower(SavedFilter.name), SavedFilter.id)
    ).scalars()
    return SavedFilterList(items=[_out(f) for f in rows])


@router.post("/saved-filters", response_model=SavedFilterOut, status_code=201)
def create_filter(body: SavedFilterCreate, db: Session = Depends(get_db)):
    if body.scope not in SCOPES:
        raise HTTPException(status_code=422, detail=MSG_ESCOPO)
    nome = _clean_name(body.name)
    if _name_taken(db, body.scope, nome):
        raise HTTPException(status_code=409, detail=MSG_DUPLICADA)
    f = SavedFilter(name=nome, scope=body.scope, params=body.params, builtin=False)
    db.add(f)
    db.commit()
    db.refresh(f)
    return _out(f)


@router.patch("/saved-filters/{filter_id}", response_model=SavedFilterOut)
def patch_filter(filter_id: int, body: SavedFilterPatch, db: Session = Depends(get_db)):
    f = _get(db, filter_id)
    if f.builtin:
        raise HTTPException(status_code=409, detail=MSG_PRONTA_ALTERAR)
    campos = body.model_dump(exclude_unset=True)
    if "name" in campos:
        if campos["name"] is None:
            raise HTTPException(status_code=422, detail=MSG_NOME_VAZIO)
        nome = _clean_name(campos["name"])
        if _name_taken(db, f.scope, nome, except_id=f.id):
            raise HTTPException(status_code=409, detail=MSG_DUPLICADA)
        f.name = nome
    if campos.get("params") is not None:
        f.params = campos["params"]
    db.commit()
    db.refresh(f)
    return _out(f)


@router.delete("/saved-filters/{filter_id}", status_code=204)
def delete_filter(filter_id: int, db: Session = Depends(get_db)):
    f = _get(db, filter_id)
    if f.builtin:
        raise HTTPException(status_code=409, detail=MSG_PRONTA_APAGAR)
    db.delete(f)
    db.commit()
    return Response(status_code=204)
