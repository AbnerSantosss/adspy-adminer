"""Miniatura sob demanda: só dos criativos que estão na tela do usuário.

A ingestão cria a miniatura apenas dos criativos qualificados (`ingest/upsert.py`). Os demais
ficam sem linha em `media_assets`. Para não baixar milhares de imagens de uma vez, a interface
manda os ids dos cartões visíveis sem miniatura para `POST /api/media/thumbs/ensure`, e esta função:

- miniatura `ok` com arquivo no disco: devolve o endereço (`already_ok`);
- sem linha: cria a linha `thumb` (posição 0) com o link do anúncio mais recente e enfileira
  `fetch_thumb` com prioridade alta (`queued`);
- `pending`: enfileira de novo (o `dedupe_key` impede duplicar uma tarefa que já está na fila);
- `failed`: não repete (`failed`);
- `expired`: só ganha nova chance se o anúncio trouxe um link diferente; senão conta como `failed`;
- anúncio sem link de imagem: `no_source`.

O commit fica com quem chama.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.collector.parse import parse_ad
from adspy.config import settings
from adspy.jobs import queue
from adspy.models import Ad, Creative, MediaAsset

ENSURE_MAX_IDS = 60
ENSURE_PRIORITY = 5  # menor que o padrão da ingestão (20): o que está na tela vem primeiro
QUEUE_MEDIA = "media"


@dataclass
class EnsureResult:
    queued: int = 0
    already_ok: int = 0
    no_source: int = 0
    failed: int = 0
    thumbs: dict[int, str] = field(default_factory=dict)  # criativo -> caminho relativo
    pending: list[int] = field(default_factory=list)  # ainda baixando
    unavailable: list[int] = field(default_factory=list)  # sem fonte ou falha definitiva


def _latest_thumb_urls(session: Session, creative_ids: list[int]) -> dict[int, str | None]:
    """Link da miniatura do anúncio mais recente de cada criativo (uma consulta só)."""
    if not creative_ids:
        return {}
    rows = session.execute(
        select(Ad.creative_id, Ad.raw)
        .where(Ad.creative_id.in_(creative_ids))
        .distinct(Ad.creative_id)
        .order_by(Ad.creative_id, Ad.last_seen_at.desc().nulls_last(), Ad.id.desc())
    ).all()
    return {cid: parse_ad(raw or {}).thumb_url for cid, raw in rows}


def _enqueue(session: Session, asset_id: int) -> None:
    queue.enqueue(
        session, QUEUE_MEDIA, "fetch_thumb", {"media_asset_id": asset_id},
        dedupe_key=f"fetch_thumb:{asset_id}", priority=ENSURE_PRIORITY,
    )


def ensure_thumbs(
    session: Session,
    creative_ids: list[int],
    *,
    media_dir: Path | str | None = None,
) -> EnsureResult:
    """Garante a miniatura dos criativos pedidos (no máximo `ENSURE_MAX_IDS`). Sem commit."""
    ids = list(dict.fromkeys(int(i) for i in creative_ids))[:ENSURE_MAX_IDS]
    out = EnsureResult()
    if not ids:
        return out
    base = Path(media_dir or settings.media_dir)
    existentes = set(session.execute(select(Creative.id).where(Creative.id.in_(ids))).scalars())
    assets = {
        a.creative_id: a
        for a in session.execute(
            select(MediaAsset).where(
                MediaAsset.creative_id.in_(existentes),
                MediaAsset.kind == "thumb",
                MediaAsset.position == 0,
            )
        ).scalars()
    }

    precisa_link = [
        cid for cid in ids
        if cid in existentes
        and not (
            (a := assets.get(cid)) is not None
            and a.status == "ok" and a.path and (base / a.path).is_file()
        )
    ]
    links = _latest_thumb_urls(session, precisa_link)

    for cid in ids:
        if cid not in existentes:
            out.no_source += 1
            out.unavailable.append(cid)
            continue
        asset = assets.get(cid)
        link = links.get(cid)
        if asset is not None and asset.status == "ok" and asset.path:
            if (base / asset.path).is_file():
                out.already_ok += 1
                out.thumbs[cid] = asset.path
                continue
            # arquivo sumiu do disco: baixa de novo com o link mais novo que houver
            asset.status = "pending"
            if link:
                asset.source_url = link
        if asset is None:
            if not link:
                out.no_source += 1
                out.unavailable.append(cid)
                continue
            asset = MediaAsset(
                creative_id=cid, kind="thumb", position=0, source_url=link, status="pending"
            )
            session.add(asset)
            session.flush()
        elif asset.status == "failed":
            out.failed += 1
            out.unavailable.append(cid)
            continue
        elif asset.status == "expired":
            if not link or link == asset.source_url:
                out.failed += 1
                out.unavailable.append(cid)
                continue
            asset.source_url = link
            asset.status = "pending"
        elif not asset.source_url:
            if not link:
                out.no_source += 1
                out.unavailable.append(cid)
                continue
            asset.source_url = link
        session.flush()
        _enqueue(session, asset.id)
        out.queued += 1
        out.pending.append(cid)
    return out
