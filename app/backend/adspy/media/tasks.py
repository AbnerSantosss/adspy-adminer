"""Tarefas de mídia (plano-backend §9 e §10).

- `fetch_thumb`: baixa a miniatura de um `MediaAsset`, grava em WebP, calcula o pHash e agrupa;
- `fetch_media`: baixa o vídeo (HD, senão SD) ou as imagens/cartões do criativo;
- `make_storyboard`: quadros-chave do vídeo baixado;
- `promote_media`: decide quem merece mídia completa (selo, favorito e, se ligado, página `watch`);
- `cleanup_media`: respeita a cota de disco apagando primeiro os vídeos de menor selo e nota;
- `phash_backfill`: pHash das miniaturas já baixadas, sem rede.
- `ocr_thumb`: texto gravado na miniatura (OCR, plano v5), para a classificação de nicho sensível.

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
from datetime import datetime, timedelta
from pathlib import Path

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from adspy.collector.parse import parse_ad
from adspy.config import settings
from adspy.jobs import queue
from adspy.jobs.handlers import register
from adspy.jobs.scheduler import get_setting, get_tz, local_day, utcnow
from adspy.media import ocr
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
from adspy.models import Ad, Creative, CreativeSensitive, MediaAsset, Page
from adspy.models.modeling import CollectionItem
from adspy.settings_meta import BADGE_OPTIONS

log = logging.getLogger(__name__)

QUEUE_MEDIA = "media"
QUEUE_COLLECT = "collect"
FETCH_MEDIA_PRIORITY = 30
RECOLLECT_DELAY = timedelta(minutes=5)
MANUAL_RETRY_DELAY = timedelta(minutes=15)
IMAGE_WIDTH = 1080
# `auto_download`: baixar vídeo/imagens completos sozinho (selo mínimo, favorito, `watch`).
# Desligado (padrão desde 18/10/2026, decisão do usuário), só a miniatura (capa) é baixada; o
# vídeo completo vem apenas pelo play/"baixar" na interface (`POST /creatives/{id}/archive`).
# `watch_full_media`: baixar o vídeo de TODO criativo de página acompanhada (`tracking='watch'`).
# Desligado, a página acompanhada segue a regra geral (selo mínimo ou favorito). Só vale com
# `auto_download` ligado.
DEFAULT_MEDIA_POLICY = {
    "max_gb": 50,
    "archive_min_badge": "validado",
    "watch_full_media": False,
    "auto_download": False,
}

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

    Com `media_policy.auto_download` desligado (padrão; chave ausente vale desligado) NADA é
    enfileirado: só a miniatura é mantida (reabre a expirada quando o anúncio trouxe link novo) e
    o vídeo completo vem apenas pelo play/"baixar" na interface.

    Ligado, merece: criativo qualificado, com `media_status` none/thumb, e (selo >=
    `archive_min_badge` OU favorito OU página `watch` quando `media_policy.watch_full_media`
    está ligado; chave ausente vale desligado). Não repete vídeo apagado pela cota (salvo se o
    criativo chegou ao selo mínimo ou é favorito) nem link expirado que continua igual.
    """
    ids = sorted({int(i) for i in creative_ids})
    if not ids:
        return 0
    politica = _media_policy(session)
    minimo = badge_rank(str(politica.get("archive_min_badge")))
    if minimo < 0:
        minimo = badge_rank("validado")
    watch_tudo = politica.get("watch_full_media") is True
    sozinho = politica.get("auto_download") is True
    linhas = session.execute(
        select(Creative.id, Creative.badge, Creative.favorite, Creative.media_status, Page.tracking)
        .join(Page, Page.id == Creative.page_id)
        .where(Creative.id.in_(ids), Creative.qualified.is_(True))
        .order_by(Creative.id)
    ).all()
    novas = 0
    for cid, badge, favorito, media_status, tracking in linhas:
        _refresh_expired_thumb(session, cid)
        if not sozinho or media_status not in ("none", "thumb"):
            continue
        campeao = badge_rank(badge) >= minimo or favorito
        if not (campeao or (watch_tudo and tracking == "watch")):
            continue
        apagado = session.execute(
            select(func.count())
            .select_from(MediaAsset)
            .where(MediaAsset.creative_id == cid, MediaAsset.status == "deleted")
        ).scalar_one()
        # vídeo apagado pela cota só volta se o criativo subiu ao selo mínimo (ou é favorito)
        if apagado and not campeao:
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

