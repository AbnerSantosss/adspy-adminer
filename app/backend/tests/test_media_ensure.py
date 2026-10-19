"""Miniatura sob demanda (`POST /api/media/thumbs/ensure`): só dos criativos que estão na tela."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from adspy.media import ensure as me
from adspy.media import tasks as mt
from adspy.models import Ad, Creative, Job, MediaAsset, Page
from tests.test_media_tasks import png


def _page(db) -> Page:
    p = Page(page_id="pg-1", name="Loja", tracking="none")
    db.add(p)
    db.flush()
    return p


def _creative(db, page, chave, thumb="https://cdn/t.jpg", qualified=False) -> Creative:
    c = Creative(
        creative_key=chave, page_id=page.id, destination="site", qualified=qualified,
        display_format="image",
    )
    db.add(c)
    db.flush()
    raw = {"snapshot": {"images": [{"original_image_url": thumb}]}} if thumb else {"snapshot": {}}
    db.add(Ad(ad_archive_id=f"ad-{chave}", creative_id=c.id, page_id=page.id, raw=raw))
    db.flush()
    return c


def _thumb(db, cid) -> MediaAsset | None:
    return db.execute(
        select(MediaAsset).where(MediaAsset.creative_id == cid, MediaAsset.kind == "thumb")
    ).scalar_one_or_none()


def _jobs(db) -> list[Job]:
    return list(db.execute(select(Job).where(Job.kind == "fetch_thumb").order_by(Job.id)).scalars())


@pytest.fixture
def midia(tmp_path, monkeypatch):
    monkeypatch.setattr(mt.settings, "media_dir", str(tmp_path))
    monkeypatch.setattr(me.settings, "media_dir", str(tmp_path))
    mt.set_downloader(lambda url: png())
    yield tmp_path
    mt.set_downloader(None)


def test_cria_a_miniatura_do_nao_qualificado_e_enfileira_com_prioridade_alta(db_session, midia):
    pg = _page(db_session)
    c = _creative(db_session, pg, "a")
    res = me.ensure_thumbs(db_session, [c.id])
    assert (res.queued, res.already_ok, res.no_source, res.failed) == (1, 0, 0, 0)
    assert res.pending == [c.id]
    asset = _thumb(db_session, c.id)
    assert asset.status == "pending" and asset.source_url == "https://cdn/t.jpg"
    [job] = _jobs(db_session)
    assert job.priority == me.ENSURE_PRIORITY < 20
    assert job.dedupe_key == f"fetch_thumb:{asset.id}"
    assert job.queue == "media" and job.payload == {"media_asset_id": asset.id}


def test_pedir_de_novo_nao_duplica_a_tarefa(db_session, midia):
    pg = _page(db_session)
    c = _creative(db_session, pg, "a")
    me.ensure_thumbs(db_session, [c.id])
    res = me.ensure_thumbs(db_session, [c.id, c.id])
    assert res.pending == [c.id]
    assert len(_jobs(db_session)) == 1


def test_depois_do_download_devolve_o_endereco(db_session, midia):
    pg = _page(db_session)
    c = _creative(db_session, pg, "a")
    me.ensure_thumbs(db_session, [c.id])
    asset = _thumb(db_session, c.id)
    assert mt.fetch_thumb_asset(db_session, asset.id) == "ok"
    res = me.ensure_thumbs(db_session, [c.id])
    assert (res.queued, res.already_ok) == (0, 1)
    assert res.thumbs == {c.id: f"thumbs/{c.id}.webp"}
    assert db_session.get(Creative, c.id).media_status == "thumb"


def test_arquivo_sumido_do_disco_baixa_de_novo(db_session, midia):
    pg = _page(db_session)
    c = _creative(db_session, pg, "a")
    db_session.add(MediaAsset(
        creative_id=c.id, kind="thumb", position=0, source_url="https://cdn/t.jpg",
        status="ok", path=f"thumbs/{c.id}.webp",
    ))
    db_session.flush()
    res = me.ensure_thumbs(db_session, [c.id])
    assert res.queued == 1 and _thumb(db_session, c.id).status == "pending"


def test_sem_link_e_criativo_inexistente_contam_como_sem_fonte(db_session, midia):
    pg = _page(db_session)
    c = _creative(db_session, pg, "a", thumb=None)
    res = me.ensure_thumbs(db_session, [c.id, 999_999])
    assert (res.queued, res.no_source) == (0, 2)
    assert sorted(res.unavailable) == sorted([c.id, 999_999])
    assert _thumb(db_session, c.id) is None and _jobs(db_session) == []


def test_failed_nao_repete(db_session, midia):
    pg = _page(db_session)
    c = _creative(db_session, pg, "a")
    db_session.add(MediaAsset(
        creative_id=c.id, kind="thumb", position=0, source_url="https://cdn/velho.jpg",
        status="failed",
    ))
    db_session.flush()
    res = me.ensure_thumbs(db_session, [c.id])
    assert (res.queued, res.failed) == (0, 1) and res.unavailable == [c.id]
    assert _jobs(db_session) == []


def test_expirado_so_tenta_de_novo_com_link_diferente(db_session, midia):
    pg = _page(db_session)
    igual = _creative(db_session, pg, "igual", thumb="https://cdn/mesmo.jpg")
    novo = _creative(db_session, pg, "novo", thumb="https://cdn/novo.jpg")
    for c, url in ((igual, "https://cdn/mesmo.jpg"), (novo, "https://cdn/antigo.jpg")):
        db_session.add(MediaAsset(
            creative_id=c.id, kind="thumb", position=0, source_url=url, status="expired",
        ))
    db_session.flush()
    res = me.ensure_thumbs(db_session, [igual.id, novo.id])
    assert res.pending == [novo.id] and res.unavailable == [igual.id]
    assert _thumb(db_session, igual.id).status == "expired"
    t = _thumb(db_session, novo.id)
    assert t.status == "pending" and t.source_url == "https://cdn/novo.jpg"


def test_usa_o_link_do_anuncio_mais_recente(db_session, midia):
    pg = _page(db_session)
    c = _creative(db_session, pg, "a", thumb="https://cdn/velho.jpg")
    agora = datetime.now(UTC)
    db_session.execute(
        Ad.__table__.update().where(Ad.creative_id == c.id).values(
            last_seen_at=agora - timedelta(days=1)
        )
    )
    db_session.add(Ad(
        ad_archive_id="ad-a2", creative_id=c.id, page_id=pg.id, last_seen_at=agora,
        raw={"snapshot": {"images": [{"original_image_url": "https://cdn/novo.jpg"}]}},
    ))
    db_session.flush()
    me.ensure_thumbs(db_session, [c.id])
    assert _thumb(db_session, c.id).source_url == "https://cdn/novo.jpg"


def test_limite_de_ids_por_chamada(db_session, midia):
    res = me.ensure_thumbs(db_session, list(range(1, 200)))
    assert res.no_source == me.ENSURE_MAX_IDS


def test_rota(client, db_session, midia):
    pg = _page(db_session)
    a = _creative(db_session, pg, "a")
    b = _creative(db_session, pg, "b", thumb=None)
    db_session.commit()
    r = client.post("/api/media/thumbs/ensure", json={"creative_ids": [a.id, b.id]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["queued"] == 1 and body["no_source"] == 1 and body["already_ok"] == 0
    assert body["pending"] == [a.id] and body["unavailable"] == [b.id]

    asset = _thumb(db_session, a.id)
    mt.fetch_thumb_asset(db_session, asset.id)
    db_session.commit()
    r = client.post("/api/media/thumbs/ensure", json={"creative_ids": [a.id]})
    assert r.json()["thumbs"] == {str(a.id): f"/media/thumbs/{a.id}.webp"}

    r = client.post("/api/media/thumbs/ensure", json={"creative_ids": list(range(61))})
    assert r.status_code == 422
