"""Testes de collector/parse.py (sem banco, sem internet)."""

from datetime import date
from pathlib import Path

import pytest

from adspy.collector.parse import (
    AdRecord,
    group_active_ads,
    iter_fixture,
    parse_ad,
    parse_many,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def raws_br():
    return list(iter_fixture(FIXTURES / "ads-br-501.jsonl"))


@pytest.fixture(scope="module")
def records_br(raws_br):
    return parse_many(raws_br)


def test_501_anuncios_viram_registros(raws_br, records_br):
    assert len(raws_br) == 501
    assert len(records_br) == 501
    assert all(isinstance(r, AdRecord) for r in records_br)
    assert all(r.ad_archive_id and r.page_id and r.creative_key for r in records_br)
    assert all(r.raw for r in records_br)
    assert len({r.ad_archive_id for r in records_br}) == 501


def test_cobertura_de_link_e_texto(records_br):
    com_link = sum(1 for r in records_br if r.link_url)
    com_texto = sum(1 for r in records_br if r.body_text)
    print(f"com link: {com_link} | com texto: {com_texto}")
    assert com_link >= 480
    assert com_texto >= 490


def test_chave_do_criativo(records_br):
    for r in records_br:
        if r.collation_id:
            assert r.creative_key == r.collation_id
        else:
            assert r.creative_key == f"solo:{r.ad_archive_id}"


def test_datas_viram_date(records_br):
    com_data = [r for r in records_br if r.start_date]
    assert len(com_data) >= 490
    assert all(type(r.start_date) is date for r in com_data)
    # 1760425200 = 2025-10-14 07:00 UTC -> 04:00 em São Paulo
    primeiro = records_br[0]
    assert primeiro.start_date == date(2025, 10, 14)


def test_data_usa_fuso_de_sao_paulo():
    # 2025-10-14 01:00 UTC ainda é dia 13 em São Paulo (UTC-3)
    r = parse_ad({"ad_archive_id": "1", "start_date": 1760403600, "end_date": None})
    assert r.start_date == date(2025, 10, 13)
    assert r.end_date is None


def test_miniatura_e_formato(records_br):
    assert sum(1 for r in records_br if r.thumb_url) >= 480
    assert all(r.display_format for r in records_br)
    com_video = [r for r in records_br if r.video_hd_url or r.video_sd_url]
    assert com_video, "a fixture tem vídeos"


def test_carrossel_da_fixture_usa_card_quando_faltam_campos(records_br):
    """Se algum anúncio da fixture tem link/texto só nos cards, o registro deve refletir isso."""
    for r in records_br:
        snap = r.raw.get("snapshot") or {}
        cards = snap.get("cards") or []
        if cards and not snap.get("link_url"):
            esperado = next((c.get("link_url") for c in cards if c.get("link_url")), None)
            assert r.link_url == (esperado or None)
        body = snap.get("body")
        if cards and not (isinstance(body, dict) and body.get("text")):
            esperado = next((c.get("body") for c in cards if c.get("body")), None)
            assert r.body_text == (esperado or None)


def test_carrossel_sintetico_cai_no_card():
    raw = {
        "ad_archive_id": "99",
        "collation_id": None,
        "is_active": True,
        "page_id": "7",
        "page_name": "Loja",
        "snapshot": {
            "link_url": None,
            "body": {"text": ""},
            "display_format": "CAROUSEL",
            "images": [],
            "videos": [],
            "cards": [
                {"body": "", "link_url": "", "original_image_url": ""},
                {
                    "body": "Texto do card",
                    "link_url": "https://loja.com.br/p/x?utm=1",
                    "original_image_url": "https://cdn/img1.jpg",
                    "video_hd_url": None,
                },
                {"body": "Outro", "link_url": "https://outra.com", "resized_image_url": "https://cdn/img2.jpg"},
            ],
        },
    }
    r = parse_ad(raw)
    assert r.link_url == "https://loja.com.br/p/x?utm=1"
    assert r.body_text == "Texto do card"
    assert r.thumb_url == "https://cdn/img1.jpg"
    assert r.card_count == 3
    assert r.creative_key == "solo:99"


def test_body_como_string_e_video_no_card():
    raw = {
        "ad_archive_id": "5",
        "snapshot": {
            "body": "texto direto",
            "cards": [
                {"video_hd_url": "https://v/hd.mp4", "video_sd_url": "https://v/sd.mp4",
                 "video_preview_image_url": "https://v/p.jpg"},
            ],
        },
    }
    r = parse_ad(raw)
    assert r.body_text == "texto direto"
    assert r.video_hd_url == "https://v/hd.mp4"
    assert r.video_sd_url == "https://v/sd.mp4"
    assert r.thumb_url == "https://v/p.jpg"


def test_tolerante_a_campos_ausentes():
    r = parse_ad({})
    assert r.ad_archive_id == ""
    assert r.creative_key == "solo:"
    assert r.display_format == "UNKNOWN"
    assert r.link_url is None and r.body_text is None and r.thumb_url is None
    assert r.image_urls == [] and r.page_categories == [] and r.publisher_platform == []
    r = parse_ad({"ad_archive_id": "1", "snapshot": None, "publisher_platform": None})
    assert r.card_count == 0
    snap = {"body": None, "cards": None, "videos": None, "images": None}
    r = parse_ad({"ad_archive_id": "1", "snapshot": snap})
    assert r.body_text is None


def test_iter_fixture_aceita_anuncio_direto(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_text('{"ad": {"ad_archive_id": "1"}}\n\n{"ad_archive_id": "2"}\n', encoding="utf-8")
    assert [a["ad_archive_id"] for a in iter_fixture(p)] == ["1", "2"]


def test_group_active_ads_pagina_varejo_original():
    recs = parse_many(iter_fixture(FIXTURES / "page-varejo-original-42.jsonl"))
    assert len(recs) == 42
    grupos = group_active_ads(recs)
    assert len(grupos) == 4
    assert sum(grupos.values()) == 42
    assert sorted(grupos.values(), reverse=True) == [17, 12, 10, 3]


def test_group_active_ads_sem_collation_count():
    def mk(i, key=None, count=None):
        return parse_ad({"ad_archive_id": str(i), "collation_id": key, "collation_count": count})

    recs = [mk(1, "A"), mk(2, "A"), mk(3, "A"), mk(4), mk(5, "B", 4), mk(6, "B", 2)]
    g = group_active_ads(recs)
    assert g["A"] == 3  # sem contagem: ids distintos
    assert g["solo:4"] == 1  # mínimo 1
    assert g["B"] == 4  # maior collation_count
    # anúncio repetido não infla a contagem
    assert group_active_ads([mk(1, "A"), mk(1, "A")])["A"] == 1
