"""Carga inicial idempotente: rodar de novo não duplica nem sobrescreve edições do usuário."""

from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.models import (
    DomainRule,
    Keyword,
    LexiconTerm,
    SavedFilter,
    Setting,
    TechSignature,
)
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


# Campos que a semente pode corrigir numa linha dela (source='semente' e ativa). `collect`,
# `verified` e `active` são do usuário depois da primeira carga; linhas 'usuario' e desativadas
# nunca são tocadas.
_LEXICON_UPDATABLE = (
    "concept", "key", "display", "weight", "is_prefix", "short_guard", "exact_phrase",
)


def _lexicon_key(dimension: str, niche: str | None, lang: str, term: str, kind: str) -> tuple:
    """Mesma chave do índice único `ux_lexicon_terms_expr`."""
    return (dimension, niche or "", lang, term, kind)


def _differs(campo: str, atual: object, novo: object) -> bool:
    if campo == "weight":
        return abs(float(atual or 0) - float(novo or 0)) > 1e-4  # a coluna é REAL
    return atual != novo


def _lexicon_term_key(dimension: str, niche: str | None, lang: str, term: str) -> tuple:
    """A chave do léxico sem o tipo: o mesmo termo, que a semente pode ter mudado de tipo."""
    return (dimension, niche or "", lang, term)


def seed_lexicon(session: Session) -> int:
    """Léxico de nichos sensíveis (plano v5): insere os termos da semente que faltam e corrige as
    linhas da semente que mudaram. Se algo mudou, sobe `lexicon_version`. Devolve quantas linhas
    foram criadas, corrigidas ou desativadas (0 na segunda execução).

    Troca de tipo (N1b): o tipo faz parte da chave, então a linha antiga ("impoten*" forte) não
    casa com a nova ("impoten*" médio). Linha da semente, ativa, do mesmo termo (dimensão, nicho,
    idioma) e cujo tipo saiu da semente é corrigida no lugar: mantém id, `collect`, `verified` e
    a contagem de acertos. Negativo nunca vira positivo nem o contrário (aí entra linha nova).
    Linha da semente, ativa, que saiu da semente e não foi aproveitada é desativada. Linhas de
    usuário, mineradas e as já desativadas nunca são tocadas."""
    # importação tardia: adspy.lexicon.static importa adspy.seeds (ciclo no carregamento)
    from adspy.lexicon.store import bump_lexicon_version
    from adspy.seeds.lexicon_sensitive import seed_rows

    todas = list(session.scalars(select(LexiconTerm).order_by(LexiconTerm.id)))
    existentes = {
        _lexicon_key(t.dimension, t.niche, t.lang, t.term, t.kind): t for t in todas
    }
    semente: dict[tuple, dict] = {}
    for r in seed_rows():
        chave = _lexicon_key(r["dimension"], r["niche"], r["lang"], r["term"], r["kind"])
        semente.setdefault(chave, r)
    # linhas da semente, ativas, cujo tipo saiu da semente: candidatas a troca de tipo
    orfas: dict[tuple, list[LexiconTerm]] = {}
    for chave, t in existentes.items():
        if chave not in semente and t.source == "semente" and t.active:
            orfas.setdefault(
                _lexicon_term_key(t.dimension, t.niche, t.lang, t.term), []
            ).append(t)

    novas: list[dict] = []
    corrigidas = 0
    for chave, r in semente.items():
        atual = existentes.get(chave)
        mudou = False
        if atual is None:
            livres = orfas.get(_lexicon_term_key(r["dimension"], r["niche"], r["lang"], r["term"]))
            negativo = r["kind"] == "negativo"
            atual = next((t for t in livres or () if (t.kind == "negativo") == negativo), None)
            if atual is None:
                novas.append(r)
                continue
            livres.remove(atual)
            atual.kind = r["kind"]
            mudou = True
        elif atual.source != "semente" or not atual.active:
            continue
        for campo in _LEXICON_UPDATABLE:
            if _differs(campo, getattr(atual, campo), r[campo]):
                setattr(atual, campo, r[campo])
                mudou = True
        if mudou:
            atual.updated_at = func.now()
            corrigidas += 1
    desativadas = 0
    for livres in orfas.values():
        for t in livres:
            t.active = False
            t.updated_at = func.now()
            desativadas += 1
    if corrigidas or desativadas:
        # a troca de tipo precisa chegar ao banco antes de inserir as linhas novas
        session.flush()
    criadas = 0
    for i in range(0, len(novas), 1000):
        stmt = (
            pg_insert(LexiconTerm)
            .values(novas[i : i + 1000])
            .on_conflict_do_nothing()
            .returning(LexiconTerm.id)
        )
        criadas += len(session.execute(stmt).all())
    if criadas or corrigidas or desativadas:
        session.flush()
        bump_lexicon_version(session)
    return criadas + corrigidas + desativadas


def run_seeds(session: Session) -> dict[str, int]:
    """Roda todas as cargas iniciais. Devolve quantas linhas novas cada uma criou."""
    resultado = {
        "domain_rules": seed_domain_rules(session),
        "tech_signatures": seed_tech_signatures(session),
        "settings": seed_settings(session),
        "lexicon_terms": seed_lexicon(session),
        "saved_filters": seed_saved_filters(session),
        "keywords": seed_keywords(session),
    }
    session.commit()
    for nome, n in resultado.items():
        log.info("Carga inicial %s: %s linha(s) nova(s)", nome, n)
    return resultado
