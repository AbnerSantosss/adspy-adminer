"""Testes do coletor falso e da escolha do coletor (sem banco, sem internet)."""

from pathlib import Path

import pytest

from adspy.collector import base
from adspy.collector.base import CollectorUnavailable, CollectResult, get_collector
from adspy.collector.fixture import FixtureCollector
from adspy.collector.parse import iter_fixture, parse_many

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def coletor():
    return FixtureCollector(fixture_dir=FIXTURES)


@pytest.mark.parametrize(
    "pais, arquivo, total",
    [
        ("BR", "ads-br-501.jsonl", 501),
        ("US", "ads-us-100.jsonl", 100),
        ("MX", "ads-mx-107.jsonl", 107),
    ],
)
def test_palavra_chave_mapeia_pais_para_arquivo(coletor, pais, arquivo, total):
    r = coletor.collect_keyword("qualquer termo", pais, 10_000)
    assert isinstance(r, CollectResult)
    assert len(r.ads) == total == len(list(iter_fixture(FIXTURES / arquivo)))
    assert r.complete is True and r.blocked is False and r.error is None
    assert all(isinstance(a, dict) for a in r.ads)


def test_respeita_max_ads(coletor):
    r = coletor.collect_keyword("x", "BR", 50)
    assert len(r.ads) == 50
    assert r.ads == list(iter_fixture(FIXTURES / "ads-br-501.jsonl"))[:50]


def test_pais_em_minusculas_e_pais_sem_arquivo(coletor):
    assert len(coletor.collect_keyword("x", "br", 5).ads) == 5
    r = coletor.collect_keyword("x", "AR", 5)
    assert r.ads == [] and r.complete is False and "AR" in r.error


def test_pagina_devolve_o_arquivo_do_varejo_original(coletor):
    r = coletor.collect_page("123", "BR", 3000)
    assert len(r.ads) == 42 and r.complete is True and r.error is None
    assert len({a["page_id"] for a in r.ads}) == 1
    assert len(parse_many(r.ads)) == 42


def test_mapeamento_pode_ser_trocado(tmp_path):
    arq = tmp_path / "um.jsonl"
    arq.write_text(
        (FIXTURES / "ads-us-100.jsonl").read_text(encoding="utf-8").splitlines()[0] + "\n",
        encoding="utf-8",
    )
    c = FixtureCollector(
        fixture_dir=tmp_path, keyword_files={"BR": "um.jsonl"}, page_files={"7": "um.jsonl"}
    )
    assert len(c.collect_keyword("x", "BR", 10).ads) == 1
    assert len(c.collect_page("7", "BR").ads) == 1
    assert c.collect_keyword("x", "US", 10).error  # US não está mais no mapeamento


def test_arquivo_ausente_vira_erro_em_portugues(tmp_path):
    r = FixtureCollector(fixture_dir=tmp_path).collect_keyword("x", "BR", 10)
    assert r.ads == [] and "não encontrado" in r.error


def test_get_collector(monkeypatch):
    monkeypatch.setattr(base.settings, "collector", "fixture")
    assert isinstance(get_collector(), FixtureCollector)
    monkeypatch.setattr(base.settings, "collector", "inexistente")
    with pytest.raises(CollectorUnavailable, match="desconhecido"):
        get_collector()
