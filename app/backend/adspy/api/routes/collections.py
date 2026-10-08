"""Coleções de criativos: cadastro, itens, lote e exportação das fichas."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from adspy.api.routes._shared import media_url
from adspy.api.routes.creatives import _card, _card_select, today
from adspy.db import get_db
from adspy.modeling.export_md import export_creative
from adspy.models import Collection, CollectionItem, Creative, MediaAsset
from adspy.schemas.collections import (
    CollectionDetail,
    CollectionExportOut,
    CollectionIn,
    CollectionItemOut,
    CollectionList,
    CollectionOut,
    CollectionPatch,
    ItemNote,
    ItemsBatch,
)

router = APIRouter(tags=["coleções"])

NOT_FOUND = "Coleção não encontrada."
DUPLICATE = "Já existe uma coleção com esse nome."
COVERS_MAX = 4


def _get(db: Session, collection_id: int) -> Collection:
    row = db.get(Collection, collection_id)
    if row is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return row


def _counts(db: Session, ids: list[int]) -> dict[int, int]:
    if not ids:
        return {}
    rows = db.execute(
        select(CollectionItem.collection_id, func.count())
        .where(CollectionItem.collection_id.in_(ids))
        .group_by(CollectionItem.collection_id)
    ).all()
    return {cid: n for cid, n in rows}


def _covers(db: Session, ids: list[int]) -> dict[int, list[str]]:
    """Até 4 miniaturas por coleção, dos itens adicionados mais recentemente."""
    if not ids:
        return {}
    rows = db.execute(
        select(CollectionItem.collection_id, MediaAsset.path)
        .join(
            MediaAsset,
            (MediaAsset.creative_id == CollectionItem.creative_id)
            & (MediaAsset.kind == "thumb")
            & (MediaAsset.position == 0)
            & (MediaAsset.status == "ok")
            & MediaAsset.path.is_not(None),
        )
        .where(CollectionItem.collection_id.in_(ids))
        .order_by(CollectionItem.added_at.desc(), CollectionItem.creative_id.desc())
    ).all()
    saida: dict[int, list[str]] = {}
    for cid, path in rows:
        lista = saida.setdefault(cid, [])
        if len(lista) < COVERS_MAX:
            lista.append(media_url(path))
    return saida


def _out(row: Collection, count: int, covers: list[str]) -> CollectionOut:
    return CollectionOut(
        id=row.id, name=row.name, notes=row.notes, created_at=row.created_at,
        count=count, covers=covers,
    )


def _name_taken(db: Session, name: str, except_id: int | None = None) -> bool:
    q = select(Collection.id).where(func.lower(Collection.name) == name.lower())
    if except_id is not None:
        q = q.where(Collection.id != except_id)
    return db.execute(q.limit(1)).first() is not None


@router.get("/collections", response_model=CollectionList)
def list_collections(db: Session = Depends(get_db)):
    rows = (
        db.execute(select(Collection).order_by(Collection.created_at.desc(), Collection.id.desc()))
        .scalars()
        .all()
    )
    ids = [r.id for r in rows]
    counts, covers = _counts(db, ids), _covers(db, ids)
    return CollectionList(
        items=[_out(r, counts.get(r.id, 0), covers.get(r.id, [])) for r in rows],
        total=len(rows),
    )


@router.post("/collections", response_model=CollectionOut, status_code=201)
def create_collection(body: CollectionIn, db: Session = Depends(get_db)):
    if _name_taken(db, body.name):
        raise HTTPException(status_code=409, detail=DUPLICATE)
    row = Collection(name=body.name, notes=body.notes)
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=DUPLICATE) from exc
    return _out(row, 0, [])


@router.get("/collections/{collection_id}", response_model=CollectionDetail)
def get_collection(collection_id: int, db: Session = Depends(get_db)):
    row = _get(db, collection_id)
    hoje = today()
    itens = db.execute(
        _card_select()
        .add_columns(CollectionItem.note, CollectionItem.added_at)
        .join(CollectionItem, CollectionItem.creative_id == Creative.id)
        .where(CollectionItem.collection_id == collection_id)
        .order_by(CollectionItem.added_at.desc(), Creative.id.desc())
    ).all()
    return CollectionDetail(
        id=row.id,
        name=row.name,
        notes=row.notes,
        created_at=row.created_at,
        count=len(itens),
        items=[
            CollectionItemOut(creative=_card(tuple(r)[:5], hoje), note=r[5], added_at=r[6])
            for r in itens
        ],
    )


@router.patch("/collections/{collection_id}", response_model=CollectionOut)
def patch_collection(collection_id: int, body: CollectionPatch, db: Session = Depends(get_db)):
    row = _get(db, collection_id)
    campos = body.model_dump(exclude_unset=True)
    if "name" in campos:
        nome = (campos["name"] or "").strip()
        if not nome:
            raise HTTPException(status_code=422, detail="O nome não pode ficar vazio.")
        if _name_taken(db, nome, except_id=collection_id):
            raise HTTPException(status_code=409, detail=DUPLICATE)
        row.name = nome
    if "notes" in campos:
        row.notes = campos["notes"]
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=DUPLICATE) from exc
    return _out(row, _counts(db, [row.id]).get(row.id, 0), _covers(db, [row.id]).get(row.id, []))


@router.delete("/collections/{collection_id}", status_code=204)
def delete_collection(collection_id: int, db: Session = Depends(get_db)):
    row = _get(db, collection_id)
    db.delete(row)
    db.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ itens


@router.put("/collections/{collection_id}/items/{creative_id}")
def put_item(
    collection_id: int,
    creative_id: int,
    body: ItemNote | None = None,
    db: Session = Depends(get_db),
):
    """Põe o criativo na coleção (idempotente). Com `note` no corpo, grava ou troca a nota."""
    _get(db, collection_id)
    if db.get(Creative, creative_id) is None:
        raise HTTPException(status_code=404, detail="Criativo não encontrado.")
    item = db.get(CollectionItem, (collection_id, creative_id))
    nota_enviada = body is not None and "note" in body.model_fields_set
    if item is None:
        db.add(
            CollectionItem(
                collection_id=collection_id,
                creative_id=creative_id,
                note=body.note if nota_enviada else None,
            )
        )
    elif nota_enviada:
        item.note = body.note
    db.commit()
    return {"ok": True}


@router.delete("/collections/{collection_id}/items/{creative_id}", status_code=204)
def delete_item(collection_id: int, creative_id: int, db: Session = Depends(get_db)):
    _get(db, collection_id)
    item = db.get(CollectionItem, (collection_id, creative_id))
    if item is not None:
        db.delete(item)
        db.commit()
    return Response(status_code=204)


@router.post("/collections/{collection_id}/items")
def add_items(collection_id: int, body: ItemsBatch, db: Session = Depends(get_db)):
    """Adiciona vários criativos de uma vez. Quem já está na coleção ou não existe é ignorado."""
    _get(db, collection_id)
    pedidos = list(dict.fromkeys(body.creative_ids))
    if not pedidos:
        return {"added": 0}
    existentes = set(
        db.execute(select(Creative.id).where(Creative.id.in_(pedidos))).scalars().all()
    )
    ids = [i for i in pedidos if i in existentes]
    if not ids:
        return {"added": 0}
    stmt = (
        pg_insert(CollectionItem)
        .values([{"collection_id": collection_id, "creative_id": i} for i in ids])
        .on_conflict_do_nothing()
        .returning(CollectionItem.creative_id)
    )
    novos = db.execute(stmt).scalars().all()
    db.commit()
    return {"added": len(novos)}


# ------------------------------------------------------------------ exportação


@router.post("/collections/{collection_id}/export", response_model=CollectionExportOut)
def export_collection(collection_id: int, db: Session = Depends(get_db)):
    """Gera a ficha `.md` de todos os criativos da coleção (síncrono)."""
    _get(db, collection_id)
    ids = (
        db.execute(
            select(CollectionItem.creative_id)
            .where(CollectionItem.collection_id == collection_id)
            .order_by(CollectionItem.added_at, CollectionItem.creative_id)
        )
        .scalars()
        .all()
    )
    paths: list[str] = []
    try:
        for creative_id in ids:
            paths.append(str(export_creative(db, creative_id).path))
    except OSError as exc:
        raise HTTPException(
            status_code=500, detail=f"Não foi possível gravar as fichas: {exc.strerror or exc}."
        ) from exc
    return CollectionExportOut(paths=paths, count=len(paths))
