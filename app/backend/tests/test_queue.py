from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update

from adspy.jobs import handlers, queue, worker
from adspy.models import Job


def test_duas_sessoes_nao_pegam_a_mesma_tarefa(db_session, test_sessionmaker):
    queue.enqueue(db_session, "ops", "noop", {"n": 1})
    db_session.commit()

    outra = test_sessionmaker()
    try:
        a = queue.pick(db_session, ["ops"])  # sem commit: a linha fica travada
        b = queue.pick(outra, ["ops"])
        assert a is not None
        assert b is None  # a única tarefa está com a sessão A
    finally:
        outra.rollback()
        outra.close()


def test_duas_sessoes_pegam_tarefas_diferentes(db_session, test_sessionmaker):
    queue.enqueue(db_session, "ops", "noop", {"n": 1})
    queue.enqueue(db_session, "ops", "noop", {"n": 2})
    db_session.commit()

    outra = test_sessionmaker()
    try:
        a = queue.pick(db_session, ["ops"])
        b = queue.pick(outra, ["ops"])
        assert a is not None and b is not None
        assert a.id != b.id
        assert a.status == "running" and b.status == "running"
    finally:
        outra.rollback()
        outra.close()


def test_pick_respeita_fila_prioridade_e_run_after(db_session):
    futuro = datetime.now(UTC) + timedelta(hours=1)
    queue.enqueue(db_session, "ops", "noop", priority=100)
    queue.enqueue(db_session, "ops", "noop", priority=10)
    queue.enqueue(db_session, "media", "noop", priority=1)
    queue.enqueue(db_session, "ops", "noop", priority=1, run_after=futuro)
    db_session.commit()

    job = queue.pick(db_session, ["ops"])
    assert job.priority == 10 and job.queue == "ops"


def test_falha_reagenda_com_espera_e_conta_tentativa(db_session):
    queue.enqueue(db_session, "ops", "noop", max_attempts=3)
    db_session.commit()
    job = queue.pick(db_session, ["ops"])

    queue.fail(db_session, job, "deu ruim")
    db_session.commit()

    assert job.status == "pending"
    assert job.attempts == 1
    assert job.last_error == "deu ruim"
    assert job.locked_at is None
    assert job.run_after > datetime.now(UTC) + timedelta(minutes=1)  # 2**1 = 2 min
    # ainda não está pronta para ser pega
    assert queue.pick(db_session, ["ops"]) is None


def test_falha_na_ultima_tentativa_vira_failed(db_session):
    queue.enqueue(db_session, "ops", "noop", max_attempts=1)
    db_session.commit()
    job = queue.pick(db_session, ["ops"])
    queue.fail(db_session, job, "x")
    db_session.commit()
    assert job.status == "failed"
    assert job.finished_at is not None


def test_dedupe_key_impede_duplicata_enquanto_pendente(db_session):
    a = queue.enqueue(db_session, "media", "fetch_thumb", dedupe_key="thumb:1")
    b = queue.enqueue(db_session, "media", "fetch_thumb", dedupe_key="thumb:1")
    db_session.commit()
    assert a is not None
    assert b is None
    assert db_session.scalar(select(func.count()).select_from(Job)) == 1

    # depois de concluída, pode enfileirar de novo
    job = queue.pick(db_session, ["media"])
    queue.complete(db_session, job)
    db_session.commit()
    c = queue.enqueue(db_session, "media", "fetch_thumb", dedupe_key="thumb:1")
    assert c is not None


def test_sem_dedupe_key_permite_repetidas(db_session):
    queue.enqueue(db_session, "ops", "noop")
    queue.enqueue(db_session, "ops", "noop")
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(Job)) == 2


def test_requeue_stuck_devolve_tarefa_antiga(db_session):
    queue.enqueue(db_session, "ops", "noop")
    queue.enqueue(db_session, "ops", "noop")
    db_session.commit()
    velha = queue.pick(db_session, ["ops"])
    recente = queue.pick(db_session, ["ops"])
    db_session.execute(
        update(Job)
        .where(Job.id == velha.id)
        .values(locked_at=datetime.now(UTC) - timedelta(minutes=45))
    )
    db_session.commit()

    assert queue.requeue_stuck(db_session, minutes=30) == 1
    db_session.commit()
    db_session.refresh(velha)
    db_session.refresh(recente)
    assert velha.status == "pending" and velha.locked_at is None
    assert recente.status == "running"


def test_purge_done_apaga_so_as_antigas(db_session):
    queue.enqueue(db_session, "ops", "noop")
    queue.enqueue(db_session, "ops", "noop")
    db_session.commit()
    velha = queue.pick(db_session, ["ops"])
    nova = queue.pick(db_session, ["ops"])
    queue.complete(db_session, velha)
    queue.complete(db_session, nova)
    db_session.execute(
        update(Job)
        .where(Job.id == velha.id)
        .values(finished_at=datetime.now(UTC) - timedelta(days=10))
    )
    db_session.commit()

    assert queue.purge_done(db_session, days=7) == 1
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(Job)) == 1


def test_worker_once_executa_tarefa_noop(db_session, test_sessionmaker, monkeypatch):
    monkeypatch.setattr(worker, "SessionLocal", test_sessionmaker)
    job = queue.enqueue(db_session, "ops", "noop", {"oi": "mundo"})
    db_session.commit()
    job_id = job.id

    worker.main(["--queues", "ops", "--once"])

    db_session.expire_all()
    job = db_session.get(Job, job_id)
    assert job.status == "done"
    assert job.finished_at is not None


def test_worker_falha_de_handler_nao_derruba_e_reagenda(db_session, test_sessionmaker, monkeypatch):
    monkeypatch.setattr(worker, "SessionLocal", test_sessionmaker)

    @handlers.register("explode")
    def explode(session, payload):
        raise RuntimeError("boom")

    try:
        job = queue.enqueue(db_session, "ops", "explode")
        db_session.commit()
        job_id = job.id

        assert worker.process_one(["ops"]) is True

        db_session.expire_all()
        job = db_session.get(Job, job_id)
        assert job.status == "pending" and job.attempts == 1
        assert "boom" in job.last_error
    finally:
        handlers.HANDLERS.pop("explode", None)


def test_worker_tipo_desconhecido_vira_falha(db_session, test_sessionmaker, monkeypatch):
    monkeypatch.setattr(worker, "SessionLocal", test_sessionmaker)
    job = queue.enqueue(db_session, "ops", "tipo_que_nao_existe", max_attempts=1)
    db_session.commit()
    job_id = job.id

    worker.process_one(["ops"])

    db_session.expire_all()
    assert db_session.get(Job, job_id).status == "failed"


def test_load_all_ignora_modulos_ausentes():
    handlers.load_all()  # não pode levantar mesmo que os módulos ainda não existam
    assert "noop" in handlers.HANDLERS
