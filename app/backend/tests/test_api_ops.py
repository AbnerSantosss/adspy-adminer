"""API de operação: liberar coleta, resumo de teste e backups (tudo simulado, sem rede)."""

from __future__ import annotations

import smtplib
import subprocess
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from adspy.api.routes import ops as ops_routes
from adspy.config import settings
from adspy.jobs.scheduler import PAUSED_UNTIL_KEY, get_setting, set_setting
from adspy.models import Job


@pytest.fixture(autouse=True)
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "tz", "America/Sao_Paulo")
    monkeypatch.setattr(settings, "export_dir", str(tmp_path / "export"))
    monkeypatch.setattr(settings, "backup_dir", str(tmp_path / "backups"))
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "digest_to", "")
    monkeypatch.setattr(
        settings, "database_url", "postgresql+psycopg://adspy:segredo123@db:5432/adspy"
    )

    def proibido(*a, **k):
        raise AssertionError("o teste tentou usar o SMTP de verdade")

    monkeypatch.setattr(smtplib, "SMTP", proibido)
    monkeypatch.setattr(smtplib, "SMTP_SSL", proibido)


@pytest.fixture
def pg_dump(monkeypatch):
    chamadas = []

    def falso(cmd, **kw):
        chamadas.append(cmd)
        with open(cmd[cmd.index("-f") + 1], "wb") as f:
            f.write(b"PGDMP-falso" * 10)
        return SimpleNamespace(returncode=0, stderr="", stdout="")

    monkeypatch.setattr(subprocess, "run", falso)
    return chamadas


# ------------------------------------------------------------------ resume-collect


def test_resume_collect_apaga_a_pausa(client, db_session):
    futuro = (datetime.now(UTC) + timedelta(hours=6)).isoformat()
    set_setting(db_session, PAUSED_UNTIL_KEY, futuro)
    db_session.commit()
    assert client.get("/api/health").json()["collect_paused_until"] is not None
    r = client.post("/api/ops/resume-collect")
    assert r.status_code == 200 and r.json() == {"ok": True}
    db_session.expire_all()
    assert get_setting(db_session, PAUSED_UNTIL_KEY) is None
    assert client.get("/api/health").json()["collect_paused_until"] is None


def test_resume_collect_sem_pausa_tambem_funciona(client):
    assert client.post("/api/ops/resume-collect").json() == {"ok": True}


# ------------------------------------------------------------------ collect-now


def test_collect_now_poe_tudo_na_fila_como_manual_mesmo_fora_da_janela(
    client, db_session, monkeypatch
):
    from adspy.jobs import scheduler
    from adspy.models import Keyword, Page

    # janela que nunca inclui "agora": a varredura pedida pelo usuário ignora a janela
    monkeypatch.setattr(settings, "collect_window", "03:00-03:01")
    futuro = datetime.now(UTC) + timedelta(days=2)
    kw = Keyword(term="frete grátis", country="BR", language="pt", next_run_at=futuro)
    inativa = Keyword(term="parada", country="BR", language="pt", active=False,
                      next_run_at=futuro)
    pg = Page(page_id="p1", name="P", tracking="watch", next_collect_at=futuro)
    fora = Page(page_id="p2", name="N", tracking="none", next_collect_at=futuro)
    db_session.add_all([kw, inativa, pg, fora])
    db_session.commit()
    assert scheduler.tick(db_session, datetime.now(UTC)).total == 0  # nada vencido

    r = client.post("/api/ops/collect-now")
    assert r.status_code == 200
    assert r.json() == {"keywords": 1, "pages": 1, "skipped": None}
    jobs = {j.kind: j for j in db_session.query(Job).all()}
    assert jobs["collect_keyword"].payload == {"keyword_id": kw.id, "manual": True}
    assert jobs["collect_page"].payload == {"page_id": pg.id, "manual": True}
    db_session.expire_all()
    assert inativa.next_run_at == futuro and fora.next_collect_at == futuro
    # repetir não duplica (dedupe)
    assert client.post("/api/ops/collect-now").json()["keywords"] == 0
    assert db_session.query(Job).count() == 2


