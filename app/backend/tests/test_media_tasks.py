"""Tarefas de mídia: fetch_media, make_storyboard, promote_media, cleanup_media (sem rede)."""

from __future__ import annotations

import io
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from PIL import Image
from sqlalchemy import select

from adspy.jobs import handlers
from adspy.jobs.scheduler import set_setting
from adspy.media import tasks as mt
from adspy.media.download import ProbeError
from adspy.media.storyboard import Frame
from adspy.media.thumbs import MediaExpiredError
from adspy.models import Ad, Creative, Job, MediaAsset, Page
from adspy.models.modeling import Collection, CollectionItem
from adspy.scoring.tasks import score_creatives

# ------------------------------------------------------------------ helpers


def png(w=1600, h=900, cor=(10, 120, 200)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), cor).save(buf, format="PNG")
    return buf.getvalue()


def _page(db, tracking="none", nome="Loja", pid=None) -> Page:
    p = Page(page_id=pid or f"pg-{nome}", name=nome, tracking=tracking)
    db.add(p)
    db.flush()
    return p


def _creative(db, page, chave="k1", raw=None, **kw) -> Creative:
    kw.setdefault("qualified", True)
    kw.setdefault("display_format", "video")
    c = Creative(creative_key=chave, page_id=page.id, destination="site", **kw)
    db.add(c)
    db.flush()
    if raw is not None:
        db.add(Ad(ad_archive_id=f"ad-{chave}", creative_id=c.id, page_id=page.id, raw=raw))
        db.flush()
    return c


def raw_video(hd="https://cdn/hd.mp4", sd="https://cdn/sd.mp4", preview="https://cdn/p.jpg"):
    return {"snapshot": {"videos": [{"video_hd_url": hd, "video_sd_url": sd,
                                      "video_preview_image_url": preview}]}}


def raw_imagens():
    return {"snapshot": {
        "images": [{"original_image_url": "https://cdn/i0.jpg"},
                   {"original_image_url": "https://cdn/i1.jpg"}],
        "cards": [{"original_image_url": "https://cdn/c0.jpg"}],
    }}


def jobs(db, kind=None) -> list[Job]:
    q = select(Job).order_by(Job.id)
    if kind:
        q = q.where(Job.kind == kind)
    return list(db.execute(q).scalars())


def assets(db, creative_id, kind=None) -> list[MediaAsset]:
    q = select(MediaAsset).where(MediaAsset.creative_id == creative_id).order_by(
        MediaAsset.kind, MediaAsset.position)
    if kind:
        q = q.where(MediaAsset.kind == kind)
    return list(db.execute(q).scalars())


@pytest.fixture
def midia(tmp_path, monkeypatch):
    """media_dir temporário e downloaders/ffprobe falsos; restaura tudo ao fim."""
    monkeypatch.setattr(mt.settings, "media_dir", str(tmp_path))
    chamadas = {"videos": [], "imagens": []}

    def baixa_video(url, dest, **kw):
        chamadas["videos"].append(url)
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(b"VIDEO" * 100)
        return 500

    def baixa_imagem(url):
        chamadas["imagens"].append(url)
        return png()

    monkeypatch.setattr(mt, "probe_video", lambda p: (12.5, 720, 1280))
    mt.set_file_downloader(baixa_video)
    mt.set_downloader(baixa_imagem)
    yield tmp_path, chamadas
    mt.set_file_downloader(None)
    mt.set_downloader(None)


# ------------------------------------------------------------------ fetch_media: vídeo


def test_fetch_media_baixa_video_hd_e_enfileira_storyboard(db_session, midia):
    base, chamadas = midia
    c = _creative(db_session, _page(db_session), raw=raw_video(), media_status="thumb")
    assert mt.fetch_media_creative(db_session, c.id) == "full"
    db_session.commit()

    assert chamadas["videos"] == ["https://cdn/hd.mp4"]  # SD nem foi tentado
    (v,) = assets(db_session, c.id, "video")
    assert v.status == "ok" and v.position == 0
    assert v.path == f"{c.id % 1000}/{c.id}/video-0.mp4"
    assert (base / v.path).is_file()
    assert (v.bytes, v.width, v.height, float(v.duration_s)) == (500, 720, 1280, 12.5)
    assert v.downloaded_at is not None
    db_session.refresh(c)
    assert c.media_status == "full"
    (job,) = jobs(db_session, "make_storyboard")
    assert job.payload == {"creative_id": c.id} and job.queue == "media"


