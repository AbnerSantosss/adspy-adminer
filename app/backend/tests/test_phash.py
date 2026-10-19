"""pHash, cluster de mídia e contagem de réplicas (F3-05)."""

from __future__ import annotations

import io
import random

import pytest
from PIL import Image, ImageDraw

from adspy.jobs import handlers
from adspy.media import tasks as media_tasks
from adspy.media.phash import (
    PHASH_MAX_DISTANCE,
    assign_cluster,
    backfill_phash,
    compute_phash,
    hamming,
    is_degenerate_phash,
    recompute_replicas,
    release_degenerate_clusters,
)
from adspy.media.tasks import fetch_thumb_asset
from adspy.models import Creative, MediaAsset, Page


def _bytes(img: Image.Image, fmt="PNG", **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kw)
    return buf.getvalue()


def img_gradiente(w=800, h=800) -> Image.Image:
    img = Image.new("RGB", (w, h))
    px = img.load()
    for x in range(w):
        for y in range(h):
            px[x, y] = (int(255 * x / w), int(255 * y / h), 90)
    return img


def img_ruido(w=800, h=800, seed=7) -> Image.Image:
    rnd = random.Random(seed)
    # ruído em blocos de 40 px (ruído pixel a pixel some na redução e vira cinza uniforme)
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for x in range(0, w, 40):
        for y in range(0, h, 40):
            d.rectangle([x, y, x + 39, y + 39], fill=tuple(rnd.randrange(256) for _ in range(3)))
    return img


def img_formas(w=800, h=800) -> Image.Image:
    img = Image.new("RGB", (w, h), (240, 240, 240))
    d = ImageDraw.Draw(img)
    d.ellipse([60, 80, 460, 480], fill=(200, 20, 20))
    d.rectangle([420, 400, 760, 740], fill=(20, 20, 200))
    d.polygon([(100, 700), (300, 560), (380, 760)], fill=(20, 160, 20))
    return img


# ------------------------------------------------------------------ funções puras


def test_compute_phash_tem_64_bits_de_texto():
    h = compute_phash(_bytes(img_formas()))
    assert len(h) == 64 and set(h) <= {"0", "1"}


def test_hamming():
    assert hamming("0000", "0000") == 0
    assert hamming("0101", "1111") == 2
    with pytest.raises(ValueError):
        hamming("00", "000")


def test_phash_rejeita_o_que_nao_e_imagem():
    with pytest.raises(ValueError):
        compute_phash(b"nao sou imagem")


def test_mesma_imagem_redimensionada_e_recomprimida_fica_perto():
    base = img_formas()
    pequena = base.resize((300, 300), Image.Resampling.LANCZOS)
    a = compute_phash(_bytes(base))
    b = compute_phash(_bytes(pequena, "JPEG", quality=50))
    assert hamming(a, b) <= PHASH_MAX_DISTANCE


def test_imagens_diferentes_ficam_longe():
    hs = [compute_phash(_bytes(i)) for i in (img_gradiente(), img_ruido(), img_formas())]
    for i in range(3):
        for j in range(i + 1, 3):
            assert hamming(hs[i], hs[j]) > PHASH_MAX_DISTANCE


# ------------------------------------------------------------------ banco


def _criativo(db, page_name, chave) -> Creative:
    page = db.query(Page).filter_by(name=page_name).first()
    if page is None:
        page = Page(page_id=f"pg-{page_name}", name=page_name)
        db.add(page)
        db.flush()
    c = Creative(
        creative_key=chave, page_id=page.id, display_format="image", destination="site",
        qualified=True,
    )
    db.add(c)
    db.flush()
    return c


def _agrupa(db, c, imagem_bytes) -> int:
    cluster = assign_cluster(db, c, compute_phash(imagem_bytes))
    recompute_replicas(db, cluster)
    db.refresh(c)
    return cluster


def test_media_phash_grava_e_le_como_texto_de_64_bits(db_session):
    c = _criativo(db_session, "A", "k1")
    h = compute_phash(_bytes(img_formas()))
    assign_cluster(db_session, c, h)
    db_session.commit()
    db_session.refresh(c)
    assert c.media_phash == h


def test_mesma_imagem_recomprimida_cai_no_mesmo_cluster(db_session):
    base = img_formas()
    a = _criativo(db_session, "A", "ka")
    b = _criativo(db_session, "B", "kb")
    ca = _agrupa(db_session, a, _bytes(base))
    cb = _agrupa(db_session, b, _bytes(base.resize((300, 300)), "JPEG", quality=50))
    assert ca == a.id  # primeiro do grupo: o cluster é o próprio id
    assert cb == ca and b.media_cluster_id == a.media_cluster_id


def test_imagens_diferentes_ficam_em_clusters_diferentes(db_session):
    cs = [_criativo(db_session, "A", f"k{i}") for i in range(3)]
    imagens = [img_gradiente(), img_ruido(), img_formas()]
    clusters = [_agrupa(db_session, c, _bytes(i)) for c, i in zip(cs, imagens, strict=True)]
    assert len(set(clusters)) == 3
    assert [c.replicas for c in cs] == [1, 1, 1]


def test_replicas_conta_paginas_distintas(db_session):
    base = _bytes(img_formas())
    a1 = _criativo(db_session, "A", "k1")
    b1 = _criativo(db_session, "B", "k2")
    _agrupa(db_session, a1, base)
    _agrupa(db_session, b1, base)
    db_session.refresh(a1)
    assert (a1.replicas, b1.replicas) == (2, 2)  # todos os membros recebem o novo valor

    a2 = _criativo(db_session, "A", "k3")  # mesma página do a1: não aumenta
    _agrupa(db_session, a2, base)
    for c in (a1, b1, a2):
        db_session.refresh(c)
    assert (a1.replicas, b1.replicas, a2.replicas) == (2, 2, 2)


