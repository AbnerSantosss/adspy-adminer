"""Rollup diário por página (`page_daily_stats`) e a tarefa `rollup_day`."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select

from adspy.jobs.handlers import HANDLERS, load_all
from adspy.models import Creative, CreativeSnapshot, Page, PageDailyStat
from adspy.stats.rollup import rollup_page_day

DIA = date(2026, 10, 5)
MEIO_DIA = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)  # dia 5 em São Paulo

_seq = {"n": 0}


def _page(db) -> Page:
    _seq["n"] += 1
    p = Page(page_id=f"rp{_seq['n']}", name="Loja")
    db.add(p)
    db.flush()
    return p


def _creative(db, page, **kw) -> Creative:
    _seq["n"] += 1
    dados = {
        "creative_key": f"rk{_seq['n']}",
        "page_id": page.id,
        "display_format": "image",
        "destination": "site",
        "first_seen_at": MEIO_DIA - timedelta(days=10),
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def _snap(db, creative, ads, active=True, day=DIA):
    db.add(CreativeSnapshot(creative_id=creative.id, day=day, is_active=active, active_ads=ads))
    db.flush()


def _linha(db, page, day=DIA):
    return db.get(PageDailyStat, (page.id, day), populate_existing=True)


def _n_linhas(db) -> int:
    return db.scalar(select(func.count()).select_from(PageDailyStat))


def test_rollup_conta_ativos_novos_e_pausados(db_session):
    p = _page(db_session)
    a = _creative(db_session, p)
    b = _creative(db_session, p)
    novo = _creative(db_session, p, first_seen_at=MEIO_DIA - timedelta(hours=2))
    pausado = _creative(db_session, p, is_active=False, inactive_since=DIA)
    _snap(db_session, a, 3)
    _snap(db_session, b, 2)
    _snap(db_session, novo, 1)
    _snap(db_session, pausado, 4, active=False)  # inativo: não conta nos ativos
    _snap(db_session, a, 99, day=DIA - timedelta(days=1))  # outro dia: ignorado
    db_session.commit()

    assert rollup_page_day(db_session, DIA) == 1
    db_session.commit()
    s = _linha(db_session, p)
    assert (s.active_creatives, s.active_ads, s.new_creatives, s.paused_creatives) == (3, 6, 1, 1)


def test_rollup_e_idempotente_e_atualiza(db_session):
    p = _page(db_session)
    a = _creative(db_session, p)
    _snap(db_session, a, 3)
    db_session.commit()

    rollup_page_day(db_session, DIA)
    rollup_page_day(db_session, DIA)
    db_session.commit()
    assert _n_linhas(db_session) == 1
    assert _linha(db_session, p).active_ads == 3

    # a coleta do dia mudou o snapshot: o rollup recalcula a mesma linha
    snap = db_session.get(CreativeSnapshot, (a.id, DIA))
    snap.active_ads = 7
    db_session.commit()
    rollup_page_day(db_session, DIA)
    db_session.commit()
    assert _n_linhas(db_session) == 1
    assert _linha(db_session, p).active_ads == 7


def test_rollup_ignora_pagina_sem_movimento_no_dia(db_session):
    p = _page(db_session)
    _creative(db_session, p)  # sem snapshot hoje, nasceu há 10 dias, ainda ativo
    db_session.commit()
    assert rollup_page_day(db_session, DIA) == 0
    assert _linha(db_session, p) is None


def test_rollup_pagina_com_so_inativos_ganha_linha_com_zeros(db_session):
    p = _page(db_session)
    c = _creative(db_session, p, is_active=False, inactive_since=DIA - timedelta(days=1))
    _snap(db_session, c, 0, active=False)
    db_session.commit()
    assert rollup_page_day(db_session, DIA) == 1
    db_session.commit()
    s = _linha(db_session, p)
    assert (s.active_creatives, s.active_ads, s.new_creatives, s.paused_creatives) == (0, 0, 0, 0)


def test_tarefa_rollup_day_registrada_e_roda(db_session):
    load_all()
    assert "rollup_day" in HANDLERS
    p = _page(db_session)
    a = _creative(db_session, p)
    _snap(db_session, a, 2)
    db_session.commit()

    HANDLERS["rollup_day"](db_session, {"day": "2026-10-05"})
    db_session.commit()
    assert _linha(db_session, p).active_ads == 2


def test_tarefa_rollup_day_sem_dia_nao_quebra(db_session):
    load_all()
    HANDLERS["rollup_day"](db_session, {})  # ontem e hoje; sem dados, sem linhas
    assert _n_linhas(db_session) == 0
