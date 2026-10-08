"""Tarefas de mídia (plano-backend §9 e §10).

- `fetch_thumb`: baixa a miniatura de um `MediaAsset`, grava em WebP, calcula o pHash e agrupa;
- `fetch_media`: baixa o vídeo (HD, senão SD) ou as imagens/cartões do criativo;
- `make_storyboard`: quadros-chave do vídeo baixado;
- `promote_media`: decide quem merece mídia completa (selo, página `watch`, favorito);
- `cleanup_media`: respeita a cota de disco apagando vídeos antigos de criativos pausados;
- `phash_backfill`: pHash das miniaturas já baixadas, sem rede.

Contrato de `media_assets.kind` (position, caminho relativo ao `MEDIA_DIR`):
`thumb` (0, `thumbs/<id>.webp`), `video` (0, `<id%1000>/<id>/video-0.mp4`), `image` (0..n,
`image-<n>.webp`, até 1080 px), `card` (0..n, `card-<n>.webp`), `storyboard` (0..11,
`storyboard-<n>.webp`, 480 px, com `time_s`). Status: pending, ok, expired, failed (e `deleted`
para vídeo apagado pela cota).
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Iterable
from datetime import timedelta
from pathlib import Path

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from adspy.collector.parse import parse_ad
from adspy.config import settings
from adspy.jobs import queue
from adspy.jobs.handlers import register
from adspy.jobs.scheduler import get_setting, local_day, utcnow
from adspy.media.download import (
    MediaTooLargeError,
    ProbeError,
    download_file,
    pick_card_urls,
    pick_image_urls,
    pick_video_urls,
    probe_video,
)
from adspy.media.paths import asset_relpath, media_base
from adspy.media.phash import backfill_phash, phash_and_cluster
from adspy.media.storyboard import make_storyboard as _make_storyboard_frames
from adspy.media.thumbs import (
    InvalidImageError,
    MediaExpiredError,
    download_image,
    make_thumb,
    store_thumb,
)
from adspy.modeling.transcribe import already_transcribed, enqueue_transcribe
from adspy.models import Ad, Creative, MediaAsset, Page
from adspy.models.modeling import CollectionItem
from adspy.settings_meta import BADGE_OPTIONS

log = logging.getLogger(__name__)

QUEUE_MEDIA = "media"
QUEUE_COLLECT = "collect"
FETCH_MEDIA_PRIORITY = 30
RECOLLECT_DELAY = timedelta(minutes=5)
MANUAL_RETRY_DELAY = timedelta(minutes=15)
IMAGE_WIDTH = 1080
CLEANUP_MIN_PAUSED_DAYS = 60
DEFAULT_MEDIA_POLICY = {"max_gb": 50, "archive_min_badge": "validado"}

Downloader = Callable[[str], bytes]
FileDownloader = Callable[..., int]

# Funções de download usadas pelos handlers. Os testes trocam por fakes (set_downloader).
_downloader: Downloader = download_image
_file_downloader: FileDownloader = download_file


def set_downloader(func_download: Downloader | None) -> None:
    """Troca a função de download de imagens (None volta à real). Uso: testes sem internet."""
    global _downloader
    _downloader = func_download or download_image


def set_file_downloader(func_download: FileDownloader | None) -> None:
    """Troca `download_file(url, dest)` usado para vídeos (None volta à real)."""
    global _file_downloader
    _file_downloader = func_download or download_file


def _set_creative_status(session: Session, creative_id: int, status: str) -> None:
    """`media_status` do criativo: 'thumb' ao dar certo; 'failed' só se ainda não há mídia."""
    creative = session.get(Creative, creative_id)
    if creative is None:
        return
    if status == "thumb":
        if creative.media_status != "full":
            creative.media_status = "thumb"
    elif creative.media_status in ("none", "failed"):
        creative.media_status = "failed"


# --------------------------------------------------------------------------- miniatura


def fetch_thumb_asset(
    session: Session,
    media_asset_id: int,
    *,
    download: Downloader | None = None,
    media_dir: Path | str | None = None,
) -> str:
    """Baixa e grava a miniatura. Devolve o status final do asset (ok, failed, expired, missing).

    - sucesso: path/bytes/width/height/downloaded_at, status 'ok', criativo com 'thumb', pHash
      calculado e criativo agrupado por imagem (`media_cluster_id`, `replicas`);
    - HTTP 403/404/410: 'expired', sem relançar (a próxima coleta traz link novo);
    - imagem inválida: 'failed', sem relançar (repetir não ajuda);
    - erro de rede ou HTTP 5xx/429: 'failed' gravado e a exceção é relançada para a fila
      reagendar. O commit acontece antes de relançar porque o worker desfaz a sessão em erro.
    """
    asset = session.get(MediaAsset, media_asset_id)
    if asset is None:
        log.warning("fetch_thumb: media_asset %s não existe mais; ignorado", media_asset_id)
        return "missing"
    base = Path(media_dir or settings.media_dir)
    if asset.status == "ok" and asset.path and (base / asset.path).is_file():
        return "ok"
    if not asset.source_url:
        asset.status = "failed"
        _set_creative_status(session, asset.creative_id, "failed")
        log.warning("fetch_thumb: asset %s sem source_url", asset.id)
        return "failed"

    baixar = download or _downloader
    try:
        data = baixar(asset.source_url)
        info = store_thumb(data, base, asset.creative_id, asset.position)
    except MediaExpiredError as exc:
        asset.status = "expired"
        _set_creative_status(session, asset.creative_id, "failed")
        log.info("fetch_thumb: link expirado no asset %s (HTTP %s)", asset.id, exc.status_code)
        return "expired"
    except InvalidImageError as exc:
        asset.status = "failed"
        _set_creative_status(session, asset.creative_id, "failed")
        log.warning("fetch_thumb: imagem inválida no asset %s: %s", asset.id, exc)
        return "failed"
    except httpx.HTTPError:
        asset.status = "failed"
        _set_creative_status(session, asset.creative_id, "failed")
        session.commit()
        raise

    asset.path = info.path
    asset.bytes = info.bytes
    asset.width = info.width
    asset.height = info.height
    asset.status = "ok"
    asset.downloaded_at = func.now()
    _set_creative_status(session, asset.creative_id, "thumb")
    log.info(
        "fetch_thumb: asset %s gravado em %s (%sx%s)", asset.id, info.path, info.width, info.height
    )
    if asset.kind == "thumb" and asset.position == 0:
        _hash_thumb(session, asset, base)
    return "ok"


def _hash_thumb(session: Session, asset: MediaAsset, base: Path) -> None:
    """pHash + cluster da miniatura recém-gravada. Falha aqui nunca derruba a miniatura."""
    creative = session.get(Creative, asset.creative_id)
    if creative is None or not asset.path:
        return
    try:
        cluster = phash_and_cluster(session, creative, (base / asset.path).read_bytes())
    except Exception as exc:  # o hash é um extra: miniatura já está gravada
        log.warning("pHash do criativo %s falhou: %s", asset.creative_id, exc)
        return
    if cluster is not None:
        log.info(
            "pHash: criativo %s no cluster %s (%s réplica(s))",
            creative.id, cluster, creative.replicas,
        )


@register("fetch_thumb")
def fetch_thumb(session: Session, payload: dict) -> None:
    """Handler da fila `media`: payload `{"media_asset_id": <id>}`."""
    fetch_thumb_asset(session, int(payload["media_asset_id"]))


@register("phash_backfill")
def phash_backfill(session: Session, payload: dict) -> None:
    """Handler da fila `media`: calcula o pHash das miniaturas já baixadas. Payload `{}`."""
    n = backfill_phash(session)
    log.info("phash_backfill: %s criativo(s) com hash", n)


# --------------------------------------------------------------------------- vídeo e imagens


def _latest_raw(session: Session, creative_id: int) -> dict | None:
    """`raw` do anúncio mais recente do criativo (os links da Meta mudam a cada coleta)."""
    return session.execute(
        select(Ad.raw)
        .where(Ad.creative_id == creative_id)
        .order_by(Ad.last_seen_at.desc(), Ad.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def _get_asset(session: Session, creative_id: int, kind: str, position: int) -> MediaAsset:
    asset = session.execute(
        select(MediaAsset).where(
            MediaAsset.creative_id == creative_id,
            MediaAsset.kind == kind,
            MediaAsset.position == position,
        )
    ).scalar_one_or_none()
    if asset is None:
        asset = MediaAsset(creative_id=creative_id, kind=kind, position=position)
        asset.status = "pending"
        session.add(asset)
        session.flush()
    return asset


class _Outcome:
    """Contagem do que aconteceu com os arquivos principais de um `fetch_media`."""

    def __init__(self) -> None:
        self.ok = 0
        self.expired = 0
        self.failed = 0
        self.same_expired_link = False  # o link expirado é o mesmo da tentativa anterior

    @property
    def total(self) -> int:
        return self.ok + self.expired + self.failed


def _file_ok(base: Path, asset: MediaAsset) -> bool:
    return asset.status == "ok" and bool(asset.path) and (base / asset.path).is_file()


def _fetch_video(
    session: Session,
    creative: Creative,
    urls: tuple[str | None, str | None, str | None],
    base: Path,
    out: _Outcome,
) -> bool:
    """Baixa o vídeo (HD; se falhar, SD). Devolve True quando acabou de baixar um vídeo novo."""
    hd, sd, _preview = urls
    asset = _get_asset(session, creative.id, "video", 0)
    if _file_ok(base, asset):
        out.ok += 1
        return False
    principal = hd or sd
    if asset.status == "expired" and asset.source_url == principal:
        out.same_expired_link = True
    asset.source_url = principal
    rel = asset_relpath(creative.id, "video", 0, "mp4")
    dest = base / rel
    erro_rede: httpx.HTTPError | None = None
    expirou = False
    tamanho = None
    for url in [u for u in (hd, sd) if u]:
        try:
            tamanho = _file_downloader(url, dest)
            break
        except MediaExpiredError as exc:
            expirou = True
            log.info("fetch_media: vídeo %s expirado (HTTP %s)", creative.id, exc.status_code)
        except MediaTooLargeError as exc:
            expirou = False
            log.warning("fetch_media: vídeo %s inutilizável: %s", creative.id, exc)
        except httpx.HTTPError as exc:
            erro_rede = exc
            expirou = False
            log.warning("fetch_media: vídeo %s falhou na rede: %s", creative.id, exc)
    if tamanho is None:
        if erro_rede is not None:
            asset.status = "failed"
            session.commit()  # o worker desfaz a sessão em erro: grava antes de relançar
            raise erro_rede
        asset.status = "expired" if expirou else "failed"
        if expirou:
            out.expired += 1
        else:
            out.failed += 1
        return False
    try:
        duracao, largura, altura = probe_video(dest)
    except ProbeError as exc:
        dest.unlink(missing_ok=True)
        asset.status = "failed"
        out.failed += 1
        log.warning("fetch_media: vídeo %s ilegível: %s", creative.id, exc)
        return False
    asset.path = rel
    asset.bytes = tamanho
    asset.width = largura
    asset.height = altura
    asset.duration_s = round(duracao, 2)
    asset.status = "ok"
    asset.downloaded_at = func.now()
    out.ok += 1
    log.info(
        "fetch_media: vídeo do criativo %s em %s (%.1fs, %sx%s, %s bytes)",
        creative.id, rel, duracao, largura, altura, tamanho,
    )
    return True


def _fetch_images(
    session: Session, creative: Creative, kind: str, urls: list[str], base: Path, out: _Outcome
) -> None:
    """Baixa cada imagem (`image` ou `card`) como WebP de até 1080 px."""
    baixar = _downloader
    for pos, url in enumerate(urls):
        asset = _get_asset(session, creative.id, kind, pos)
        if _file_ok(base, asset):
            out.ok += 1
            continue
        if asset.status == "expired" and asset.source_url == url:
            out.same_expired_link = True
        asset.source_url = url
        rel = asset_relpath(creative.id, kind, pos, "webp")
        try:
            data = baixar(url)
            info = make_thumb(data, base / rel, media_dir=base, width=IMAGE_WIDTH)
        except MediaExpiredError as exc:
            asset.status = "expired"
            out.expired += 1
            log.info("fetch_media: %s %s expirada (HTTP %s)", kind, pos, exc.status_code)
            continue
        except InvalidImageError as exc:
            asset.status = "failed"
            out.failed += 1
            log.warning(
                "fetch_media: %s %s do criativo %s inválida: %s", kind, pos, creative.id, exc
            )
            continue
        except httpx.HTTPError:
            asset.status = "failed"
            session.commit()
            raise
        asset.path = info.path
        asset.bytes = info.bytes
        asset.width = info.width
        asset.height = info.height
        asset.status = "ok"
        asset.downloaded_at = func.now()
        out.ok += 1


def _on_expired(
    session: Session, creative: Creative, *, manual: bool, retry: bool, same_link: bool
) -> None:
    """Link expirou: página acompanhada espera a próxima coleta; senão pede uma coleta avulsa."""
    page = session.get(Page, creative.page_id)
    if page is None:
        return
    if not manual and page.tracking in ("watch", "auto"):
        log.info(
            "fetch_media: criativo %s expirado; página '%s' (%s) traz link novo na próxima coleta",
            creative.id, page.name, page.tracking,
        )
        return
    if not manual and same_link:
        log.info(
            "fetch_media: criativo %s segue expirado com o mesmo link; sem nova coleta", creative.id
        )
        return
    agora = utcnow()
    queue.enqueue(
        session, QUEUE_COLLECT, "collect_page", {"page_id": page.id, "manual": True},
        dedupe_key=f"collect_page:{page.id}", run_after=agora + RECOLLECT_DELAY,
    )
    log.info("fetch_media: coleta avulsa da página '%s' pedida (link expirado)", page.name)
    if manual and not retry:
        # pedido do usuário: tenta de novo depois da coleta, uma única vez
        queue.enqueue(
            session, QUEUE_MEDIA, "fetch_media",
            {"creative_id": creative.id, "manual": True, "retry": True},
            dedupe_key=f"fetch_media_retry:{creative.id}", priority=FETCH_MEDIA_PRIORITY,
            run_after=agora + MANUAL_RETRY_DELAY,
        )


def fetch_media_creative(
    session: Session,
    creative_id: int,
    *,
    manual: bool = False,
    retry: bool = False,
    media_dir: Path | str | None = None,
) -> str:
    """Baixa a mídia completa do criativo. Devolve full, expired, failed ou missing.

    Vídeo: HD, com SD de reserva; sem vídeo: todas as imagens e cartões. Cada arquivo vira um
    `media_assets` (status ok/expired/failed). `media_status` do criativo:
    - 'full' quando o principal baixou (vídeo ou todas as imagens);
    - 'failed' em falha definitiva (arquivo inválido, nada para baixar);
    - inalterado quando só expirou (a próxima coleta traz link novo e `promote_media` retoma).
    """
    creative = session.get(Creative, creative_id)
    if creative is None:
        log.warning("fetch_media: criativo %s não existe mais; ignorado", creative_id)
        return "missing"
    raw = _latest_raw(session, creative_id)
    base = media_base(media_dir)
    out = _Outcome()
    novo_video = False

    videos = pick_video_urls(raw)
    if videos:
        novo_video = _fetch_video(session, creative, videos[0], base, out)
    else:
        imagens = pick_image_urls(raw)
        cartoes = pick_card_urls(raw)
        _fetch_images(session, creative, "image", imagens, base, out)
        _fetch_images(session, creative, "card", cartoes, base, out)

    if out.total > 0 and out.ok == out.total:
        creative.media_status = "full"
        status = "full"
    elif out.expired:
        status = "expired"
        _on_expired(
            session, creative, manual=manual, retry=retry, same_link=out.same_expired_link
        )
    else:
        creative.media_status = "failed"
        status = "failed"
        if out.total == 0:
            log.warning("fetch_media: criativo %s sem vídeo nem imagem para baixar", creative_id)

    if videos and status == "full":
        tem_quadros = session.execute(
            select(func.count())
            .select_from(MediaAsset)
            .where(
                MediaAsset.creative_id == creative_id,
                MediaAsset.kind == "storyboard",
                MediaAsset.status == "ok",
            )
        ).scalar_one()
        if novo_video or not tem_quadros:
            queue.enqueue(
                session, QUEUE_MEDIA, "make_storyboard", {"creative_id": creative_id},
                dedupe_key=f"make_storyboard:{creative_id}", priority=FETCH_MEDIA_PRIORITY,
            )
        # transcrição local (sem IA paga) para criativo com selo validado ou superior
        if badge_rank(creative.badge) >= badge_rank("validado") and not already_transcribed(
            session, creative_id
        ):
            enqueue_transcribe(session, creative_id)
    return status


@register("fetch_media")
def fetch_media(session: Session, payload: dict) -> None:
    """Handler da fila `media`: payload `{"creative_id": N, "manual"?: bool}`."""
    fetch_media_creative(
        session,
        int(payload["creative_id"]),
        manual=bool(payload.get("manual")),
        retry=bool(payload.get("retry")),
    )


# --------------------------------------------------------------------------- storyboard


def make_storyboard_assets(
    session: Session, creative_id: int, *, media_dir: Path | str | None = None
) -> int:
    """Gera o storyboard do vídeo baixado e troca os `media_assets` 'storyboard'.

    Devolve quantos quadros foram gravados.
    """
    base = media_base(media_dir)
    video = session.execute(
        select(MediaAsset).where(
            MediaAsset.creative_id == creative_id,
            MediaAsset.kind == "video",
            MediaAsset.position == 0,
            MediaAsset.status == "ok",
        )
    ).scalar_one_or_none()
    if video is None or not video.path or not (base / video.path).is_file():
        log.warning("make_storyboard: criativo %s sem vídeo em disco; ignorado", creative_id)
        return 0
    arquivo = base / video.path
    quadros = _make_storyboard_frames(arquivo, arquivo.parent, creative_id)
    session.execute(
        text("DELETE FROM media_assets WHERE creative_id = :c AND kind = 'storyboard'"),
        {"c": creative_id},
    )
    for q in quadros:
        session.add(
            MediaAsset(
                creative_id=creative_id,
                kind="storyboard",
                position=q.position,
                path=q.path.relative_to(base).as_posix(),
                bytes=q.path.stat().st_size,
                width=q.width,
                height=q.height,
                time_s=round(q.time_s, 2),
                status="ok",
                downloaded_at=func.now(),
            )
        )
    session.flush()
    return len(quadros)


@register("make_storyboard")
def make_storyboard(session: Session, payload: dict) -> None:
    """Handler da fila `media`: payload `{"creative_id": N}`."""
    n = make_storyboard_assets(session, int(payload["creative_id"]))
    log.info("make_storyboard: criativo %s com %s quadro(s)", payload["creative_id"], n)


# --------------------------------------------------------------------------- promoção


def _media_policy(session: Session) -> dict:
    politica = get_setting(session, "media_policy")
    return {**DEFAULT_MEDIA_POLICY, **(politica if isinstance(politica, dict) else {})}


def badge_rank(badge: str | None) -> int:
    """Posição do selo na ordem teste < validado < ascensao < campeao (-1 se desconhecido)."""
    try:
        return BADGE_OPTIONS.index(badge or "")
    except ValueError:
        return -1


def _current_urls(raw: dict | None) -> dict[tuple[str, int], str]:
    """Link atual de cada arquivo principal, por (kind, position), a partir do `raw`."""
    urls: dict[tuple[str, int], str] = {}
    videos = pick_video_urls(raw)
    if videos:
        hd, sd, _ = videos[0]
        if hd or sd:
            urls[("video", 0)] = hd or sd  # type: ignore[assignment]
        return urls
    for i, u in enumerate(pick_image_urls(raw)):
        urls[("image", i)] = u
    for i, u in enumerate(pick_card_urls(raw)):
        urls[("card", i)] = u
    return urls


def _waiting_fresh_link(session: Session, creative_id: int) -> bool:
    """True se há arquivo expirado e o anúncio ainda traz o mesmo link (nada novo para tentar)."""
    expirados = session.execute(
        select(MediaAsset.kind, MediaAsset.position, MediaAsset.source_url).where(
            MediaAsset.creative_id == creative_id,
            MediaAsset.kind.in_(("video", "image", "card")),
            MediaAsset.status == "expired",
        )
    ).all()
    if not expirados:
        return False
    atuais = _current_urls(_latest_raw(session, creative_id))
    return any(atuais.get((k, p)) == url for k, p, url in expirados)


def promote_media_for(session: Session, creative_ids: Iterable[int]) -> int:
    """Enfileira `fetch_media` para quem merece mídia completa. Devolve quantas tarefas novas.

    Merece: criativo qualificado, com `media_status` none/thumb, e (selo >= `archive_min_badge`
    OU página `watch` OU favorito). Não repete vídeo já apagado pela cota nem link expirado que
    continua igual. Também reabre a miniatura expirada quando o anúncio trouxe link novo.
    """
    ids = sorted({int(i) for i in creative_ids})
    if not ids:
        return 0
    minimo = badge_rank(str(_media_policy(session).get("archive_min_badge")))
    if minimo < 0:
        minimo = badge_rank("validado")
    linhas = session.execute(
        select(Creative.id, Creative.badge, Creative.favorite, Creative.media_status, Page.tracking)
        .join(Page, Page.id == Creative.page_id)
        .where(Creative.id.in_(ids), Creative.qualified.is_(True))
        .order_by(Creative.id)
    ).all()
    novas = 0
    for cid, badge, favorito, media_status, tracking in linhas:
        _refresh_expired_thumb(session, cid)
        if media_status not in ("none", "thumb"):
            continue
        if not (badge_rank(badge) >= minimo or favorito or tracking == "watch"):
            continue
        apagado = session.execute(
            select(func.count())
            .select_from(MediaAsset)
            .where(MediaAsset.creative_id == cid, MediaAsset.status == "deleted")
        ).scalar_one()
        if apagado and not favorito:
            continue
        if _waiting_fresh_link(session, cid):
            continue
        job = queue.enqueue(
            session, QUEUE_MEDIA, "fetch_media", {"creative_id": cid},
            dedupe_key=f"fetch_media:{cid}", priority=FETCH_MEDIA_PRIORITY,
        )
        novas += 1 if job is not None else 0
    return novas


def _refresh_expired_thumb(session: Session, creative_id: int) -> bool:
    """Miniatura 'expired' + anúncio mais recente com outro link: volta a pending e reenfileira."""
    thumb = session.execute(
        select(MediaAsset).where(
            MediaAsset.creative_id == creative_id,
            MediaAsset.kind == "thumb",
            MediaAsset.position == 0,
            MediaAsset.status == "expired",
        )
    ).scalar_one_or_none()
    if thumb is None:
        return False
    raw = _latest_raw(session, creative_id)
    if not raw:
        return False
    novo = parse_ad(raw).thumb_url
    if not novo or novo == thumb.source_url:
        return False
    thumb.source_url = novo
    thumb.status = "pending"
    queue.enqueue(
        session, QUEUE_MEDIA, "fetch_thumb", {"media_asset_id": thumb.id},
        dedupe_key=f"fetch_thumb:{thumb.id}", priority=FETCH_MEDIA_PRIORITY,
    )
    return True


@register("promote_media")
def promote_media(session: Session, payload: dict) -> None:
    """Handler da fila `media`: payload `{"creative_ids": [...]}`."""
    n = promote_media_for(session, payload.get("creative_ids") or [])
    log.info("promote_media: %s criativo(s) enfileirado(s) para baixar mídia", n)


def enqueue_promote_media(session: Session, creative_ids: Iterable[int]) -> bool:
    """Enfileira `promote_media` para esses criativos (dedupe pelo conjunto). Sem commit."""
    ids = sorted({int(i) for i in creative_ids})
    if not ids:
        return False
    selo = hashlib.sha1(",".join(map(str, ids)).encode()).hexdigest()[:16]
    job = queue.enqueue(
        session, QUEUE_MEDIA, "promote_media", {"creative_ids": ids},
        dedupe_key=f"promote_media:{selo}", priority=FETCH_MEDIA_PRIORITY,
    )
    return job is not None


# --------------------------------------------------------------------------- cota de disco


def disk_usage_bytes(session: Session) -> int:
    """Soma dos bytes dos vídeos baixados (`kind='video'`, `status='ok'`)."""
    total = session.execute(
        select(func.coalesce(func.sum(MediaAsset.bytes), 0)).where(
            MediaAsset.kind == "video", MediaAsset.status == "ok"
        )
    ).scalar_one()
    return int(total or 0)


def cleanup_media_files(session: Session, *, media_dir: Path | str | None = None) -> int:
    """Apaga vídeos até caber em `media_policy.max_gb`. Devolve quantos vídeos apagou.

    Só mexe em criativos pausados há mais de 60 dias, sem favorito, sem coleção e que nunca
    foram campeões, dos mais antigos para os mais novos. Miniaturas nunca são apagadas.
    """
    limite = int(float(_media_policy(session).get("max_gb") or 0) * 1024**3)
    uso = disk_usage_bytes(session)
    if uso <= limite:
        log.info("cleanup_media: %s bytes em vídeo, dentro do limite de %s", uso, limite)
        return 0
    base = media_base(media_dir)
    corte = local_day() - timedelta(days=CLEANUP_MIN_PAUSED_DAYS)
    candidatos = session.execute(
        select(MediaAsset, Creative)
        .join(Creative, Creative.id == MediaAsset.creative_id)
        .where(
            MediaAsset.kind == "video",
            MediaAsset.status == "ok",
            Creative.is_active.is_(False),
            Creative.inactive_since.is_not(None),
            Creative.inactive_since < corte,
            Creative.favorite.is_(False),
            Creative.peak_badge != "campeao",
            ~select(CollectionItem.creative_id)
            .where(CollectionItem.creative_id == Creative.id)
            .exists(),
        )
        .order_by(Creative.inactive_since, MediaAsset.id)
    ).all()
    apagados = 0
    for asset, creative in candidatos:
        if uso <= limite:
            break
        if asset.path:
            (base / asset.path).unlink(missing_ok=True)
        uso -= int(asset.bytes or 0)
        asset.status = "deleted"
        if creative.media_status == "full":
            creative.media_status = "thumb"
        apagados += 1
    log.info("cleanup_media: %s vídeo(s) apagado(s); uso final %s bytes", apagados, uso)
    return apagados


@register("cleanup_media")
def cleanup_media(session: Session, payload: dict) -> None:
    """Handler da fila `media`: payload `{}`."""
    cleanup_media_files(session)