def test_mesma_pagina_no_mesmo_cluster_tem_uma_replica(db_session):
    base = _bytes(img_formas())
    x = _criativo(db_session, "A", "k1")
    y = _criativo(db_session, "A", "k2")
    _agrupa(db_session, x, base)
    _agrupa(db_session, y, base)
    db_session.refresh(x)
    assert (x.replicas, y.replicas) == (1, 1)
    assert x.media_cluster_id == y.media_cluster_id


def test_backfill_phash_le_miniaturas_do_disco(db_session, tmp_path):
    base = img_formas()
    for i, nome in enumerate(("A", "B")):
        c = _criativo(db_session, nome, f"k{i}")
        rel = f"thumbs/{c.id}.webp"
        (tmp_path / "thumbs").mkdir(exist_ok=True)
        (tmp_path / rel).write_bytes(_bytes(base.resize((480, 480)), "WEBP"))
        db_session.add(MediaAsset(creative_id=c.id, kind="thumb", position=0, path=rel,
                                  status="ok"))
    sem_arquivo = _criativo(db_session, "C", "k9")
    db_session.add(MediaAsset(creative_id=sem_arquivo.id, kind="thumb", position=0,
                              path="thumbs/nao-existe.webp", status="ok"))
    db_session.commit()

    assert backfill_phash(db_session, media_dir=tmp_path) == 2
    db_session.commit()
    cs = db_session.query(Creative).filter(Creative.media_phash.is_not(None)).all()
    assert len(cs) == 2
    assert {c.replicas for c in cs} == {2}
    assert cs[0].media_cluster_id == cs[1].media_cluster_id
    # segunda execução: nada novo
    assert backfill_phash(db_session, media_dir=tmp_path) == 0
    assert handlers.HANDLERS["phash_backfill"] is media_tasks.phash_backfill


def test_fetch_thumb_calcula_hash_e_agrupa(db_session, tmp_path):
    base = img_formas()
    ativos = []
    for nome, ext in (("A", "PNG"), ("B", "JPEG")):
        c = _criativo(db_session, nome, f"k-{nome}")
        a = MediaAsset(creative_id=c.id, kind="thumb", position=0,
                       source_url=f"https://cdn/{nome}", status="pending")
        db_session.add(a)
        ativos.append((c, a, _bytes(base, ext)))
    db_session.commit()
    for _c, a, dados in ativos:
        assert fetch_thumb_asset(db_session, a.id, download=lambda u, d=dados: d,
                                 media_dir=tmp_path) == "ok"
        db_session.commit()
    for c, _a, _d in ativos:
        db_session.refresh(c)
        assert c.media_phash is not None
    c1, c2 = ativos[0][0], ativos[1][0]
    assert c1.media_cluster_id == c2.media_cluster_id
    assert (c1.replicas, c2.replicas) == (2, 2)


# ------------------------------------------------------------------ hash degenerado (plano v4, T0)

ZERO = "0" * 64
UM_BIT = "1" + "0" * 63


def test_hash_degenerado_e_detectado():
    assert is_degenerate_phash(ZERO) and is_degenerate_phash("1" * 64)
    assert is_degenerate_phash("11" + "0" * 62) and is_degenerate_phash("0" * 2 + "1" * 62)
    assert not is_degenerate_phash("111" + "0" * 61)
    assert not is_degenerate_phash(None)
    assert not is_degenerate_phash(compute_phash(_bytes(img_formas())))


def test_dois_criativos_com_phash_zero_nao_sao_replicas(db_session):
    a = _criativo(db_session, "A", "z1")
    b = _criativo(db_session, "B", "z2")
    assert assign_cluster(db_session, a, ZERO) is None
    assert assign_cluster(db_session, b, ZERO) is None
    db_session.commit()
    for c in (a, b):
        db_session.refresh(c)
        assert c.media_phash == ZERO and c.media_cluster_id is None and c.replicas == 1


def test_hash_normal_nao_herda_cluster_de_hash_quase_vazio(db_session):
    # 3 bits ligados não é degenerado, mas fica a 3 bits do criativo antigo de hash zerado
    velho = _criativo(db_session, "A", "v1")
    velho.media_phash, velho.media_cluster_id = ZERO, velho.id  # como estava antes do conserto
    db_session.flush()
    novo = _criativo(db_session, "B", "v2")
    cluster = assign_cluster(db_session, novo, "111" + "0" * 61)
    assert cluster == novo.id


def test_release_degenerate_clusters_desfaz_o_cluster_falso(db_session):
    bom = _criativo(db_session, "A", "r1")
    h = compute_phash(_bytes(img_formas()))
    cluster = _agrupa(db_session, bom, _bytes(img_formas()))
    vazios = [_criativo(db_session, f"P{i}", f"r{i + 2}") for i in range(3)]
    for c, hv in zip(vazios, (ZERO, ZERO, UM_BIT), strict=True):
        c.media_phash, c.media_cluster_id = hv, cluster  # cluster falso antigo
    db_session.flush()
    recompute_replicas(db_session, cluster)
    db_session.refresh(bom)
    assert bom.replicas == 4
    tocados = release_degenerate_clusters(db_session)
    db_session.commit()
    assert set(tocados) == {bom.id, *(c.id for c in vazios)}
    db_session.refresh(bom)
    assert bom.replicas == 1 and bom.media_phash == h and bom.media_cluster_id == cluster
    for c in vazios:
        db_session.refresh(c)
        assert c.media_cluster_id is None and c.replicas == 1
    assert release_degenerate_clusters(db_session) == []