def test_fetch_media_cai_para_sd_quando_hd_expira(db_session, midia):
    base, chamadas = midia

    def hd_expira(url, dest, **kw):
        chamadas["videos"].append(url)
        if url.endswith("hd.mp4"):
            raise MediaExpiredError(403, url)
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(b"SD")
        return 2

    mt.set_file_downloader(hd_expira)
    c = _creative(db_session, _page(db_session), raw=raw_video())
    assert mt.fetch_media_creative(db_session, c.id) == "full"
    assert chamadas["videos"] == ["https://cdn/hd.mp4", "https://cdn/sd.mp4"]


def test_fetch_media_usa_o_anuncio_mais_recente(db_session, midia):
    base, chamadas = midia
    c = _creative(db_session, _page(db_session), raw=raw_video("https://cdn/velho.mp4", None))
    db_session.add(Ad(ad_archive_id="ad-novo", creative_id=c.id, page_id=c.page_id,
                      raw=raw_video("https://cdn/novo.mp4", None),
                      last_seen_at=datetime.now(UTC) + timedelta(hours=1)))
    db_session.flush()
    mt.fetch_media_creative(db_session, c.id)
    assert chamadas["videos"] == ["https://cdn/novo.mp4"]


def test_fetch_media_nao_baixa_de_novo_video_ok(db_session, midia):
    base, chamadas = midia
    c = _creative(db_session, _page(db_session), raw=raw_video())
    mt.fetch_media_creative(db_session, c.id)
    mt.fetch_media_creative(db_session, c.id)
    assert chamadas["videos"] == ["https://cdn/hd.mp4"]


def test_fetch_media_video_expirado_em_pagina_acompanhada_espera_a_coleta(db_session, midia):
    base, chamadas = midia

    def expira(url, dest, **kw):
        raise MediaExpiredError(404, url)

    mt.set_file_downloader(expira)
    c = _creative(db_session, _page(db_session, "watch"), raw=raw_video(), media_status="thumb")
    assert mt.fetch_media_creative(db_session, c.id) == "expired"
    db_session.commit()
    (v,) = assets(db_session, c.id, "video")
    assert v.status == "expired" and v.path is None
    db_session.refresh(c)
    assert c.media_status == "thumb"  # continua elegível para a próxima promoção
    assert jobs(db_session, "collect_page") == []


def test_fetch_media_video_expirado_em_pagina_avulsa_pede_coleta_uma_vez(db_session, midia):
    def expira(url, dest, **kw):
        raise MediaExpiredError(403, url)

    mt.set_file_downloader(expira)
    pg = _page(db_session, "none")
    c = _creative(db_session, pg, raw=raw_video())
    agora = datetime.now(UTC)
    assert mt.fetch_media_creative(db_session, c.id) == "expired"
    db_session.commit()
    (job,) = jobs(db_session, "collect_page")
    assert job.queue == "collect"
    assert job.payload == {"page_id": pg.id, "manual": True}
    assert job.dedupe_key == f"collect_page:{pg.id}"
    assert job.run_after >= agora + timedelta(minutes=4)

    # a coleta rodou e o link continua o mesmo: não pede outra coleta (evita laço)
    job.status = "done"
    db_session.commit()
    assert mt.fetch_media_creative(db_session, c.id) == "expired"
    db_session.commit()
    assert len(jobs(db_session, "collect_page")) == 1


def test_fetch_media_manual_expirado_pede_coleta_e_uma_nova_tentativa(db_session, midia):
    def expira(url, dest, **kw):
        raise MediaExpiredError(410, url)

    mt.set_file_downloader(expira)
    c = _creative(db_session, _page(db_session, "watch"), raw=raw_video())
    mt.fetch_media_creative(db_session, c.id, manual=True)
    db_session.commit()
    assert len(jobs(db_session, "collect_page")) == 1
    (retry,) = jobs(db_session, "fetch_media")
    assert retry.payload == {"creative_id": c.id, "manual": True, "retry": True}
    assert retry.run_after > datetime.now(UTC) + timedelta(minutes=10)

    # a nova tentativa (retry=True) não agenda outra
    retry.status = "done"
    db_session.commit()
    mt.fetch_media_creative(db_session, c.id, manual=True, retry=True)
    db_session.commit()
    assert len(jobs(db_session, "fetch_media")) == 1


def test_fetch_media_erro_de_rede_marca_failed_e_relanca(db_session, midia):
    def cai(url, dest, **kw):
        raise httpx.ConnectTimeout("sem rede")

    mt.set_file_downloader(cai)
    c = _creative(db_session, _page(db_session), raw=raw_video())
    with pytest.raises(httpx.ConnectTimeout):
        mt.fetch_media_creative(db_session, c.id)
    db_session.rollback()  # o worker desfaz a sessão: o estado já deve estar commitado
    (v,) = assets(db_session, c.id, "video")
    assert v.status == "failed"


