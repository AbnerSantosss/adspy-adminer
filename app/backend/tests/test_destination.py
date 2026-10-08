"""Testes de ingest/destination.py (sem banco, sem internet)."""

from collections import Counter
from pathlib import Path

import pytest

from adspy.collector.parse import iter_fixture, parse_many
from adspy.ingest.destination import (
    DEFAULT_DOMAIN_RULES,
    classify_destination,
    host_of,
    is_qualified,
    registrable_domain,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize(
    "url, esperado",
    [
        ("https://api.whatsapp.com/send?phone=5511999999999&text=oi", "whatsapp"),
        ("https://wa.me/5511999999999?text=oi", "whatsapp"),
        ("https://wa.link/abc123", "whatsapp"),
        ("https://www.instagram.com/lojax/", "social"),
        ("https://m.facebook.com/lojax", "social"),
        ("https://fb.me/x", "social"),
        ("https://youtu.be/abc", "social"),
        ("http://play.google.com/store/apps/details?id=br.com.mottu", "app"),
        ("https://apps.apple.com/br/app/x/id1", "app"),
        ("https://shopee.com.br/produto-x-i.1.2", "marketplace"),
        ("https://produto.mercadolivre.com.br/MLB-123", "marketplace"),
        ("https://www.amazon.com.br/dp/B0", "marketplace"),
        ("https://lojax.com.br/products/escova?utm_source=fb", "site"),
        ("https://www.cielo.com.br/", "site"),
        ("https://pay.kiwify.com.br/ABC123", "site"),
        (None, "sem_link"),
        ("", "sem_link"),
        ("   ", "sem_link"),
    ],
)
def test_classificacao(url, esperado):
    assert classify_destination(url) == esperado


def test_link_via_redirecionador_do_facebook():
    u = "https://l.facebook.com/l.php?u=https%3A%2F%2Fapi.whatsapp.com%2Fsend%3Fphone%3D5511&h=AT0"
    assert classify_destination(u) == "whatsapp"
    u = "https://lm.facebook.com/l.php?u=https%3A%2F%2Flojax.com.br%2Fproducts%2Fx%3Futm%3D1"
    assert classify_destination(u) == "site"
    # sem parâmetro u, cai na regra do próprio facebook.com
    assert classify_destination("https://l.facebook.com/l.php") == "social"


def test_regras_customizadas():
    rules = {"lojax.com.br": "marketplace"}
    assert classify_destination("https://www.lojax.com.br/x", rules) == "marketplace"
    assert classify_destination("https://sub.lojax.com.br/x", rules) == "marketplace"
    assert classify_destination("https://wa.me/55", rules) == "site"


def test_host_e_dominio_registravel():
    assert host_of("HTTPS://WWW.Exemplo.com.br/a?b=1") == "exemplo.com.br"
    assert host_of("exemplo.com/x") == "exemplo.com"
    assert host_of(None) is None
    assert host_of("") is None
    assert registrable_domain("loja.exemplo.com.br") == "exemplo.com.br"
    assert registrable_domain("api.whatsapp.com") == "whatsapp.com"
    assert registrable_domain(None) is None


def test_regras_iniciais_completas():
    assert DEFAULT_DOMAIN_RULES["wa.me"] == "whatsapp"
    assert DEFAULT_DOMAIN_RULES["t.me"] == "social"
    assert DEFAULT_DOMAIN_RULES["onelink.me"] == "app"
    assert DEFAULT_DOMAIN_RULES["temu.com"] == "marketplace"
    assert Counter(DEFAULT_DOMAIN_RULES.values()) == {
        "whatsapp": 4, "social": 10, "app": 4, "marketplace": 11,
    }


def test_is_qualified():
    assert is_qualified("site", "VIDEO") is True
    assert is_qualified("site", "DPA") is False
    assert is_qualified("whatsapp", "VIDEO") is False
    assert is_qualified("sem_link", "IMAGE") is False


def test_distribuicao_nos_501_anuncios():
    recs = parse_many(iter_fixture(FIXTURES / "ads-br-501.jsonl"))
    dest = [classify_destination(r.link_url) for r in recs]
    dist = Counter(dest)
    qualificados = sum(
        1 for d, r in zip(dest, recs, strict=True) if is_qualified(d, r.display_format)
    )
    print(f"\ndistribuicao: {dict(dist)} | qualificados: {qualificados}")
    assert sum(dist.values()) == 501
    assert 200 <= dist["whatsapp"] <= 235  # análise: ≈ 217 (medido: 217)
    assert 120 <= dist["social"] <= 140  # análise: ≈ 130 (medido: 130)
    assert 30 <= dist["app"] <= 45  # análise: 37 (medido: 37)
    # "site" inclui os 24 DPA (loja que não é qualificada);
    # análise: ≈ 90 (medido: 104; 80 qualificados)
    assert 70 <= dist["site"] <= 115
    assert 60 <= qualificados <= 100
    assert dist["sem_link"] <= 20
    # DPA: 24 anúncios, todos para site
    dpa = [d for d, r in zip(dest, recs, strict=True) if r.display_format == "DPA"]
    assert len(dpa) == 24 and set(dpa) == {"site"}
