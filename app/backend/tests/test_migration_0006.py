"""Migração 0006 (nichos sensíveis) rodada num esquema à parte do banco de testes.

Não usa `alembic/env.py` (que aponta para o banco de verdade): carrega os arquivos de
`alembic/versions` e roda `upgrade()`/`downgrade()` direto, dentro de uma transação que é
desfeita no fim. Confere que o resultado bate com os modelos nos objetos da 0006, que o
downgrade tira só o que ela criou e que o upgrade roda de novo depois dele.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import NullPool

from adspy.config import settings
from adspy.models import Base

ESQUEMA = "mig0006"
VERSOES = Path(__file__).resolve().parents[1] / "alembic" / "versions"

TABELAS_NOVAS = {"lexicon_terms", "lexicon_suggestions", "creative_sensitive", "concept_markets"}
COLUNAS_NOVAS = {
    "creatives": {"sens_tracked"},
    "keywords": {
        "sens_niche", "sens_key", "source", "exact_phrase", "ads_sensitive_total",
        "recent_yield", "zero_runs", "auto_paused_at",
    },
    "pages": {"sens_niches", "sens_ads", "sens_promoted_at"},
    "products": {"sens_niches", "sens_primary"},
    "landing_pages": {"funnel_type", "funnel_signals", "sens_niches"},
}
INDICES_NOVOS = {
    "ix_creatives_sens_tracked", "ix_pages_sens_niches", "ix_products_sens_niches",
}


def _migracoes() -> list[ModuleType]:
    mods = []
    for caminho in sorted(VERSOES.glob("000[1-6]_*.py")):
        spec = importlib.util.spec_from_file_location(f"_mig_{caminho.stem}", caminho)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mods.append(mod)
    assert [m.revision for m in mods] == ["0001", "0002", "0003", "0004", "0005", "0006"]
    return mods


def _rodar(conn, funcao) -> None:
    with Operations.context(MigrationContext.configure(conn)):
        funcao()


def _da_0006(diff) -> bool:
    """Diferença do autogenerate que toca um objeto criado pela 0006."""
    if isinstance(diff, list):  # modify_* vem em lista de tuplas
        return any(_da_0006(d) for d in diff)
    tipo = diff[0]
    if tipo in ("add_table", "remove_table"):
        return diff[1].name in TABELAS_NOVAS
    if tipo in ("add_column", "remove_column"):
        return diff[3].name in COLUNAS_NOVAS.get(diff[2], set())
    if tipo in ("add_index", "remove_index"):
        indice = diff[1]
        return indice.table.name in TABELAS_NOVAS or indice.name in INDICES_NOVOS
    if tipo in ("add_constraint", "remove_constraint", "add_fk", "remove_fk"):
        return diff[1].table.name in TABELAS_NOVAS
    if tipo.startswith("modify_"):
        _, _, tabela, coluna = diff[:4]
        return tabela in TABELAS_NOVAS or coluna in COLUNAS_NOVAS.get(tabela, set())
    return False


def _colunas(conn, tabela: str) -> set[str]:
    return {c["name"] for c in inspect(conn).get_columns(tabela, schema=ESQUEMA)}


@pytest.fixture
def conexao(test_engine):
    # test_engine garante pg_trgm e unaccent no esquema public do banco de testes. O esquema
    # precisa existir antes da conexão: o SQLAlchemy guarda o esquema padrão ao conectar.
    with test_engine.begin() as c:
        c.execute(text(f"DROP SCHEMA IF EXISTS {ESQUEMA} CASCADE"))
        c.execute(text(f"CREATE SCHEMA {ESQUEMA}"))
    engine = create_engine(
        settings.test_database_url,
        poolclass=NullPool,
        connect_args={"options": f"-c search_path={ESQUEMA},public"},
    )
    conn = engine.connect()
    trans = conn.begin()
    try:
        assert conn.dialect.default_schema_name == ESQUEMA
        yield conn
    finally:
        trans.rollback()  # tudo o que as migrações criaram some com a transação
        conn.close()
        engine.dispose()
        with test_engine.begin() as c:
            c.execute(text(f"DROP SCHEMA IF EXISTS {ESQUEMA} CASCADE"))


def test_upgrade_downgrade_upgrade_da_0006(conexao):
    migs = _migracoes()
    for m in migs:
        _rodar(conexao, m.upgrade)
    assert conexao.execute(text("SELECT current_schema()")).scalar_one() == ESQUEMA

    tabelas = set(inspect(conexao).get_table_names(schema=ESQUEMA))
    assert TABELAS_NOVAS <= tabelas
    for tabela, colunas in COLUNAS_NOVAS.items():
        assert colunas <= _colunas(conexao, tabela), tabela
    indices = {i["name"] for i in inspect(conexao).get_indexes("lexicon_terms", schema=ESQUEMA)}
    assert "ux_lexicon_terms_expr" in indices

    ctx = MigrationContext.configure(conexao, opts={"compare_type": True})
    diffs = [d for d in compare_metadata(ctx, Base.metadata) if _da_0006(d)]
    assert diffs == []

    # o único por expressão vale: mesmo termo em dois nichos passa, repetido no mesmo não
    inserir = text(
        "INSERT INTO lexicon_terms (dimension, niche, lang, term, display, kind, weight) "
        "VALUES ('nicho', :n, 'pt', 'sal azul', 'sal azul', 'truque', 0.8) "
        "ON CONFLICT DO NOTHING"
    )
    assert conexao.execute(inserir, {"n": "desempenho_masculino"}).rowcount == 1
    assert conexao.execute(inserir, {"n": "emagrecimento"}).rowcount == 1
    assert conexao.execute(inserir, {"n": "emagrecimento"}).rowcount == 0
    sem_nicho = text(
        "INSERT INTO lexicon_terms (dimension, niche, lang, term, display, kind, weight) "
        "VALUES ('gancho', NULL, 'pt', 'medico revela', 'médico revela', 'medio', 0.6) "
        "ON CONFLICT DO NOTHING"
    )
    assert conexao.execute(sem_nicho).rowcount == 1
    assert conexao.execute(sem_nicho).rowcount == 0  # nulo conta como '' no único

    _rodar(conexao, migs[-1].downgrade)
    tabelas_depois = set(inspect(conexao).get_table_names(schema=ESQUEMA))
    assert not (TABELAS_NOVAS & tabelas_depois)
    assert tabelas_depois == tabelas - TABELAS_NOVAS  # o resto fica
    for tabela, colunas in COLUNAS_NOVAS.items():
        assert not (colunas & _colunas(conexao, tabela)), tabela

    _rodar(conexao, migs[-1].upgrade)
    assert TABELAS_NOVAS <= set(inspect(conexao).get_table_names(schema=ESQUEMA))
    ctx = MigrationContext.configure(conexao, opts={"compare_type": True})
    assert [d for d in compare_metadata(ctx, Base.metadata) if _da_0006(d)] == []