def test_fetch_media_video_ilegivel_vira_failed_e_apaga_o_arquivo(db_session, midia, monkeypatch):
    base, _ = midia

    def ilegivel(path):
        raise ProbeError("não é vídeo")

    monkeypatch.setattr(mt, "probe_video", ilegivel)
    c = _creative(db_session, _page(db_session), raw=raw_video(), media_status="thumb")
    assert mt.fetch_media_creative(db_session, c.id) == "failed"
    db_session.commit()
    (v,) = assets(db_session, c.id, "video")
    assert v.status == "failed"
    assert not list(base.rglob("video-0.mp4"))
    db_session.refresh(c)
    assert c.media_status == "failed"
    assert jobs(db_session, "make_storyboard") == []


# ------------------------------------------------------------------ fetch_media: imagens e cartões


def test_fetch_media_baixa_imagens_e_cards_em_webp_ate_1080(db_session, midia):
    base, chamadas = midia
    c = _creative(db_session, _page(db_session), raw=raw_imagens(), display_format="image")
    assert mt.fetch_media_creative(db_session, c.id) == "full"
    db_session.commit()

    imgs = assets(db_session, c.id, "image")
    cards = assets(db_session, c.id, "card")
    assert [(a.position, a.status) for a in imgs] == [(0, "ok"), (1, "ok")]
    assert [(a.position, a.status) for a in cards] == [(0, "ok")]
    assert imgs[1].path == f"{c.id % 1000}/{c.id}/image-1.webp"
    assert cards[0].path == f"{c.id % 1000}/{c.id}/card-0.webp"
    for a in imgs + cards:
        assert (base / a.path).is_file()
        assert (a.width, a.height) == (1080, 608)  # 1600x900 reduzido para 1080 de largura
        with Image.open(base / a.path) as im:
            assert im.format == "WEBP"
    assert jobs(db_session, "make_storyboard") == []  # só vídeo gera storyboard
    db_session.refresh(c)
    assert c.media_status == "full"


def test_fetch_media_imagem_invalida_marca_failed(db_session, midia):
    mt.set_downloader(lambda url: b"<html>oops</html>")
    c = _creative(db_session, _page(db_session), raw=raw_imagens(), media_status="thumb")
    assert mt.fetch_media_creative(db_session, c.id) == "failed"
    db_session.commit()
    db_session.refresh(c)
    assert c.media_status == "failed"


def test_fetch_media_sem_nada_para_baixar_e_failed(db_session, midia):
    c = _creative(db_session, _page(db_session), raw={"snapshot": {}})
    assert mt.fetch_media_creative(db_session, c.id) == "failed"
    assert mt.fetch_media_creative(db_session, 99999) == "missing"
    sem_anuncio = _creative(db_session, _page(db_session, nome="Z"), chave="k2")
    assert mt.fetch_media_creative(db_session, sem_anuncio.id) == "failed"


def test_handler_fetch_media_registrado(db_session, midia):
    c = _creative(db_session, _page(db_session), raw=raw_video())
    assert handlers.HANDLERS["fetch_media"] is mt.fetch_media
    handlers.HANDLERS["fetch_media"](db_session, {"creative_id": c.id, "manual": True})
    db_session.commit()
    db_session.refresh(c)
    assert c.media_status == "full"


# ------------------------------------------------------------------ make_storyboard


def test_make_storyboard_substitui_os_quadros(db_session, midia, monkeypatch):
    base, _ = midia
    c = _creative(db_session, _page(db_session), raw=raw_video())
    mt.fetch_media_creative(db_session, c.id)
    db_session.commit()

    def falso(video, out_dir, creative_id, **kw):
        quadros = []
        for i, t in enumerate((0.5, 1.5, 3.0, 6.0)):
            p = Path(out_dir) / f"storyboard-{i}.webp"
            p.write_bytes(b"W" * 10)
            quadros.append(Frame(i, t, p, 480, 270))
        return quadros

    monkeypatch.setattr(mt, "_make_storyboard_frames", falso)
    assert mt.make_storyboard_assets(db_session, c.id) == 4
    assert mt.make_storyboard_assets(db_session, c.id) == 4  # repetir não duplica
    db_session.commit()
    quadros = assets(db_session, c.id, "storyboard")
    assert [(a.position, float(a.time_s)) for a in quadros] == [
        (0, 0.5), (1, 1.5), (2, 3.0), (3, 6.0)]
    assert quadros[0].path == f"{c.id % 1000}/{c.id}/storyboard-0.webp"
    assert all(a.status == "ok" and (a.width, a.height) == (480, 270) for a in quadros)
    assert handlers.HANDLERS["make_storyboard"] is mt.make_storyboard