CLEANUP_TARGET_RATIO = 0.9  # ao passar do limite, apaga até ficar em 90 % dele (folga)
CLEANUP_MIN_AGE = timedelta(hours=24)  # vídeo baixado há menos de 24 h nunca é apagado


def disk_usage_bytes(session: Session) -> int:
    """Soma dos bytes dos vídeos baixados (`kind='video'`, `status='ok'`)."""
    total = session.execute(
        select(func.coalesce(func.sum(MediaAsset.bytes), 0)).where(
            MediaAsset.kind == "video", MediaAsset.status == "ok"
        )
    ).scalar_one()
    return int(total or 0)


def _min_badge_rank(session: Session) -> int:
    minimo = badge_rank(str(_media_policy(session).get("archive_min_badge")))
    return minimo if minimo >= 0 else badge_rank("validado")


def _protected(creative: Creative, minimo: int) -> bool:
    """Favorito, campeão (algum dia) ou selo (atual ou de pico) >= `archive_min_badge`."""
    return (
        bool(creative.favorite)
        or creative.peak_badge == "campeao"
        or badge_rank(creative.peak_badge) >= minimo
        or badge_rank(creative.badge) >= minimo
    )


def _drop_to_thumb(session: Session, creative: Creative) -> None:
    """Sem vídeo ok sobrando, o criativo deixa de ser 'full' (a miniatura continua)."""
    if creative.media_status != "full":
        return
    resta = session.execute(
        select(func.count())
        .select_from(MediaAsset)
        .where(
            MediaAsset.creative_id == creative.id,
            MediaAsset.kind == "video",
            MediaAsset.status == "ok",
        )
    ).scalar_one()
    if not resta:
        creative.media_status = "thumb"


def mark_missing_videos(
    session: Session, *, media_dir: Path | str | None = None, dry_run: bool = False
) -> list[MediaAsset]:
    """Vídeos `ok` cujo arquivo sumiu do disco viram `failed`. Devolve esses assets.

    `failed` (e não `expired`) porque o link não foi testado: se o criativo ainda merece mídia,
    `promote_media` pode baixar de novo. Com `dry_run` só lista. Não faz commit.
    """
    base = media_base(media_dir)
    assets = session.execute(
        select(MediaAsset).where(MediaAsset.kind == "video", MediaAsset.status == "ok")
    ).scalars().all()
    sumidos = [a for a in assets if not (a.path and (base / a.path).is_file())]
    n = len(sumidos)
    total = sum(int(a.bytes or 0) for a in sumidos)
    for asset in sumidos:
        if not dry_run:
            asset.status = "failed"
            session.flush()
            creative = session.get(Creative, asset.creative_id)
            if creative is not None:
                _drop_to_thumb(session, creative)
    if n:
        log.warning(
            "cleanup_media: %s vídeo(s) registrado(s) como baixado(s) sem arquivo no disco "
            "(%s bytes)%s", n, total, " [simulação]" if dry_run else "; marcados como failed",
        )
    return sumidos


def cleanup_candidates(
    session: Session, *, now: datetime | None = None
) -> list[tuple[MediaAsset, Creative]]:
    """Vídeos que a cota pode apagar, na ordem em que serão apagados.

    Protegidos (nunca entram): favorito, criativo em alguma coleção, campeão algum dia, selo
    atual ou de pico igual ou acima de `media_policy.archive_min_badge`, e vídeo baixado há
    menos de 24 horas. Ordem: criativos pausados primeiro (pausa mais antiga antes), depois os
    ativos; dentro de cada grupo, menor nota primeiro e, empatando, o download mais antigo.
    """
    minimo = _min_badge_rank(session)
    corte = (now or utcnow()) - CLEANUP_MIN_AGE
    linhas = session.execute(
        select(MediaAsset, Creative)
        .join(Creative, Creative.id == MediaAsset.creative_id)
        .where(
            MediaAsset.kind == "video",
            MediaAsset.status == "ok",
            Creative.favorite.is_(False),
            Creative.peak_badge != "campeao",
            MediaAsset.downloaded_at.is_(None) | (MediaAsset.downloaded_at < corte),
            ~select(CollectionItem.creative_id)
            .where(CollectionItem.creative_id == Creative.id)
            .exists(),
        )
        .order_by(
            Creative.is_active,
            Creative.inactive_since.asc().nulls_last(),
            Creative.score,
            MediaAsset.downloaded_at.asc().nulls_first(),
            MediaAsset.id,
        )
    ).all()
    return [(a, c) for a, c in linhas if not _protected(c, minimo)]


