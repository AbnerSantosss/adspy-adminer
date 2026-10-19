"""Hash perceptual (pHash de 64 bits) e agrupamento de criativos por imagem (plano-backend §9).

O hash é calculado sobre a miniatura. Dois criativos com distância de Hamming <= 6 caem no
mesmo cluster (`media_cluster_id`); `replicas` é o número de páginas distintas do cluster
(sinal de que alguém copiou o criativo, plano de campeões §3).

Hash degenerado (quase todo 0 ou todo 1: imagem lisa, preta, branca ou que não carregou) não
entra em cluster nenhum: todas as imagens vazias davam o mesmo hash e viravam "réplicas" umas das
outras, o que gerava selo Campeão falso (plano v4, T0). `is_degenerate_phash` decide.
"""

from __future__ import annotations

import io
import logging
from pathlib import Path

import imagehash
from PIL import Image, ImageOps
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.models import Creative, MediaAsset

log = logging.getLogger(__name__)

PHASH_BITS = 64
PHASH_MAX_DISTANCE = 6
# hash com até 2 bits ligados (ou até 2 desligados) é imagem sem conteúdo para comparar
PHASH_DEGENERATE_BITS = 2
_BIT_MIN = PHASH_DEGENERATE_BITS + 1
_BIT_MAX = PHASH_BITS - PHASH_DEGENERATE_BITS - 1


def is_degenerate_phash(phash: str | None) -> bool:
    """True se o hash tem <= 2 bits '1' ou >= 62 (imagem lisa/vazia). None não é degenerado."""
    if not phash:
        return False
    uns = phash.count("1")
    return uns <= PHASH_DEGENERATE_BITS or uns >= len(phash) - PHASH_DEGENERATE_BITS