def test_make_storyboard_sem_video_nao_faz_nada(db_session, midia):
    c = _creative(db_session, _page(db_session))
    assert mt.make_storyboard_assets(db_session, c.id) == 0


# ------------------------------------------------------------------ promote_media


def _promover(db, ids):
    mt.promote_media_for(db, ids)
    db.commit()
    return sorted(j.payload["creative_id"] for j in jobs(db, "fetch_media"))


@pytest.fixture
def baixa_sozinho(db_session):
    """Liga `media_policy.auto_download` (o padrão é desligado: só a capa, vídeo pelo play)."""
    set_setting(db_session, "media_policy", {**mt.DEFAULT_MEDIA_POLICY, "auto_download": True})
    db_session.commit()


def test_promote_media_padrao_nao_baixa_nada_sozinho(db_session, midia):
    """Padrão (18/10/2026): nenhum vídeo entra na fila sozinho, nem campeão nem favorito."""
    pg = _page(db_session)
    campeao = _creative(db_session, pg, "a", raw=raw_video(), badge="campeao")
    favorito = _creative(db_session, pg, "b", raw=raw_video(), badge="teste", favorite=True)
    assert _promover(db_session, [campeao.id, favorito.id]) == []
    # política antiga gravada no banco, sem a chave: também vale desligado
    set_setting(db_session, "media_policy", {"max_gb": 50, "archive_min_badge": "teste",
                                             "watch_full_media": True})
    db_session.commit()
    assert _promover(db_session, [campeao.id, favorito.id]) == []


def test_promote_media_regras_de_selo_e_favorito_sem_watch(db_session, midia, baixa_sozinho):
    pg = _page(db_session)
    watch = _page(db_session, "watch", nome="W")
    teste = _creative(db_session, pg, "a", raw=raw_video(), badge="teste")
    validado = _creative(db_session, pg, "b", raw=raw_video(), badge="validado")
    campeao = _creative(db_session, pg, "c", raw=raw_video(), badge="campeao")
    ascensao = _creative(db_session, pg, "d", raw=raw_video(), badge="ascensao",
                         media_status="thumb")
    favorito = _creative(db_session, pg, "e", raw=raw_video(), badge="teste", favorite=True)
    de_watch = _creative(db_session, watch, "f", raw=raw_video(), badge="teste")
    nao_qualif = _creative(db_session, pg, "g", raw=raw_video(), badge="campeao",
                           qualified=False)
    ja_full = _creative(db_session, pg, "h", raw=raw_video(), badge="campeao",
                        media_status="full")
    falhou = _creative(db_session, pg, "i", raw=raw_video(), badge="campeao",
                       media_status="failed")
    todos = [teste, validado, campeao, ascensao, favorito, de_watch, nao_qualif, ja_full, falhou]

    ids = _promover(db_session, [c.id for c in todos])
    # página acompanhada com selo teste NÃO baixa: `watch_full_media` vem desligado
    assert ids == sorted(c.id for c in (validado, campeao, ascensao, favorito))
    for j in jobs(db_session, "fetch_media"):
        assert j.queue == "media" and j.priority == 30
        assert j.dedupe_key == f"fetch_media:{j.payload['creative_id']}"
    # repetir não duplica (dedupe)
    assert _promover(db_session, [c.id for c in todos]) == ids


def test_promote_media_pagina_watch_so_baixa_tudo_com_watch_full_media(db_session, midia):
    pg = _page(db_session)
    watch = _page(db_session, "watch", nome="W")
    de_watch = _creative(db_session, watch, "a", raw=raw_video(), badge="teste")
    avulso = _creative(db_session, pg, "b", raw=raw_video(), badge="teste")
    campeao_watch = _creative(db_session, watch, "c", raw=raw_video(), badge="campeao")
    todos = [de_watch.id, avulso.id, campeao_watch.id]

    # política sem a chave `watch_full_media`: vale desligado
    set_setting(db_session, "media_policy", {"max_gb": 50, "archive_min_badge": "validado",
                                             "auto_download": True})
    db_session.commit()
    assert _promover(db_session, todos) == [campeao_watch.id]

    set_setting(db_session, "media_policy", {"max_gb": 50, "archive_min_badge": "validado",
                                             "watch_full_media": True, "auto_download": True})
    db_session.commit()
    assert _promover(db_session, todos) == sorted([de_watch.id, campeao_watch.id])


