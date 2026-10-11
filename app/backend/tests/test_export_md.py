"""Ficha em Markdown: frontmatter, mídia copiada, seções em português. Tudo em pasta temporária."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from adspy.config import settings
from adspy.modeling.export_md import export_creative, slugify
from adspy.models import (
    Ad,
    CreativeAnalysis,
    LandingPage,
    MediaAsset,
    ModelingBrief,
    Product,
)
from tests.test_api_creatives import make_creative, make_page

NOW = datetime(2026, 10, 4, 15, 0, tzinfo=UTC)

ANATOMY = {
    "idioma_original": "en",
    "resumo": "Demonstração do produto.",
    "gancho": {"texto": "Stop wasting time", "tipo": "dor", "por_que_funciona": "mostra a dor"},
    "estrutura": [
        {"inicio_s": 0, "fim_s": 3, "bloco": "gancho", "o_que_acontece": "pergunta"},
        {"inicio_s": 3, "fim_s": 9, "bloco": "solucao", "o_que_acontece": "mostra o uso"},
    ],
    "o_que_modelar": ["abrir com a dor"],
    "alertas": [],
}


@pytest.fixture
def dirs(tmp_path):
    media = tmp_path / "media"
    media.mkdir()
    return media, tmp_path / "export"


def put_media(db, media_dir, creative, kind, position, ext="jpg", time_s=None):
    rel = f"{creative.id % 1000}/{creative.id}/{kind}-{position}.{ext}"
    arq = media_dir / rel
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_bytes(b"conteudo-" + kind.encode())
    db.add(
        MediaAsset(
            creative_id=creative.id, kind=kind, position=position, path=rel, status="ok",
            time_s=time_s,
        )
    )
    db.flush()
    return rel


def make_full(db, media_dir):
    landing = LandingPage(
        url_key="loja.com/p", first_url="https://loja.com/p?x=1",
        final_url="https://loja.com/p", domain="loja.com", price=Decimal("89.9"),
        currency="R$", checkout="Hotmart", pixels={"meta": True, "tiktok": ["abc"]},
        screenshot_path="landing/loja.png", cloaker_suspect=False,
    )
    db.add(landing)
    db.flush()
    (media_dir / "landing").mkdir(exist_ok=True)
    (media_dir / "landing" / "loja.png").write_bytes(b"print")
    product = Product(product_key="loja.com/p", domain="loja.com", title="Escova Mágica Pet",
                      landing_page_id=landing.id)
    db.add(product)
    db.flush()
    creative = make_creative(
        db, make_page(db, name="Loja do Pet"), title="Chega de pelo no sofá!",
        body_text="Compre agora\ncom frete grátis", cta_text="Comprar", badge="validado",
        score=Decimal("72.5"), product_id=product.id, landing_page_id=landing.id,
        link_description="Escova que tira pelo", active_ads=3, peak_active_ads=5,
        score_breakdown={
            "badge_rule": "5 variações ativas por 30 dias",
            "confidence_reason": "Vários sinais concordam",
            "signals": [
                {"key": "a", "label": "Tempo no ar", "available": True, "points": 30,
                 "weight": 40, "raw_label": "30 dias"},
                {"key": "b", "label": "Variações", "available": False},
            ],
        },
        confidence="alta", first_seen_at=NOW, last_seen_at=NOW,
    )
    db.add(Ad(ad_archive_id="999111", creative_id=creative.id, page_id=creative.page_id,
              start_date=date(2026, 9, 1), raw={}))
    db.add(
        CreativeAnalysis(
            creative_id=creative.id, language="en", transcript="Stop wasting time. Buy now.",
            transcript_pt="Pare de perder tempo. Compre agora.",
            segments=[{"start": 0, "end": 3.2, "text": "Stop wasting time."},
                      {"start": 3.2, "end": 9, "text": "Buy now."}],
            anatomy=ANATOMY, transcribed_at=NOW,
        )
    )
    db.add(
        ModelingBrief(
            creative_id=creative.id, my_product={"name": "Minha Escova"},
            output_md="## Roteiro bloco a bloco\n- 0–3 s · gancho: oi\n\n## 3 títulos\n1. A",
            created_at=NOW,
        )
    )
    db.flush()
    put_media(db, media_dir, creative, "video", 0, "mp4")
    put_media(db, media_dir, creative, "thumb", 0)
    put_media(db, media_dir, creative, "storyboard", 0, time_s=Decimal("2.5"))
    put_media(db, media_dir, creative, "storyboard", 1, time_s=Decimal("6"))
    db.commit()
    return creative


def test_slugify():
    assert slugify("Escova Mágica — Pet!") == "escova-magica-pet"
    assert slugify(None) == "" and slugify("***") == ""
    assert len(slugify("a" * 200)) == 60


def test_ficha_completa(db_session, dirs):
    media, export = dirs
    creative = make_full(db_session, media)
    res = export_creative(db_session, creative.id, export_dir=export, media_dir=media, now=NOW)

    assert res.path == export / "escova-magica-pet" / f"{creative.id}-chega-de-pelo-no-sofa.md"
    md = res.path.read_text(encoding="utf-8")
    front = md.split("---")[1]
    for linha in (
        'tipo: "vídeo"', 'selo: "Validado"', "nota: 72.5", 'pagina: "Loja do Pet"',
        'produto: "Escova Mágica Pet"', 'paises: ["BR"]', 'status: "ativo"',
        "variacoes_ativas: 3", "pico_variacoes: 5", "exportado_em: 2026-10-04",
        'biblioteca_oficial: "https://www.facebook.com/ads/library/?id=999111"',
        'pagina_de_venda: "https://loja.com/p"',
    ):
        assert linha in front, linha

    # mídia copiada e embutida
    base = export / "escova-magica-pet" / "arquivos"
    c = creative.id
    nomes = {
        f"c{c}-video-0.mp4", f"c{c}-thumb-0.jpg", f"c{c}-storyboard-0.jpg",
        f"c{c}-storyboard-1.jpg", f"c{c}-landing-0.png",
    }
    assert {p.name for p in base.iterdir()} == nomes
    assert len(res.files_copied) == 5
    for nome in nomes:
        assert f"![[arquivos/{nome}]]" in md
    assert "**Quadro 1 (0:02)**" in md and "**Quadro 2 (0:06)**" in md

    # seções em português
    for titulo in (
        "# Chega de pelo no sofá!", "## Texto do anúncio", "## Transcrição", "## Anatomia",
        "## Roteiros modelados", "## Funil", "## Evidências",
    ):
        assert titulo in md, titulo
    assert "> Compre agora\n> com frete grátis" in md
    assert "### Original (inglês)" in md and "### Português" in md
    assert "- [0:00–0:03] Stop wasting time." in md
    assert "- **Idioma original:** en" in md
    assert "- **Por que funciona:** mostra a dor" in md
    assert "0–3 s · gancho: pergunta" in md
    assert "### Roteiro 1 · 04/10/2026 12:00 · produto: Minha Escova" in md
    assert "#### Roteiro bloco a bloco" in md  # títulos do roteiro descem dois níveis
    assert "**Checkout:** Hotmart" in md and "**Preço:** R$ 89,90" in md
    assert "meta, tiktok (abc)" in md
    assert "**Regra do selo (Validado):** 5 variações ativas por 30 dias" in md
    assert "Tempo no ar (30 dias): 30 pontos, peso 40%" in md
    assert "Variações: sem dados" in md
    # nenhum rótulo técnico em inglês nas seções geradas
    for ingles in ("hook", "summary", "angle", "structure", "what_happens", "creative_id"):
        assert not re.search(rf"\b{ingles}\b", md.split("## Roteiros modelados")[0].lower()
                             .replace("stop wasting", "")), ingles


def test_exportar_de_novo_sobrescreve_sem_duplicar(db_session, dirs):
    media, export = dirs
    creative = make_full(db_session, media)
    r1 = export_creative(db_session, creative.id, export_dir=export, media_dir=media, now=NOW)
    r2 = export_creative(db_session, creative.id, export_dir=export, media_dir=media, now=NOW)
    assert r1.path == r2.path
    assert len(list(r1.path.parent.glob("*.md"))) == 1
    assert len(list((r1.path.parent / "arquivos").iterdir())) == 5


def test_criativo_sem_midia_nem_analise_exporta_sem_erro(db_session, dirs):
    media, export = dirs
    creative = make_creative(db_session, make_page(db_session, name="Loja Sem Foto"),
                             body_text="Só texto")
    db_session.commit()
    res = export_creative(db_session, creative.id, export_dir=export, media_dir=media, now=NOW)

    assert res.path == export / "loja-sem-foto" / f"{creative.id}-sem-titulo.md"
    assert res.files_copied == []
    assert not (res.path.parent / "arquivos").exists()
    md = res.path.read_text(encoding="utf-8")
    assert "# Só texto" in md and "![[" not in md
    for ausente in ("## Mídia", "## Transcrição", "## Anatomia", "## Roteiros", "## Funil"):
        assert ausente not in md
    assert "produto:" not in md and "biblioteca_oficial" not in md


def test_arquivo_de_midia_que_sumiu_do_disco_e_ignorado(db_session, dirs):
    media, export = dirs
    creative = make_creative(db_session)
    db_session.add(MediaAsset(creative_id=creative.id, kind="thumb", position=0,
                              path="1/1/thumb-0.jpg", status="ok"))
    db_session.add(MediaAsset(creative_id=creative.id, kind="image", position=0,
                              path="../fora.jpg", status="ok"))
    (media.parent / "fora.jpg").write_bytes(b"x")
    db_session.commit()
    res = export_creative(db_session, creative.id, export_dir=export, media_dir=media, now=NOW)
    assert res.files_copied == []


def test_sem_fala_detectada(db_session, dirs):
    media, export = dirs
    creative = make_creative(db_session)
    db_session.add(CreativeAnalysis(creative_id=creative.id, transcript="", transcribed_at=NOW))
    db_session.commit()
    res = export_creative(db_session, creative.id, export_dir=export, media_dir=media, now=NOW)
    assert "Nenhuma fala detectada no vídeo." in res.path.read_text(encoding="utf-8")


def test_video_sem_audio(db_session, dirs):
    media, export = dirs
    creative = make_creative(db_session)
    db_session.add(CreativeAnalysis(creative_id=creative.id, transcript="", no_audio=True,
                                    transcribed_at=NOW))
    db_session.commit()
    res = export_creative(db_session, creative.id, export_dir=export, media_dir=media, now=NOW)
    texto = res.path.read_text(encoding="utf-8")
    assert "Vídeo sem áudio" in texto and "Nenhuma fala detectada" not in texto


def test_criativo_inexistente(db_session, dirs):
    media, export = dirs
    with pytest.raises(LookupError):
        export_creative(db_session, 987654, export_dir=export, media_dir=media)


def test_rota_exporta_e_404(client, db_session, dirs, monkeypatch):
    media, export = dirs
    monkeypatch.setattr(settings, "media_dir", media)
    monkeypatch.setattr(settings, "export_dir", export)
    creative = make_full(db_session, media)
    resp = client.post(f"/api/creatives/{creative.id}/export")
    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["files"] == 5
    assert corpo["path"].endswith(f"{creative.id}-chega-de-pelo-no-sofa.md")
    assert (export / "escova-magica-pet" / f"{creative.id}-chega-de-pelo-no-sofa.md").is_file()

    nao = client.post("/api/creatives/987654/export")
    assert nao.status_code == 404
    assert nao.json()["detail"] == "Criativo não encontrado."