def compute_phash(image_bytes: bytes) -> str:
    """pHash de 64 bits como texto de '0'/'1' (64 chars). ValueError se não for imagem."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.load()
            img.seek(0)
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGBA").convert("RGB") if "A" in img.mode else img.convert("RGB")
            h = imagehash.phash(img, hash_size=8)
    except Exception as exc:  # imagem inválida/truncada: quem chama decide
        raise ValueError(f"Não foi possível calcular o pHash: {exc}") from exc
    return "".join("1" if bit else "0" for bit in h.hash.flatten())


def hamming(a: str, b: str) -> int:
    """Distância de Hamming entre dois hashes de mesmo tamanho (texto de '0'/'1')."""
    if len(a) != len(b):
        raise ValueError("Hashes de tamanhos diferentes.")
    return sum(x != y for x, y in zip(a, b, strict=True))


def assign_cluster(session: Session, creative: Creative, phash: str) -> int | None:
    """Grava `media_phash` e define `media_cluster_id`; devolve o cluster. Não faz commit.

    Procura outro criativo com distância <= 6: achou, herda o cluster dele (o menor, se houver
    mais de um); não achou, o cluster passa a ser o próprio `id`. Não recalcula `replicas`
    (use `recompute_replicas`). Hash degenerado: grava o hash, fica sem cluster
    (`media_cluster_id = None`, `replicas = 1`) e devolve None.
    """
    if len(phash) != PHASH_BITS or set(phash) - {"0", "1"}:
        raise ValueError("pHash deve ter 64 caracteres '0'/'1'.")
    creative.media_phash = phash
    if is_degenerate_phash(phash):
        creative.media_cluster_id = None
        creative.replicas = 1
        session.flush()
        return None
    session.flush()
    achado = session.execute(
        text(
            "SELECT b.media_cluster_id FROM creatives b "
            "WHERE b.id <> :id AND b.media_phash IS NOT NULL AND b.media_cluster_id IS NOT NULL "
            "AND bit_count(b.media_phash) BETWEEN :lo AND :hi "
            "AND bit_count(b.media_phash # CAST(:h AS bit(64))) <= :d "
            "ORDER BY bit_count(b.media_phash # CAST(:h AS bit(64))), b.media_cluster_id LIMIT 1"
        ),
        {"id": creative.id, "h": phash, "d": PHASH_MAX_DISTANCE, "lo": _BIT_MIN, "hi": _BIT_MAX},
    ).scalar_one_or_none()
    cluster = int(achado) if achado is not None else creative.id
    creative.media_cluster_id = cluster
    session.flush()
    return cluster


def recompute_replicas(session: Session, cluster_id: int) -> int:
    """`replicas` = nº de `page_id` distintos do cluster, aplicado a todos os membros."""
    n = session.execute(
        select(func.count(func.distinct(Creative.page_id))).where(
            Creative.media_cluster_id == cluster_id
        )
    ).scalar_one()
    n = max(1, int(n or 0))
    session.execute(
        text("UPDATE creatives SET replicas = :n WHERE media_cluster_id = :c AND replicas <> :n"),
        {"n": n, "c": cluster_id},
    )
    # o UPDATE em massa não atualiza objetos já carregados na sessão: invalida o valor velho
    for obj in list(session.identity_map.values()):
        if isinstance(obj, Creative) and obj.media_cluster_id == cluster_id:
            session.expire(obj, ["replicas"])
    return n


def phash_and_cluster(session: Session, creative: Creative, image_bytes: bytes) -> int | None:
    """Calcula o hash, atribui o cluster e recalcula as réplicas. None se a imagem não presta."""
    try:
        h = compute_phash(image_bytes)
    except ValueError as exc:
        log.warning("pHash do criativo %s ignorado: %s", creative.id, exc)
        return None
    cluster = assign_cluster(session, creative, h)
    if cluster is not None:
        recompute_replicas(session, cluster)
    session.refresh(creative)
    return cluster


def backfill_phash(session: Session, *, media_dir: Path | str | None = None) -> int:
    """Calcula o pHash das miniaturas já baixadas (sem rede) dos criativos sem hash.

    Lê o arquivo do disco. Devolve quantos criativos receberam hash. Não faz commit.
    """
    base = Path(media_dir or settings.media_dir)
    linhas = session.execute(
        select(MediaAsset.creative_id, MediaAsset.path)
        .join(Creative, Creative.id == MediaAsset.creative_id)
        .where(
            MediaAsset.kind == "thumb",
            MediaAsset.position == 0,
            MediaAsset.status == "ok",
            MediaAsset.path.is_not(None),
            Creative.media_phash.is_(None),
        )
        .order_by(MediaAsset.creative_id)
    ).all()
    feitos = 0
    clusters: set[int] = set()
    for creative_id, rel in linhas:
        arquivo = base / rel
        if not arquivo.is_file():
            log.warning(
                "backfill_phash: arquivo %s não existe; criativo %s pulado", arquivo, creative_id
            )
            continue
        creative = session.get(Creative, creative_id)
        if creative is None:
            continue
        try:
            h = compute_phash(arquivo.read_bytes())
        except ValueError as exc:
            log.warning("backfill_phash: criativo %s: %s", creative_id, exc)
            continue
        cluster = assign_cluster(session, creative, h)
        if cluster is not None:
            clusters.add(cluster)
        feitos += 1
    for c in clusters:
        recompute_replicas(session, c)
    session.flush()
    log.info(
        "backfill_phash: %s criativo(s) com hash, %s cluster(s) tocados", feitos, len(clusters)
    )
    return feitos


def release_degenerate_clusters(session: Session) -> list[int]:
    """Tira de cluster os criativos com hash degenerado e corrige as réplicas. Não faz commit.

    Conserto do selo Campeão falso: imagens vazias tinham caído todas no mesmo cluster. Cada
    criativo degenerado fica sem cluster e com `replicas = 1`; os clusters tocados (onde ainda
    sobrar alguém) têm as réplicas recalculadas. Devolve os ids cujas réplicas mudaram ou que
    estavam nesses clusters (para recalcular nota e selo depois).
    """
    linhas = session.execute(
        text(
            "SELECT id, media_cluster_id FROM creatives WHERE media_phash IS NOT NULL "
            "AND (bit_count(media_phash) < :lo OR bit_count(media_phash) > :hi) "
            "AND (media_cluster_id IS NOT NULL OR replicas <> 1)"
        ),
        {"lo": _BIT_MIN, "hi": _BIT_MAX},
    ).all()
    if not linhas:
        return []
    ids = [int(i) for i, _ in linhas]
    clusters = {int(c) for _, c in linhas if c is not None}
    session.execute(
        update(Creative)
        .where(Creative.id.in_(ids))
        .values(media_cluster_id=None, replicas=1)
        .execution_options(synchronize_session="fetch")
    )
    tocados = set(ids)
    for c in clusters:
        membros = session.execute(
            select(Creative.id).where(Creative.media_cluster_id == c)
        ).scalars().all()
        if membros:
            recompute_replicas(session, c)
            tocados.update(int(m) for m in membros)
    session.flush()
    log.info(
        "release_degenerate_clusters: %s criativo(s) com hash vazio fora de %s cluster(s)",
        len(ids), len(clusters),
    )
    return sorted(tocados)