def test_promote_media_usa_o_selo_minimo_da_configuracao(db_session, midia):
    pg = _page(db_session)
    validado = _creative(db_session, pg, "a", raw=raw_video(), badge="validado")
    ascensao = _creative(db_session, pg, "b", raw=raw_video(), badge="ascensao")
    campeao = _creative(db_session, pg, "c", raw=raw_video(), badge="campeao")
    set_setting(db_session, "media_policy", {"max_gb": 50, "archive_min_badge": "ascensao",
                                             "auto_download": True})
    db_session.commit()
    assert _promover(db_session, [validado.id, ascensao.id, campeao.id]) == sorted(
        [ascensao.id, campeao.id])


def test_promote_media_nao_repete_video_apagado_nem_link_expirado_igual(
    db_session, midia, baixa_sozinho
):
    pg = _page(db_session, "watch")
    set_setting(db_session, "media_policy", {"max_gb": 50, "archive_min_badge": "validado",
                                             "watch_full_media": True, "auto_download": True})
    apagado = _creative(db_session, pg, "a", raw=raw_video(), badge="teste",
                        media_status="thumb")
    db_session.add(MediaAsset(creative_id=apagado.id, kind="video", position=0,
                              status="deleted", path="x/video-0.mp4"))
    igual = _creative(db_session, pg, "b", raw=raw_video("https://cdn/velho.mp4", None),
                      badge="campeao")
    db_session.add(MediaAsset(creative_id=igual.id, kind="video", position=0,
                              status="expired", source_url="https://cdn/velho.mp4"))
    novo = _creative(db_session, pg, "c", raw=raw_video("https://cdn/novo.mp4", None),
                     badge="campeao")
    db_session.add(MediaAsset(creative_id=novo.id, kind="video", position=0,
                              status="expired", source_url="https://cdn/velho.mp4"))
    db_session.commit()
    assert _promover(db_session, [apagado.id, igual.id, novo.id]) == [novo.id]


def test_promote_media_video_apagado_volta_quando_o_criativo_sobe_de_selo(
    db_session, midia, baixa_sozinho
):
    pg = _page(db_session)
    c = _creative(db_session, pg, "a", raw=raw_video(), badge="validado", media_status="thumb")
    db_session.add(MediaAsset(creative_id=c.id, kind="video", position=0,
                              status="deleted", path="x/video-0.mp4"))
    db_session.commit()
    assert _promover(db_session, [c.id]) == [c.id]


def test_fetch_media_manual_baixa_qualquer_selo_e_fica_protegido_24h(db_session, midia):
    base, _ = midia
    pg = _page(db_session, "watch")
    c = _creative(db_session, pg, "a", raw=raw_video(), badge="teste", media_status="failed")
    db_session.add(MediaAsset(creative_id=c.id, kind="video", position=0,
                              status="deleted", path="x/video-0.mp4"))
    db_session.commit()
    assert mt.fetch_media_creative(db_session, c.id, manual=True) == "full"
    db_session.commit()
    db_session.refresh(c)
    (video,) = assets(db_session, c.id, "video")
    assert c.media_status == "full" and video.status == "ok"
    assert (base / video.path).is_file()
    # baixado agora: a limpeza não apaga nas próximas 24 h, nem com --all-candidates
    assert mt.cleanup_candidates(db_session) == []
    depois = datetime.now(UTC) + timedelta(hours=25)
    assert [a.id for a, _ in mt.cleanup_candidates(db_session, now=depois)] == [video.id]


def test_promote_media_reabre_miniatura_expirada_com_link_novo(db_session, midia):
    # sem `auto_download` de propósito: a miniatura é reaberta mesmo com o vídeo desligado
    raw = raw_video(preview="https://cdn/novo-preview.jpg")
    c = _creative(db_session, _page(db_session), raw=raw, badge="teste", media_status="failed")
    a = MediaAsset(creative_id=c.id, kind="thumb", position=0, status="expired",
                   source_url="https://cdn/velho-preview.jpg")
    db_session.add(a)
    db_session.commit()
    _promover(db_session, [c.id])
    db_session.refresh(a)
    assert (a.status, a.source_url) == ("pending", "https://cdn/novo-preview.jpg")
    (job,) = jobs(db_session, "fetch_thumb")
    assert job.payload == {"media_asset_id": a.id}


def test_promote_media_nao_mexe_na_miniatura_com_o_mesmo_link(db_session, midia):
    c = _creative(db_session, _page(db_session), raw=raw_video(), badge="teste")
    a = MediaAsset(creative_id=c.id, kind="thumb", position=0, status="expired",
                   source_url="https://cdn/p.jpg")
    db_session.add(a)
    db_session.commit()
    _promover(db_session, [c.id])
    db_session.refresh(a)
    assert a.status == "expired" and jobs(db_session, "fetch_thumb") == []