def test_collect_now_respeita_a_pausa_por_bloqueio(client, db_session):
    from adspy.models import Keyword

    db_session.add(Keyword(term="frete grátis", country="BR", language="pt"))
    set_setting(db_session, PAUSED_UNTIL_KEY, (datetime.now(UTC) + timedelta(hours=6)).isoformat())
    db_session.commit()
    corpo = client.post("/api/ops/collect-now").json()
    assert corpo["keywords"] == 0 and "pausada" in corpo["skipped"]
    assert db_session.query(Job).count() == 0


# ------------------------------------------------------------------ digest/test


def test_digest_test_sem_smtp_grava_o_html(client, tmp_path):
    r = client.post("/api/ops/digest/test")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["sent"] is False
    assert d["path"].endswith(".html") and "resumo-" in d["path"]
    assert d["message"].startswith("SMTP não configurado; resumo gravado em ")
    arquivos = list((tmp_path / "export").glob("resumo-*.html"))
    assert len(arquivos) == 1
    assert "Resumo do dia" in arquivos[0].read_text(encoding="utf-8")


def test_digest_test_com_smtp_falso_envia_e_nao_marca_ultimo_envio(
    client, db_session, monkeypatch
):
    enviados = []

    class Falso:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self):
            pass

        def login(self, *a):
            pass

        def send_message(self, msg):
            enviados.append(msg)

    monkeypatch.setattr(smtplib, "SMTP", Falso)
    monkeypatch.setattr(settings, "smtp_host", "smtp.exemplo.test")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "digest_to", "bia@hotmail.com")
    d = client.post("/api/ops/digest/test").json()
    assert d == {"sent": True, "path": None, "message": "Resumo enviado para b***@hotmail.com."}
    assert enviados[0]["Subject"].startswith("[Adminer Abner] [Teste] ")
    db_session.expire_all()
    assert get_setting(db_session, "digest_last_sent_at") is None


# ------------------------------------------------------------------ backups


def test_backups_lista_vazia_e_com_itens(client, tmp_path):
    d = client.get("/api/ops/backups").json()
    assert d == {"items": [], "dir": str(tmp_path / "backups")}
    pasta = tmp_path / "backups"
    pasta.mkdir()
    (pasta / "adspy-2026-10-03_0330.dump").write_bytes(b"12345")
    (pasta / "adspy-2026-10-04_0330.dump").write_bytes(b"123")
    itens = client.get("/api/ops/backups").json()["items"]
    assert [i["name"] for i in itens] == [
        "adspy-2026-10-04_0330.dump", "adspy-2026-10-03_0330.dump",
    ]
    assert itens[0]["size_bytes"] == 3 and itens[0]["created_at"].startswith("2026-10-04T06:30")


def test_backup_direto_quando_o_pg_dump_existe(client, pg_dump, monkeypatch, tmp_path):
    monkeypatch.setattr(ops_routes.shutil, "which", lambda nome: "/usr/bin/pg_dump")
    r = client.post("/api/ops/backup")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["path"].startswith(str(tmp_path / "backups")) and d["path"].endswith(".dump")
    assert d["size_bytes"] == len(b"PGDMP-falso" * 10)
    assert d["created_at"]
    assert len(pg_dump) == 1 and pg_dump[0][0] == "pg_dump"
    assert len(client.get("/api/ops/backups").json()["items"]) == 1


def test_backup_direto_respeita_backup_keep(client, db_session, pg_dump, monkeypatch, tmp_path):
    monkeypatch.setattr(ops_routes.shutil, "which", lambda nome: "/usr/bin/pg_dump")
    pasta = tmp_path / "backups"
    pasta.mkdir()
    for dia in range(1, 6):
        (pasta / f"adspy-2026-09-{dia:02d}_0330.dump").write_bytes(b"x")
    set_setting(db_session, "backup_keep", 2)
    db_session.commit()
    assert client.post("/api/ops/backup").status_code == 200
    assert len(list(pasta.iterdir())) == 2


