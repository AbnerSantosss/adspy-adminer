from __future__ import annotations

from sqlalchemy import func, select

from adspy.models import (
    DomainRule,
    Keyword,
    LexiconTerm,
    SavedFilter,
    Setting,
    TechSignature,
)
from adspy.seeds import run_seeds

MODELOS = [DomainRule, TechSignature, Setting, SavedFilter, Keyword, LexiconTerm]


def _contagens(session):
    return {m.__tablename__: session.scalar(select(func.count()).select_from(m)) for m in MODELOS}


def test_seeds_idempotentes(db_session):
    run_seeds(db_session)
    primeira = _contagens(db_session)
    assert all(n > 0 for n in primeira.values())

    segunda_execucao = run_seeds(db_session)
    assert _contagens(db_session) == primeira
    assert all(n == 0 for n in segunda_execucao.values())


def test_seeds_conteudo_principal(db_session):
    run_seeds(db_session)

    regras = dict(db_session.execute(select(DomainRule.domain, DomainRule.destination)).all())
    assert regras["wa.me"] == "whatsapp"
    assert regras["instagram.com"] == "social"
    assert regras["play.google.com"] == "app"
    assert regras["amazon.com.br"] == "marketplace"

    categorias = set(db_session.scalars(select(TechSignature.category)))
    assert categorias == {"checkout", "info_platform", "store_platform", "vsl_player", "pixel"}
    nomes = set(db_session.scalars(select(TechSignature.name)))
    for esperado in ["Shopify", "CartPanda", "Kiwify", "VTurb", "ThriveCart", "Meta", "TikTok"]:
        assert esperado in nomes

    pesos = db_session.get(Setting, "score_weights").value
    assert pesos == {
        "longevity": 30, "variations": 35, "growth": 20, "replication": 15, "impressions": 0,
    }
    assert db_session.get(Setting, "collect_market_weights").value == {
        "br": 40, "us": 25, "latam": 25, "europe": 7, "others": 3,
    }
    assert db_session.get(Setting, "collect_paused_until").value is None
    assert db_session.get(Setting, "ai_on").value is True
    assert db_session.get(Setting, "ai_enabled") is None  # legado, não é mais gravado
    assert set(db_session.get(Setting, "ai_routing").value.values()) == {"padrao"}

    ativas = db_session.scalars(select(Keyword).where(Keyword.active.is_(True))).all()
    # plano v3: Brasil, Estados Unidos e América Latina nascem ligados; o resto, desligado
    assert {k.country for k in ativas} == {"BR", "US", "MX", "CO", "CL", "PE", "AR"}
    assert all(k.next_run_at for k in ativas)
    assert {k.language for k in ativas if k.country == "US"} == {"en"}
    assert {k.language for k in ativas if k.country == "MX"} == {"es"}
    inativas = db_session.scalars(select(Keyword).where(Keyword.active.is_(False))).all()
    assert {k.country for k in inativas} == {"PT", "ES", "IT", "DE", "FR", "CA", "GB", "AU"}
    assert all(k.next_run_at is None for k in inativas)

    builtin = db_session.scalars(select(SavedFilter).where(SavedFilter.builtin.is_(True))).all()
    assert len(builtin) == 12


def test_seeds_nao_sobrescrevem_edicao_do_usuario(db_session):
    run_seeds(db_session)
    cfg = db_session.get(Setting, "media_policy")
    cfg.value = {"max_gb": 10, "archive_min_badge": "campeao"}
    db_session.commit()

    run_seeds(db_session)
    db_session.expire_all()
    assert db_session.get(Setting, "media_policy").value["max_gb"] == 10