def test_handler_promote_media_registrado(db_session, midia, baixa_sozinho):
    c = _creative(db_session, _page(db_session), raw=raw_video(), badge="validado")
    assert handlers.HANDLERS["promote_media"] is mt.promote_media
    handlers.HANDLERS["promote_media"](db_session, {"creative_ids": [c.id]})
    db_session.commit()
    assert len(jobs(db_session, "fetch_media")) == 1


def test_badge_rank_segue_a_ordem_do_settings_meta():
    ordem = ["teste", "validado", "ascensao", "campeao"]
    assert [mt.badge_rank(b) for b in ordem] == [0, 1, 2, 3]
    assert mt.badge_rank("xyz") == -1 and mt.badge_rank(None) == -1


# ------------------------------------------------------------------ scoring -> promote_media


def test_score_creatives_enfileira_promote_media(db_session, midia):
    pg = _page(db_session)
    c1 = _creative(db_session, pg, "a", raw=raw_video(), start_date=date(2025, 1, 1))
    c2 = _creative(db_session, pg, "b", raw=raw_video(), media_status="full")  # já tem mídia
    c3 = _creative(db_session, pg, "c", raw=raw_video(), qualified=False)
    db_session.commit()
    score_creatives(db_session, {"creative_ids": [c1.id, c2.id, c3.id]})
    (job,) = jobs(db_session, "promote_media")
    assert job.queue == "media" and job.payload == {"creative_ids": [c1.id]}
    assert job.dedupe_key.startswith("promote_media:")
    # mesmo conjunto de novo: o dedupe segura
    score_creatives(db_session, {"creative_ids": [c1.id, c2.id, c3.id]})
    assert len(jobs(db_session, "promote_media")) == 1


def test_score_creatives_all_enfileira_promote_media(db_session, midia):
    c = _creative(db_session, _page(db_session), raw=raw_video())
    db_session.commit()
    score_creatives(db_session, {"all": True})
    (job,) = jobs(db_session, "promote_media")
    assert job.payload == {"creative_ids": [c.id]}


def test_nota_considera_replicacao_quando_ha_phash(db_session):
    from adspy.scoring.tasks import score_ids

    pg = _page(db_session)
    sem = _creative(db_session, pg, "a")
    com = _creative(db_session, pg, "b", media_phash="01" * 32, replicas=3)
    score_ids(db_session, [sem.id, com.id])

    def sinal(c):
        return next(s for s in c.score_breakdown["signals"] if s["key"] == "replication")

    assert sinal(sem)["available"] is False
    assert sinal(com)["available"] is True and sinal(com)["raw"] == 3


# ------------------------------------------------------------------ cleanup_media


def _video_ok(db, base, c, nbytes, nome=None):
    rel = f"{c.id % 1000}/{c.id}/video-0.mp4"
    (base / rel).parent.mkdir(parents=True, exist_ok=True)
    (base / rel).write_bytes(b"V")
    a = MediaAsset(creative_id=c.id, kind="video", position=0, path=rel, bytes=nbytes,
                   status="ok")
    db.add(a)
    c.media_status = "full"
    return a


def _pausado(db, pg, chave, dias, **kw):
    kw.setdefault("media_status", "full")
    return _creative(db, pg, chave, is_active=False,
                     inactive_since=date.today() - timedelta(days=dias), **kw)


def test_disk_usage_soma_so_videos_ok(db_session, midia):
    base, _ = midia
    pg = _page(db_session)
    a = _pausado(db_session, pg, "a", 100)
    b = _pausado(db_session, pg, "b", 100)
    _video_ok(db_session, base, a, 1000)
    x = _video_ok(db_session, base, b, 500)
    x.status = "deleted"
    db_session.add(MediaAsset(creative_id=a.id, kind="thumb", position=0, bytes=9999,
                              status="ok"))
    db_session.commit()
    assert mt.disk_usage_bytes(db_session) == 1000


def test_cleanup_media_dentro_do_limite_nao_apaga(db_session, midia):
    base, _ = midia
    c = _pausado(db_session, _page(db_session), "a", 100)
    a = _video_ok(db_session, base, c, 1000)
    db_session.commit()
    assert mt.cleanup_media_files(db_session) == 0  # limite padrão: 50 GB
    db_session.refresh(a)
    assert a.status == "ok" and (base / a.path).is_file()


GB = 1024**3