def test_backup_direto_com_falha_da_500_em_portugues(client, monkeypatch):
    monkeypatch.setattr(ops_routes.shutil, "which", lambda nome: "/usr/bin/pg_dump")
    monkeypatch.setattr(
        subprocess, "run",
        lambda cmd, **k: SimpleNamespace(returncode=1, stderr="pg_dump: sem permissão", stdout=""),
    )
    r = client.post("/api/ops/backup")
    assert r.status_code == 500
    assert r.json()["detail"] == "O pg_dump falhou: pg_dump: sem permissão"


def test_backup_pelo_worker_quando_a_api_nao_tem_pg_dump(
    client, db_session, pg_dump, monkeypatch, tmp_path
):
    """A API só enfileira `backup_db` na fila ops; aqui o 'worker' é simulado ao esperar."""
    monkeypatch.setattr(ops_routes.shutil, "which", lambda nome: None)
    visto = {}

    def worker_simulado(db, job_id):
        job = db.get(Job, job_id, populate_existing=True)
        visto["job"] = (job.queue, job.kind, job.dedupe_key, job.status)
        from adspy.ops import backup

        backup.run_backup(directory=tmp_path / "backups")
        job.status = "done"
        db.commit()
        return job

    monkeypatch.setattr(ops_routes, "_wait_job", worker_simulado)
    r = client.post("/api/ops/backup")
    assert r.status_code == 200, r.text
    assert visto["job"] == ("ops", "backup_db", "backup_db:manual", "pending")
    d = r.json()
    assert d["path"].endswith(".dump") and d["size_bytes"] > 0


def test_backup_pelo_worker_que_falhou_da_500(client, monkeypatch):
    monkeypatch.setattr(ops_routes.shutil, "which", lambda nome: None)

    def worker_falho(db, job_id):
        job = db.get(Job, job_id, populate_existing=True)
        job.status = "failed"
        job.last_error = "RuntimeError: O pg_dump falhou: disco cheio\nTraceback..."
        db.commit()
        return job

    monkeypatch.setattr(ops_routes, "_wait_job", worker_falho)
    r = client.post("/api/ops/backup")
    assert r.status_code == 500
    assert r.json()["detail"] == "O backup falhou: RuntimeError: O pg_dump falhou: disco cheio"


def test_backup_pelo_worker_que_demora_da_504(client, monkeypatch):
    monkeypatch.setattr(ops_routes.shutil, "which", lambda nome: None)
    monkeypatch.setattr(ops_routes, "_wait_job", lambda db, job_id: db.get(Job, job_id))
    r = client.post("/api/ops/backup")
    assert r.status_code == 504
    assert "ainda está sendo feito" in r.json()["detail"]


def test_backup_pelo_worker_sem_arquivo_novo_da_500(client, monkeypatch):
    monkeypatch.setattr(ops_routes.shutil, "which", lambda nome: None)

    def termina_sem_arquivo(db, job_id):
        job = db.get(Job, job_id, populate_existing=True)
        job.status = "done"
        db.commit()
        return job

    monkeypatch.setattr(ops_routes, "_wait_job", termina_sem_arquivo)
    r = client.post("/api/ops/backup")
    assert r.status_code == 500
    assert r.json()["detail"] == "O backup terminou, mas o arquivo não apareceu."


def test_backup_manual_repetido_espera_o_mesmo_job(client, db_session, monkeypatch):
    """Já existe um backup manual na fila: não cria outro, espera por ele."""
    monkeypatch.setattr(ops_routes.shutil, "which", lambda nome: None)
    existente = Job(queue="ops", kind="backup_db", status="pending", dedupe_key="backup_db:manual")
    db_session.add(existente)
    db_session.commit()
    esperou = []

    def espera(db, job_id):
        esperou.append(job_id)
        return db.get(Job, job_id)

    monkeypatch.setattr(ops_routes, "_wait_job", espera)
    assert client.post("/api/ops/backup").status_code == 504
    assert esperou == [existente.id]
    assert db_session.query(Job).filter(Job.kind == "backup_db").count() == 1


def test_rotas_de_operacao_no_openapi(client):
    paths = set(client.get("/openapi.json").json()["paths"])
    assert {
        "/api/ops/resume-collect", "/api/ops/collect-now", "/api/ops/digest/test",
        "/api/ops/backup", "/api/ops/backups",
    } <= paths
