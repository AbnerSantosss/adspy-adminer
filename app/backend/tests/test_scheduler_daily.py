"""Tarefas diárias do agendador: rollups, revalidação das páginas e limpeza de mídia."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from adspy.config import settings
from adspy.jobs import scheduler
from adspy.models import CollectRun, Job

# 12:00 UTC = 09:00 em São Paulo
DIA1 = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def fuso(monkeypatch):
    monkeypatch.setattr(settings, "tz", "America/Sao_Paulo")
    monkeypatch.setattr(settings, "collect_window", "08:00-23:00")


def _rollups(s) -> list[Job]:
    return list(s.execute(select(Job).where(Job.kind == "rollup_day").order_by(Job.id)).scalars())


def _fechar(s):
    for j in _rollups(s):
        j.status = "done"
    s.commit()


def test_enfileira_rollup_de_ontem_e_hoje(db_session):
    r = scheduler.tick(db_session, DIA1, daily=True)
    db_session.commit()
    assert r.daily == 10 and r.total == 0
    jobs = _rollups(db_session)
    assert {j.payload["day"] for j in jobs} == {"2026-10-04", "2026-10-05"}
    assert {j.queue for j in jobs} == {"compute"}
    assert {j.dedupe_key for j in jobs} == {"rollup_day:2026-10-04", "rollup_day:2026-10-05"}
    assert scheduler.get_setting(db_session, scheduler.DAILY_LAST_RUN_KEY) == "2026-10-05"


def test_enfileira_revalidacao_e_limpeza_nas_filas_certas(db_session):
    scheduler.tick(db_session, DIA1, daily=True)
    db_session.commit()
    jobs = {
        j.kind: j
        for j in db_session.execute(
            select(Job).where(Job.kind.in_(("revalidate_landings", "cleanup_media")))
        ).scalars()
    }
    assert jobs["revalidate_landings"].queue == "enrich"
    assert jobs["cleanup_media"].queue == "media"
    assert jobs["revalidate_landings"].dedupe_key == "revalidate_landings:2026-10-05"
    assert jobs["cleanup_media"].dedupe_key == "cleanup_media:2026-10-05"
    # prova de loja (plano v6, E5): catálogo e lista Tranco na fila enrich, nunca na de coleta
    prova = db_session.execute(
        select(Job).where(Job.kind.in_(("store_catalog_sync", "tranco_sync")))
    ).scalars().all()
    assert {(j.kind, j.queue) for j in prova} == {
        ("store_catalog_sync", "enrich"), ("tranco_sync", "enrich")
    }
    assert all(j.payload == {"day": "2026-10-05"} for j in prova)


def test_enfileira_limpeza_de_operacao_na_fila_ops(db_session):
    scheduler.tick(db_session, DIA1, daily=True)
    db_session.commit()
    job = db_session.execute(select(Job).where(Job.kind == "cleanup_ops")).scalar_one()
    assert job.queue == "ops" and job.dedupe_key == "cleanup_ops:2026-10-05"


def test_uma_vez_por_dia(db_session):
    scheduler.tick(db_session, DIA1, daily=True)
    db_session.commit()
    _fechar(db_session)  # mesmo com as anteriores concluídas, não repete no mesmo dia
    r = scheduler.tick(db_session, DIA1 + timedelta(hours=5), daily=True)
    db_session.commit()
    assert r.daily == 0
    # só o rollup horário de hoje volta a entrar (passaram mais de 60 min)
    assert r.hourly == 1
    assert len(_rollups(db_session)) == 3

    # no dia seguinte, roda de novo (o rollup horário de hoje ainda pendente segura o dedupe)
    r = scheduler.tick(db_session, DIA1 + timedelta(days=1), daily=True)
    db_session.commit()
    assert r.daily == 8


def test_atraso_de_varios_dias_gera_uma_rodada(db_session):
    scheduler.tick(db_session, DIA1, daily=True)
    db_session.commit()
    _fechar(db_session)
    r = scheduler.tick(db_session, DIA1 + timedelta(days=4), daily=True)
    db_session.commit()
    assert r.daily == 9


def test_roda_fora_da_janela_de_coleta(db_session):
    madrugada = datetime(2026, 10, 5, 6, 0, tzinfo=UTC)  # 03:00 em São Paulo
    r = scheduler.tick(db_session, madrugada, daily=True)
    db_session.commit()
    assert r.skipped is not None  # a coleta está fora da janela...
    assert r.daily == 10  # ...mas o rollup é só cálculo local e não espera


def test_nao_ha_mais_limpeza_de_tarefas_de_7_dias_no_agendador(db_session):
    """Quem apaga tarefas antigas é a limpeza de operação (30 dias para as concluídas)."""
    antigo = datetime(2026, 9, 20, tzinfo=UTC)
    db_session.add(Job(queue="media", kind="fetch_thumb", status="done", finished_at=antigo))
    db_session.commit()
    scheduler.tick(db_session, DIA1, daily=True)
    db_session.commit()
    assert db_session.scalar(select(Job.id).where(Job.kind == "fetch_thumb")) is not None


def test_dedupe_com_tarefa_pendente(db_session):
    scheduler.tick(db_session, DIA1, daily=True)
    db_session.commit()
    scheduler.set_setting(db_session, scheduler.DAILY_LAST_RUN_KEY, "2026-10-01")
    db_session.commit()
    r = scheduler.tick(db_session, DIA1, daily=True)  # as sete ainda pendentes
    assert r.daily == 0
    assert len(_rollups(db_session)) == 2


def test_tick_com_now_explicito_nao_liga_diarias_por_padrao(db_session):
    r = scheduler.tick(db_session, DIA1)
    assert r.daily == 0 and _rollups(db_session) == []


def test_tick_sem_now_liga_diarias(db_session):
    r = scheduler.tick(db_session)
    db_session.commit()
    assert r.daily == 10


# ------------------------------------------------------------------ rollup horário


def test_rollup_horario_respeita_os_60_minutos(db_session):
    assert scheduler.run_hourly_rollup(db_session, DIA1) == 1
    db_session.commit()
    _fechar(db_session)
    # menos de 60 min depois: não enfileira
    assert scheduler.run_hourly_rollup(db_session, DIA1 + timedelta(minutes=59)) == 0
    # 60 min depois: enfileira o dia corrente
    assert scheduler.run_hourly_rollup(db_session, DIA1 + timedelta(minutes=60)) == 1
    db_session.commit()
    ultimo = _rollups(db_session)[-1]
    assert ultimo.payload == {"day": "2026-10-05"}
    assert ultimo.dedupe_key == "rollup_day:2026-10-05"
    assert scheduler.get_setting(db_session, scheduler.HOURLY_ROLLUP_KEY) is not None


def test_rollup_horario_nao_duplica_pendente(db_session):
    assert scheduler.run_hourly_rollup(db_session, DIA1) == 1
    db_session.commit()
    # o primeiro ainda está pendente: o dedupe segura, mas o relógio avança
    assert scheduler.run_hourly_rollup(db_session, DIA1 + timedelta(hours=2)) == 0
    assert len(_rollups(db_session)) == 1
    assert scheduler.run_hourly_rollup(db_session, DIA1 + timedelta(hours=2, minutes=30)) == 0


# ------------------------------------------------------------------ resumo e backup (horários)


def _ops(s, tipo) -> list[Job]:
    return list(s.execute(select(Job).where(Job.kind == tipo).order_by(Job.id)).scalars())


@pytest.fixture
def com_smtp(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.exemplo.test")
    monkeypatch.setattr(settings, "digest_to", "bia@hotmail.com")


@pytest.fixture
def sem_smtp(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "digest_to", "")


def test_resumo_so_entra_com_smtp(db_session, sem_smtp):
    assert scheduler.run_timed_tasks(db_session, DIA1) == 1  # só o backup
    db_session.commit()
    assert _ops(db_session, "send_digest") == []
    assert [j.queue for j in _ops(db_session, "backup_db")] == ["ops"]


def test_resumo_e_backup_com_smtp_na_fila_ops(db_session, com_smtp):
    assert scheduler.run_timed_tasks(db_session, DIA1) == 2
    db_session.commit()
    digest = _ops(db_session, "send_digest")
    assert len(digest) == 1 and digest[0].queue == "ops"
    assert digest[0].dedupe_key == "send_digest:2026-10-05"
    assert _ops(db_session, "backup_db")[0].dedupe_key == "backup_db:2026-10-05"


def test_horario_padrao_resumo_8h_e_backup_3h30(db_session, com_smtp):
    # 10:45 UTC = 07:45 em São Paulo: já passou das 03:30, ainda não das 08:00
    assert scheduler.run_timed_tasks(db_session, datetime(2026, 10, 5, 10, 45, tzinfo=UTC)) == 1
    assert _ops(db_session, "backup_db") and not _ops(db_session, "send_digest")
    # 11:01 UTC = 08:01 local: agora o resumo entra
    assert scheduler.run_timed_tasks(db_session, datetime(2026, 10, 5, 11, 1, tzinfo=UTC)) == 1
    assert _ops(db_session, "send_digest")


def test_antes_do_backup_nada_entra(db_session, com_smtp):
    madrugada = datetime(2026, 10, 5, 5, 0, tzinfo=UTC)  # 02:00 local
    assert scheduler.run_timed_tasks(db_session, madrugada) == 0
    db_session.commit()
    assert _ops(db_session, "backup_db") == [] and _ops(db_session, "send_digest") == []


def test_uma_vez_por_dia_mesmo_com_tarefa_concluida(db_session, com_smtp):
    assert scheduler.run_timed_tasks(db_session, DIA1) == 2
    db_session.commit()
    for j in _ops(db_session, "send_digest") + _ops(db_session, "backup_db"):
        j.status = "done"
    db_session.commit()
    assert scheduler.run_timed_tasks(db_session, DIA1 + timedelta(hours=3)) == 0
    assert scheduler.run_timed_tasks(db_session, DIA1 + timedelta(days=1)) == 2


def test_horarios_vem_da_tabela_settings(db_session, com_smtp):
    scheduler.set_setting(db_session, "digest_time", "20:00")
    scheduler.set_setting(db_session, "backup_time", "22:00")
    # 12:00 UTC = 09:00 local: nenhum dos dois horários chegou
    assert scheduler.run_timed_tasks(db_session, DIA1) == 0
    # 23:30 UTC = 20:30 local: só o resumo
    assert scheduler.run_timed_tasks(db_session, datetime(2026, 10, 5, 23, 30, tzinfo=UTC)) == 1
    assert _ops(db_session, "send_digest") and not _ops(db_session, "backup_db")


def test_horario_ilegivel_usa_o_padrao(db_session, sem_smtp):
    scheduler.set_setting(db_session, "backup_time", "meia-noite")
    assert scheduler.run_timed_tasks(db_session, DIA1) == 1


def test_backup_time_vazio_desliga_o_backup_automatico(db_session, sem_smtp):
    scheduler.set_setting(db_session, "backup_time", "")
    assert scheduler.run_timed_tasks(db_session, DIA1 + timedelta(days=1)) == 0
    assert _ops(db_session, "backup_db") == []
    assert scheduler.get_setting(db_session, "backup_db_last_run") is None


def test_tick_real_enfileira_os_horarios(db_session, com_smtp):
    r = scheduler.tick(db_session, DIA1, daily=True)
    db_session.commit()
    assert r.timed == 2


# ------------------------------------------------------------------ janela e orçamento na tabela


def test_janela_e_orcamento_da_tabela_vencem_o_env(db_session):
    assert scheduler.get_collect_window(db_session) == "08:00-23:00"  # padrão do .env
    assert scheduler.get_daily_budget(db_session) == settings.collect_daily_ad_budget
    scheduler.set_setting(db_session, "collect_window", "10:00-11:00")
    scheduler.set_setting(db_session, "collect_daily_ad_budget", 77)
    assert scheduler.get_collect_window(db_session) == "10:00-11:00"
    assert scheduler.get_daily_budget(db_session) == 77
    # 12:00 UTC = 09:00 local: fora da nova janela
    assert "janela" in scheduler.collect_gate(db_session, DIA1)


def test_valores_invalidos_da_tabela_caem_no_padrao(db_session):
    scheduler.set_setting(db_session, "collect_window", 123)
    scheduler.set_setting(db_session, "collect_daily_ad_budget", "muito")
    assert scheduler.get_collect_window(db_session) == "08:00-23:00"
    assert scheduler.get_daily_budget(db_session) == settings.collect_daily_ad_budget
    assert scheduler.collect_gate(db_session, DIA1) is None


def test_orcamento_da_tabela_esgota_a_coleta(db_session):
    scheduler.set_setting(db_session, "collect_daily_ad_budget", 10)
    db_session.add(CollectRun(kind="keyword", country="BR", status="ok", ads_seen=10,
                              started_at=DIA1 - timedelta(hours=1)))
    db_session.commit()
    assert "orçamento diário de 10" in scheduler.collect_gate(db_session, DIA1)