def _cenario_cota(db, base):
    """9 vídeos de 0,5 GB: 3 que a política deixa apagar e 6 protegidos."""
    pg = _page(db)
    elegiveis = {
        "pausado": _pausado(db, pg, "a", 3, score=90),
        "nota_baixa": _creative(db, pg, "b", media_status="full", score=10),
        "nota_alta": _creative(db, pg, "c", media_status="full", score=50),
    }
    protegidos = {
        "favorito": _pausado(db, pg, "d", 5, favorite=True),
        "campeao": _pausado(db, pg, "e", 5, peak_badge="campeao", badge="ex_campeao"),
        "validado": _creative(db, pg, "f", badge="validado", peak_badge="validado"),
        "pico_ascensao": _creative(db, pg, "g", badge="teste", peak_badge="ascensao"),
        "em_colecao": _pausado(db, pg, "h", 5),
        "recente": _pausado(db, pg, "i", 5),
    }
    col = Collection(name="Minha")
    db.add(col)
    db.flush()
    db.add(CollectionItem(collection_id=col.id, creative_id=protegidos["em_colecao"].id))
    todos = {**elegiveis, **protegidos}
    vids = {nome: _video_ok(db, base, c, GB // 2) for nome, c in todos.items()}
    vids["recente"].downloaded_at = datetime.now(UTC) - timedelta(hours=2)
    for nome in todos:
        if nome != "recente":
            vids[nome].downloaded_at = datetime.now(UTC) - timedelta(days=3)
    return elegiveis, protegidos, vids


def test_cleanup_candidatos_respeitam_a_politica_e_a_ordem(db_session, midia):
    base, _ = midia
    elegiveis, _protegidos, vids = _cenario_cota(db_session, base)
    db_session.commit()
    ordem = [a.id for a, _c in mt.cleanup_candidates(db_session)]
    # pausado primeiro; entre os ativos, a menor nota antes
    assert ordem == [vids["pausado"].id, vids["nota_baixa"].id, vids["nota_alta"].id]

    # baixar o selo mínimo para "ascensao" libera o criativo só "validado"
    set_setting(db_session, "media_policy", {"max_gb": 50, "archive_min_badge": "ascensao"})
    db_session.commit()
    ordem = [a.id for a, _c in mt.cleanup_candidates(db_session)]
    assert vids["validado"].id in ordem and vids["pico_ascensao"].id not in ordem
    assert len(ordem) == 4


def test_cleanup_media_apaga_os_elegiveis_ate_90_por_cento_do_limite(db_session, midia):
    base, _ = midia
    elegiveis, protegidos, vids = _cenario_cota(db_session, base)
    thumb = MediaAsset(creative_id=elegiveis["pausado"].id, kind="thumb", position=0,
                       status="ok", path="thumbs/t.webp", bytes=10)
    db_session.add(thumb)
    # 9 x 0,5 = 4,5 GB; limite 4,2 GB, alvo 3,78 GB: sem a folga bastaria 1, com ela vão 2
    set_setting(db_session, "media_policy", {"max_gb": 4.2, "archive_min_badge": "validado"})
    db_session.commit()

    resumo = mt.run_media_cleanup(db_session)
    db_session.commit()
    assert resumo["deleted"] == 2 and resumo["deleted_bytes"] == GB
    assert resumo["candidates"] == 3 and resumo["reached_target"] is True
    assert mt.disk_usage_bytes(db_session) == 7 * (GB // 2)
    for nome in ("pausado", "nota_baixa"):
        db_session.refresh(vids[nome])
        db_session.refresh(elegiveis[nome])
        assert vids[nome].status == "deleted"
        assert not (base / vids[nome].path).exists()
        assert elegiveis[nome].media_status == "thumb"
    for nome in ["nota_alta", *protegidos]:
        db_session.refresh(vids[nome])
        assert vids[nome].status == "ok" and (base / vids[nome].path).is_file(), nome
    db_session.refresh(thumb)
    assert thumb.status == "ok"  # miniatura nunca é apagada
    assert handlers.HANDLERS["cleanup_media"] is mt.cleanup_media


def test_cleanup_media_politica_que_protege_quase_tudo_apaga_so_o_permitido(db_session, midia):
    base, _ = midia
    _elegiveis, _protegidos, vids = _cenario_cota(db_session, base)
    set_setting(db_session, "media_policy", {"max_gb": 1, "archive_min_badge": "validado"})
    db_session.commit()
    resumo = mt.run_media_cleanup(db_session)
    db_session.commit()
    assert resumo["deleted"] == 3  # todos os elegíveis, e mesmo assim não cabe
    assert resumo["reached_target"] is False
    assert mt.disk_usage_bytes(db_session) == 6 * (GB // 2)


def test_cleanup_media_dry_run_nao_muda_nada(db_session, midia):
    base, _ = midia
    _elegiveis, _protegidos, vids = _cenario_cota(db_session, base)
    set_setting(db_session, "media_policy", {"max_gb": 4.2, "archive_min_badge": "validado"})
    db_session.commit()
    resumo = mt.run_media_cleanup(db_session, dry_run=True)
    assert resumo["dry_run"] is True and resumo["deleted"] == 2
    assert mt.cleanup_media_files(db_session, dry_run=True) == 2
    db_session.commit()
    for v in vids.values():
        db_session.refresh(v)
        assert v.status == "ok" and (base / v.path).is_file()
    assert mt.disk_usage_bytes(db_session) == 9 * (GB // 2)


def test_cleanup_media_all_candidates_simula_todos_sem_apagar(db_session, midia):
    base, _ = midia
    elegiveis, _protegidos, vids = _cenario_cota(db_session, base)
    db_session.commit()  # limite padrão de 50 GB: a cota sozinha não apagaria nada
    assert mt.run_media_cleanup(db_session, dry_run=True)["deleted"] == 0

    resumo = mt.run_media_cleanup(db_session, dry_run=True, all_candidates=True)
    assert resumo["all_candidates"] is True and resumo["dry_run"] is True
    assert resumo["deleted"] == 3 and resumo["deleted_bytes"] == 3 * (GB // 2)
    assert resumo["usage_after_bytes"] == 6 * (GB // 2)
    db_session.commit()
    for v in vids.values():
        db_session.refresh(v)
        assert v.status == "ok" and (base / v.path).is_file()
    assert mt.disk_usage_bytes(db_session) == 9 * (GB // 2)

    resumo = mt.run_media_cleanup(db_session, all_candidates=True)
    db_session.commit()
    assert resumo["deleted"] == 3
    for nome, c in elegiveis.items():
        db_session.refresh(vids[nome])
        db_session.refresh(c)
        assert vids[nome].status == "deleted" and c.media_status == "thumb"
    assert mt.disk_usage_bytes(db_session) == 6 * (GB // 2)


def test_cleanup_cmd_all_candidates_sem_apply_so_simula(monkeypatch):
    from contextlib import contextmanager

    from adspy.media import cleanup_cmd

    chamadas = {}

    class _Sessao:
        def rollback(self):
            chamadas["rollback"] = True

    @contextmanager
    def _scope():
        yield _Sessao()

    def _run(session, **kw):
        chamadas.update(kw)
        return {"deleted": 0}

    monkeypatch.setattr(cleanup_cmd, "session_scope", _scope)
    monkeypatch.setattr(cleanup_cmd, "run_media_cleanup", _run)
    cleanup_cmd.main(["--all-candidates", "--no-orphans"])
    assert chamadas == {"dry_run": True, "all_candidates": True, "rollback": True}


def test_cleanup_media_marca_video_sem_arquivo_como_failed(db_session, midia):
    base, _ = midia
    pg = _page(db_session)
    c = _creative(db_session, pg, "a", badge="campeao", peak_badge="campeao")
    v = _video_ok(db_session, base, c, 1000)
    outro = _creative(db_session, pg, "b")
    w = _video_ok(db_session, base, outro, 500)
    db_session.commit()
    (base / v.path).unlink()

    simulado = mt.run_media_cleanup(db_session, dry_run=True)
    assert simulado["missing_files"] == 1 and simulado["missing_bytes"] == 1000
    assert simulado["usage_before_bytes"] == 500
    db_session.refresh(v)
    assert v.status == "ok"

    resumo = mt.run_media_cleanup(db_session)
    db_session.commit()
    db_session.refresh(v)
    db_session.refresh(c)
    db_session.refresh(w)
    assert resumo["missing_files"] == 1 and resumo["deleted"] == 0
    assert v.status == "failed" and c.media_status == "thumb"
    assert w.status == "ok"
    assert mt.disk_usage_bytes(db_session) == 500


def test_orphan_files_conta_arquivos_sem_registro(db_session, midia):
    from adspy.media.cleanup_cmd import orphan_files

    base, _ = midia
    c = _creative(db_session, _page(db_session), "a")
    _video_ok(db_session, base, c, 1)
    db_session.commit()
    (base / "9" / "9").mkdir(parents=True)
    (base / "9" / "9" / "video-0.mp4").write_bytes(b"x" * 10)
    (base / "9" / "9" / "image-0.webp").write_bytes(b"y" * 5)
    (base / "products").mkdir()
    (base / "products" / "1.webp").write_bytes(b"z" * 7)  # de outra tabela: não é órfão
    orfaos = orphan_files(db_session, base)
    assert orfaos == {"files": 2, "bytes": 15, "videos": 1, "video_bytes": 10}