def run_media_cleanup(
    session: Session,
    *,
    media_dir: Path | str | None = None,
    dry_run: bool = False,
    now: datetime | None = None,
    all_candidates: bool = False,
) -> dict:
    """Mantém os vídeos dentro de `media_policy.max_gb`. Devolve um resumo (dict).

    1. vídeos `ok` sem arquivo no disco viram `failed` (deixam de contar no uso);
    2. se o uso passou do limite, apaga candidatos (`cleanup_candidates`) até ficar em
       `CLEANUP_TARGET_RATIO` (90 %) do limite, para não voltar a estourar no dia seguinte.
    Com `all_candidates=True` apaga TODOS os candidatos, sem olhar a cota nem parar nos 90 %
    (uso pontual: rebaixar à miniatura os vídeos fracos já baixados).
    Miniaturas, imagens e quadros nunca são apagados. Com `dry_run=True` nada muda (nem no
    disco nem no banco): o resumo diz o que seria feito. Não faz commit.
    """
    politica = _media_policy(session)
    limite = int(float(politica.get("max_gb") or 0) * 1024**3)
    alvo = int(limite * CLEANUP_TARGET_RATIO)
    sumidos = mark_missing_videos(session, media_dir=media_dir, dry_run=dry_run)
    bytes_sem_arquivo = sum(int(a.bytes or 0) for a in sumidos)
    uso_inicial = disk_usage_bytes(session) - (bytes_sem_arquivo if dry_run else 0)
    ids_sumidos = {a.id for a in sumidos}
    candidatos = [
        (a, c) for a, c in cleanup_candidates(session, now=now) if a.id not in ids_sumidos
    ]
    resumo = {
        "dry_run": dry_run,
        "all_candidates": all_candidates,
        "limit_bytes": limite,
        "target_bytes": alvo,
        "missing_files": len(sumidos),
        "missing_bytes": bytes_sem_arquivo,
        "usage_before_bytes": uso_inicial,
        "candidates": len(candidatos),
        "candidates_bytes": sum(int(a.bytes or 0) for a, _ in candidatos),
        "deleted": 0,
        "deleted_bytes": 0,
        "usage_after_bytes": uso_inicial,
        "reached_target": uso_inicial <= limite,
    }
    if uso_inicial <= limite and not all_candidates:
        log.info("cleanup_media: %s bytes em vídeo, dentro do limite de %s", uso_inicial, limite)
        return resumo
    base = media_base(media_dir)
    uso = uso_inicial
    apagados = liberados = 0
    for asset, creative in candidatos:
        if uso <= alvo and not all_candidates:
            break
        tamanho = int(asset.bytes or 0)
        if not dry_run:
            if asset.path:
                (base / asset.path).unlink(missing_ok=True)
            asset.status = "deleted"
            session.flush()
            _drop_to_thumb(session, creative)
        uso -= tamanho
        liberados += tamanho
        apagados += 1
    resumo.update(
        deleted=apagados, deleted_bytes=liberados, usage_after_bytes=uso,
        reached_target=uso <= alvo,
    )
    if uso > alvo and not all_candidates:
        log.warning(
            "cleanup_media: os vídeos que a política permite apagar não bastam: uso final %s "
            "bytes, alvo %s (o resto é de favoritos, coleções ou selo >= %s)",
            uso, alvo, politica.get("archive_min_badge"),
        )
    log.info(
        "cleanup_media: %s vídeo(s) %s (%s bytes); uso final %s bytes%s",
        apagados, "seriam apagados" if dry_run else "apagado(s)", liberados, uso,
        " [simulação]" if dry_run else "",
    )
    return resumo


def cleanup_media_files(
    session: Session, *, media_dir: Path | str | None = None, dry_run: bool = False
) -> int:
    """Atalho de `run_media_cleanup`: devolve quantos vídeos apagou (ou apagaria)."""
    return run_media_cleanup(session, media_dir=media_dir, dry_run=dry_run)["deleted"]


@register("cleanup_media")
def cleanup_media(session: Session, payload: dict) -> None:
    """Handler da fila `media`: payload `{}` (ou `{"dry_run": true}` para só simular)."""
    run_media_cleanup(session, dry_run=bool(payload.get("dry_run")))


# ---------------------------------------------------------------- OCR (plano v5, N3)

OCR_KIND = "ocr_thumb"
QUEUE_COMPUTE = "compute"
CLASSIFY_SENSITIVE_KIND = "classify_sensitive"
SENSITIVE_SETTING = "sensitive_classify"
DEFAULT_OCR_DAILY_MAX = 3000


