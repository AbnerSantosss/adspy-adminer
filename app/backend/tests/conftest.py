"""Fixtures compartilhadas. Nada conecta ao banco no import: só dentro das fixtures."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from adspy.config import settings
from adspy.models import Base


@pytest.fixture(scope="session")
def test_engine():
    """Engine do banco de testes (adspy_test). Cria extensões e tabelas uma vez por sessão."""
    engine = create_engine(settings.test_database_url, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS unaccent"))
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def test_sessionmaker(test_engine):
    return sessionmaker(bind=test_engine, expire_on_commit=False)


@pytest.fixture
def db_session(test_engine, test_sessionmaker) -> Session:
    """Sessão limpa: antes de cada teste, todas as tabelas são esvaziadas (TRUNCATE CASCADE)."""
    tabelas = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with test_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tabelas} RESTART IDENTITY CASCADE"))
    session = test_sessionmaker()
    from adspy.modeling import llm

    llm.forget_db_key()  # a chave da IA lida do banco não pode vazar entre testes
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        llm.forget_db_key()


@pytest.fixture
def client(db_session):
    """TestClient da API usando o banco de testes."""
    from fastapi.testclient import TestClient

    from adspy.api.main import app
    from adspy.db import get_db

    def _get_db():
        yield db_session

    app.dependency_overrides[get_db] = _get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)
