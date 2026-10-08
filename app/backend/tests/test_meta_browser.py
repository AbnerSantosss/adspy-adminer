"""Testes do coletor real, só as partes sem navegador e sem internet (F1-06)."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from adspy.collector import meta_browser as mb
from adspy.collector.parse import parse_ad

SAMPLE = Path(__file__).parent / "fixtures" / "graphql-raw-sample.json"


@pytest.fixture(scope="module")
def sample_text() -> str:
    return SAMPLE.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- leitura do JSON


def test_sample_has_graphql_prefix(sample_text):
    assert sample_text.startswith("for (;;);")


def test_extract_ads_from_response_sample(sample_text):
    ads, page_info = mb.extract_ads_from_response(sample_text)
    assert len(ads) == 3
    assert all(a["ad_archive_id"] for a in ads)
    assert len({a["ad_archive_id"] for a in ads}) == 3
    # fim de lista (H3): a Meta diz que não há próxima página
    assert page_info["has_next_page"] is False
    assert "end_cursor" in page_info
    # o anúncio bruto passa pelo parser da ingestão
    rec = parse_ad(ads[0])
    assert rec.ad_archive_id == ads[0]["ad_archive_id"]
    assert rec.page_name == "Loja Exemplo"


def test_extract_ads_without_prefix_and_pretty_printed(sample_text):
    pretty = json.dumps(json.loads(sample_text[len("for (;;);") :]), indent=2)
    ads, info = mb.extract_ads_from_response(pretty)
    assert len(ads) == 3
    assert info["has_next_page"] is False


def test_extract_ads_one_json_per_line(sample_text):
    other = json.dumps({"data": {"outra": 1}})
    ads, _ = mb.extract_ads_from_response(sample_text + "\n" + other + "\n")
    assert len(ads) == 3


@pytest.mark.parametrize(
    "text", ["", "   ", "não é json", "for (;;);", "for (;;);{quebrado", "[1, 2, 3]", "null"]
)
def test_extract_ads_invalid_text(text):
    assert mb.extract_ads_from_response(text) == ([], {})


def test_extract_ads_not_a_string():
    assert mb.extract_ads_from_response(None) == ([], {})  # type: ignore[arg-type]


def test_connection_nested_deep_like_html_block(sample_text):
    inner = json.loads(sample_text[len("for (;;);") :])
    block = json.dumps({"require": [[None, None, None, [{"__bbox": {"result": inner}}]]]})
    ads, info = mb.extract_ads_from_json_blocks(
        [block, "{quebrado search_results_connection", "sem a chave"]
    )
    assert len(ads) == 3
    assert info == {"has_next_page": False, "end_cursor": ""}


def test_page_info_missing():
    doc = {
        "search_results_connection": {
            "edges": [{"node": {"collated_results": [{"ad_archive_id": "1"}]}}]
        }
    }
    ads, info = mb.extract_ads_from_response(json.dumps(doc))
    assert [a["ad_archive_id"] for a in ads] == ["1"]
    assert info == {}


def test_graphql_has_errors():
    assert mb.graphql_has_errors('for (;;);{"errors":[{"message":"x"}]}')
    assert not mb.graphql_has_errors('{"data": {}}')
    assert not mb.graphql_has_errors("lixo")


def test_graphql_errors_with_results_is_not_error(sample_text):
    inner = json.loads(sample_text[len("for (;;);") :])
    inner["errors"] = [{"message": "parcial"}]
    assert not mb.graphql_has_errors(json.dumps(inner))


# --------------------------------------------------------------------------- URL


def test_build_url_keyword():
    url = mb.build_url("BR", term="pagamento na entrega")
    parsed = urlparse(url)
    assert parsed.netloc == "www.facebook.com" and parsed.path == "/ads/library/"
    q = parse_qs(parsed.query)
    assert q["q"] == ["pagamento na entrega"]
    assert q["search_type"] == ["keyword_unordered"]
    assert q["country"] == ["BR"]
    assert q["active_status"] == ["active"]
    assert q["ad_type"] == ["all"]
    assert q["media_type"] == ["all"]
    assert "view_all_page_id" not in q


def test_build_url_page():
    q = parse_qs(urlparse(mb.build_url("MX", page_id="998419193365084")).query)
    assert q["view_all_page_id"] == ["998419193365084"]
    assert q["search_type"] == ["page"]
    assert q["country"] == ["MX"]
    assert "q" not in q


def test_build_url_requires_term_or_page():
    with pytest.raises(ValueError):
        mb.build_url("BR")


# --------------------------------------------------------------------------- fim de lista


def test_update_streak():
    assert mb.update_streak(3, 0) == 4
    assert mb.update_streak(7, 2) == 0


def test_stop_after_eight_scrolls_without_news():
    streak = 0
    stops = []
    for gained in [5, 0, 0, 0, 0, 0, 0, 0, 0, 3]:
        streak = mb.update_streak(streak, gained)
        stops.append(
            mb.loop_stop_reason(total=50, max_ads=100, no_news_streak=streak, has_next_page=None)
        )
    # para exatamente na oitava rolagem seguida sem novidade (índice 8) e não antes
    assert stops[:8] == [None] * 8
    assert stops[8] == "sem_novidade"
    assert stops[9] is None  # chegou anúncio novo: zera a contagem


def test_stop_reasons_priority():
    f = mb.loop_stop_reason
    assert f(total=10, max_ads=100, no_news_streak=0, has_next_page=True) is None
    assert f(total=100, max_ads=100, no_news_streak=0, has_next_page=True) == "max_ads"
    assert f(total=10, max_ads=100, no_news_streak=0, has_next_page=False) == "fim_da_lista"
    assert f(total=200, max_ads=100, no_news_streak=9, has_next_page=False) == "fim_da_lista"


def test_is_complete():
    c = mb.is_complete
    assert c("fim_da_lista", has_next_page=False, truncated=False)
    assert not c("fim_da_lista", has_next_page=False, truncated=True)
    assert not c("max_ads", has_next_page=True, truncated=False)
    assert not c("tempo", has_next_page=None, truncated=False)
    assert c("sem_novidade", has_next_page=None, truncated=False)
    assert not c("sem_novidade", has_next_page=True, truncated=False)  # a Meta dizia que havia mais
    assert not c(None, has_next_page=None, truncated=False)


# --------------------------------------------------------------------------- bloqueio


@pytest.mark.parametrize(
    "text",
    [
        "Você está temporariamente bloqueado",
        "VOCÊ ESTÁ TEMPORARIAMENTE BLOQUEADO de usar este recurso",
        "You're Temporarily Blocked",
        "Verificação de segurança necessária",
        "Please complete the CAPTCHA",
    ],
)
def test_detect_block_text_hard(text):
    assert mb.detect_block_text(text, ads_seen=0)
    assert mb.detect_block_text(text, ads_seen=120)


def test_detect_block_text_login_only_without_ads():
    text = "Faça login para continuar"
    assert mb.detect_block_text(text, ads_seen=0)
    assert mb.detect_block_text(text, ads_seen=10) is None


@pytest.mark.parametrize(
    "text", [None, "", "Biblioteca de Anúncios  Pagamento na entrega  30 resultados"]
)
def test_detect_block_text_clean(text):
    assert mb.detect_block_text(text, ads_seen=0) is None


def test_detect_block_url():
    assert mb.detect_block_url("https://www.facebook.com/checkpoint/1501092823525282/")
    assert mb.detect_block_url("https://www.facebook.com/login/?next=x")
    assert mb.detect_block_url("https://www.facebook.com/login.php")
    ok = "https://www.facebook.com/ads/library/?q=login&search_type=keyword_unordered"
    assert mb.detect_block_url(ok) is None  # "login" só na busca não conta
    assert mb.detect_block_url(None) is None


def test_looks_empty():
    assert mb.looks_empty("Nenhum anúncio corresponde à sua busca")
    assert not mb.looks_empty("30 resultados")


# --------------------------------------------------------------------------- módulo


def test_module_imports_without_browser():
    # a imagem `api` não tem Chromium: criar o coletor não abre navegador
    c = mb.MetaBrowserCollector(max_minutes=1)
    assert c.max_minutes == 1 and c.headless


def test_collect_result_has_expected_fields():
    res = mb._make_result(
        ads=[{"ad_archive_id": "1"}], complete=True, blocked=False, error=None, coisa_inexistente=1
    )
    assert res.ads == [{"ad_archive_id": "1"}]
    assert res.complete is True and res.blocked is False and res.error is None
