"""Carga inicial idempotente: rodar de novo não duplica nem sobrescreve edições do usuário."""

from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.models import DomainRule, Keyword, SavedFilter, Setting, TechSignature
from adspy.seeds import data

log = logging.getLogger(__name__)


def seed_domain_rules(session: Session) -> int:
    linhas = [
        {"domain": dominio, "destination": destino}
        for destino, dominios in data.DOMAIN_RULES.items()
        for dominio in dominios
    ]
    stmt = (
        pg_insert(DomainRule)
        .values(linhas)
        .on_conflict_do_nothing(index_elements=["domain"])
        .returning(DomainRule.domain)
    )
    return len(session.execute(stmt).all())


def seed_tech_signatures(session: Session) -> int:
    existentes = set(
        session.execute(
            select(
                TechSignature.name, TechSignature.category, TechSignature.pattern,
                TechSignature.match_in,
            )
        ).all()
    )
    novas = [
        s for s in data.TECH_SIGNATURES
        if (s["name"], s["category"], s["pattern"], s["match_in"]) not in existentes
    ]
    if novas:
        session.execute(pg_insert(TechSignature).values(novas))
    return len(novas)


def seed_settings(session: Session) -> int:
    padroes = dict(data.SETTINGS_DEFAULTS_STATIC)
    padroes["export_dir"] = settings.export_dir
    n = 0
    for chave, valor in padroes.items():
        # None vira JSON null (a coluna é NOT NULL); chaves já existentes não são tocadas
        stmt = (
            pg_insert(Setting)
            .values(key=chave, value=valor)
            .on_conflict_do_nothing(index_elements=["key"])
            .returning(Setting.key)
        )
        n += len(session.execute(stmt).all())
    return n


def seed_saved_filters(session: Session) -> int:
    existentes = set(
        session.execute(select(SavedFilter.name).where(SavedFilter.builtin.is_(True))).scalars()
    )
    novas = [
        {**f, "builtin": True} for f in data.SAVED_FILTERS if f["name"] not in existentes
    ]
    if novas:
        session.execute(pg_insert(SavedFilter).values(novas))
    return len(novas)


def seed_keywords(session: Session) -> int:
    n = 0
    sementes = [(*k, None) for k in data.SEED_KEYWORDS] + [
        (*k, data.ADULT_KEYWORD_NICHE) for k in data.SEED_ADULT_KEYWORDS
    ] + [(*k, data.HEALTH_KEYWORD_NICHE) for k in data.SEED_HEALTH_KEYWORDS]
    for termo, pais, idioma, ativa, nicho in sementes:
        valores = {
            "term": termo,
            "country": pais,
            "language": idioma,
            "niche": nicho,
            "active": ativa,
            "interval_h": 24,
            "max_ads": 500,
            "next_run_at": func.now() if ativa else None,
        }
        stmt = (
            pg_insert(Keyword)
            .values(**valores)
            .on_conflict_do_nothing(index_elements=["term", "country"])
            .returning(Keyword.id)
        )
        n += len(session.execute(stmt).all())
    return n


def run_seeds(session: Session) -> dict[str, int]:
    """Roda todas as cargas iniciais. Devolve quantas linhas novas cada uma criou."""
    resultado = {
        "domain_rules": seed_domain_rules(session),
        "tech_signatures": seed_tech_signatures(session),
        "settings": seed_settings(session),
        "saved_filters": seed_saved_filters(session),
        "keywords": seed_keywords(session),
    }
    session.commit()
    for nome, n in resultado.items():
        log.info("Carga inicial %s: %s linha(s) nova(s)", nome, n)
    return resultado
