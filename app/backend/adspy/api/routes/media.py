"""Miniatura sob demanda: a interface pede só a dos cartões que estão na tela."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from adspy.api.routes._shared import media_url
from adspy.db import get_db
from adspy.media.ensure import ensure_thumbs
from adspy.schemas.media import EnsureThumbsIn, EnsureThumbsOut

router = APIRouter(tags=["mídia"])


@router.post("/media/thumbs/ensure", response_model=EnsureThumbsOut)
def ensure_thumbs_route(body: EnsureThumbsIn, db: Session = Depends(get_db)) -> EnsureThumbsOut:
    """Enfileira a miniatura (prioridade alta) dos criativos pedidos que ainda não têm.

    Até 60 ids por chamada. Chamar de novo com os ids `pending` é seguro: a tarefa não duplica.
    """
    res = ensure_thumbs(db, body.creative_ids)
    db.commit()
    return EnsureThumbsOut(
        queued=res.queued,
        already_ok=res.already_ok,
        no_source=res.no_source,
        failed=res.failed,
        thumbs={cid: media_url(p) or "" for cid, p in res.thumbs.items()},
        pending=res.pending,
        unavailable=res.unavailable,
    )