def _sensitive_config(session: Session) -> dict:
    cfg = get_setting(session, SENSITIVE_SETTING, {}) or {}
    return cfg if isinstance(cfg, dict) else {}


def ocr_done_today(session: Session, now: datetime | None = None) -> int:
    """Miniaturas lidas hoje (dia civil do fuso do sistema): `ocr_at` dentro do dia."""
    tz = get_tz()
    inicio = datetime.combine(local_day(now, tz), datetime.min.time(), tzinfo=tz)
    total = session.scalar(
        select(func.count())
        .select_from(CreativeSensitive)
        .where(
            CreativeSensitive.ocr_at >= inicio,
            CreativeSensitive.ocr_at < inicio + timedelta(days=1),
        )
    )
    return int(total or 0)


def _thumb_file(session: Session, creative_id: int, media_dir: Path | str | None) -> Path | None:
    asset = session.scalar(
        select(MediaAsset)
        .where(
            MediaAsset.creative_id == creative_id,
            MediaAsset.kind == "thumb",
            MediaAsset.status == "ok",
            MediaAsset.path.is_not(None),
        )
        .order_by(MediaAsset.position, MediaAsset.id)
        .limit(1)
    )
    if asset is None:
        return None
    caminho = media_base(media_dir) / asset.path
    return caminho if caminho.is_file() else None


def ocr_thumb_creative(
    session: Session,
    creative_id: int,
    *,
    now: datetime | None = None,
    media_dir: Path | str | None = None,
) -> str:
    """Lê o texto da miniatura e grava em `creative_sensitive.ocr_text`/`ocr_at`.

    Devolve o que aconteceu: `desligado` (`sensitive_classify.ocr_enabled` falso),
    `sem_criativo`, `teto` (`ocr_daily_max` do dia atingido), `sem_miniatura`, `sem_lib`
    (extra `ocr` não instalado), `erro_imagem` (grava texto vazio para não tentar de novo) ou
    `ok`. Nos dois últimos, enfileira `classify_sensitive` `{"creative_ids": [id]}` (fila
    `compute`) para a regra reclassificar com o texto da imagem. Sem linha em
    `creative_sensitive`, cria uma `fora`/`regra` só com o OCR (a regra completa depois).
    """
    agora = now or utcnow()
    cfg = _sensitive_config(session)
    if not cfg.get("ocr_enabled"):
        log.info("ocr_thumb %s: OCR desligado (sensitive_classify.ocr_enabled)", creative_id)
        return "desligado"
    if session.get(Creative, creative_id) is None:
        log.info("ocr_thumb %s: criativo não existe mais", creative_id)
        return "sem_criativo"
    try:
        teto = int(cfg.get("ocr_daily_max", DEFAULT_OCR_DAILY_MAX))
    except (TypeError, ValueError):
        teto = DEFAULT_OCR_DAILY_MAX
    feitos = ocr_done_today(session, agora)
    if feitos >= teto:
        log.info("ocr_thumb %s: teto do dia atingido (%s de %s)", creative_id, feitos, teto)
        return "teto"
    caminho = _thumb_file(session, creative_id, media_dir)
    if caminho is None:
        log.info("ocr_thumb %s: sem miniatura no disco", creative_id)
        return "sem_miniatura"
    try:
        texto = ocr.ocr_image(caminho)
        codigo = "ok"
    except ocr.OcrUnavailable as exc:
        log.warning("ocr_thumb %s: %s", creative_id, exc)
        return "sem_lib"
    except ocr.OcrImageError as exc:
        log.warning("ocr_thumb %s: %s", creative_id, exc)
        texto, codigo = "", "erro_imagem"

    linha = session.get(CreativeSensitive, creative_id)
    if linha is None:
        linha = CreativeSensitive(creative_id=creative_id, status="fora", method="regra")
        session.add(linha)
    linha.ocr_text = texto
    linha.ocr_at = agora
    session.flush()
    queue.enqueue(
        session, QUEUE_COMPUTE, CLASSIFY_SENSITIVE_KIND, {"creative_ids": [creative_id]},
        dedupe_key=f"{CLASSIFY_SENSITIVE_KIND}:{creative_id}",
    )
    log.info("ocr_thumb %s: %s (%s caracteres)", creative_id, codigo, len(texto))
    return codigo


@register(OCR_KIND)
def ocr_thumb(session: Session, payload: dict) -> None:
    """Handler da fila `media`: payload `{"creative_id": int}`."""
    ocr_thumb_creative(session, int(payload["creative_id"]))
