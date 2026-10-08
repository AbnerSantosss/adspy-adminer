"""API de tarefas da fila: lista com filtros e "tentar de novo"."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from adspy.models import Job

AGORA = datetime.now(UTC)


def _job(db, status="pending", queue="enrich", kind="enrich_landing", **kw) -> Job:
    dados = {"queue": queue, "kind": kind, "status": status}
    if status in ("done", "failed"):
        dados.setdefault("finished_at", AGORA - timedelta(minutes=5))
    if status == "failed":
        dados.setdefault("attempts", 3)
        dados.setdefault("last_error", "Timeout ao abrir a página")
    dados.update(kw)
    j = Job(**dados)
    db.add(j)
    db.flush()
    return j


def test_lista_vazia(client):
    assert client.get("/api/jobs").json() == {"items": [], "total": 0}


def test_lista_mais_nova_primeiro_com_todos_os_campos(client, db_session):
    velho = _job(db_session, "done")
    novo = _job(db_session, "failed", queue="media", kind="fetch_thumb", payload={"creative": 7})
    db_session.commit()
    d = client.get("/api/jobs").json()
    assert d["total"] == 2
    assert [i["id"] for i in d["items"]] == [novo.id, velho.id]
    i = d["items"][0]
    assert set(i) == {
        "id", "queue", "kind", "payload", "status", "attempts", "max_attempts", "last_error",
        "run_after", "created_at", "finished_at",
    }
    assert (i["queue"], i["kind"], i["status"]) == ("media", "fetch_thumb", "failed")
    assert i["payload"] == {"creative": 7}
    assert i["attempts"] == 3 and i["max_attempts"] == 3
    assert i["last_error"] == "Timeout ao abrir a página"


def test_filtros_por_status_e_fila(client, db_session):
    _job(db_session, "failed", queue="enrich")
    _job(db_session, "failed", queue="media")
    _job(db_session, "pending", queue="media")
    _job(db_session, "done", queue="media")
    db_session.commit()
    assert client.get("/api/jobs?status=failed").json()["total"] == 2
    assert client.get("/api/jobs?queue=media").json()["total"] == 3
    d = client.get("/api/jobs?status=failed&queue=media").json()
    assert d["total"] == 1 and d["items"][0]["queue"] == "media"
    assert client.get("/api/jobs?status=pending&queue=ops").json() == {"items": [], "total": 0}


def test_limite_corta_a_lista_mas_o_total_continua(client, db_session):
    for _ in range(5):
        _job(db_session, "done")
    db_session.commit()
    d = client.get("/api/jobs?limit=2").json()
    assert len(d["items"]) == 2 and d["total"] == 5


def test_status_e_limite_invalidos_dao_422(client):
    assert client.get("/api/jobs?status=qualquer").status_code == 422
    assert client.get("/api/jobs?limit=0").status_code == 422
    assert client.get("/api/jobs?limit=500").status_code == 422


# ------------------------------------------------------------------ retry de uma tarefa


def test_retry_volta_a_tarefa_para_a_fila(client, db_session):
    falha = _job(db_session, "failed")
    db_session.commit()
    r = client.post(f"/api/jobs/{falha.id}/retry")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["id"] == falha.id and d["status"] == "pending" and d["attempts"] == 0
    assert d["finished_at"] is None
    assert d["last_error"] == "Timeout ao abrir a página"  # fica guardado para consulta
    db_session.expire_all()
    assert db_session.get(Job, falha.id).status == "pending"
    assert db_session.get(Job, falha.id).locked_at is None


def test_retry_de_tarefa_inexistente_da_404_em_portugues(client):
    r = client.post("/api/jobs/9999/retry")
    assert r.status_code == 404 and r.json()["detail"] == "Tarefa não encontrada."


def test_retry_so_aceita_tarefa_com_falha(client, db_session):
    for status in ("pending", "running", "done"):
        j = _job(db_session, status)
        db_session.commit()
        r = client.post(f"/api/jobs/{j.id}/retry")
        assert r.status_code == 409, status
        assert r.json()["detail"] == "Só tarefas com falha podem ser repetidas."


def test_retry_nao_duplica_quando_ja_ha_uma_igual_na_fila(client, db_session):
    falha = _job(db_session, "failed", dedupe_key="enrich_landing:1")
    _job(db_session, "pending", dedupe_key="enrich_landing:1")
    db_session.commit()
    r = client.post(f"/api/jobs/{falha.id}/retry")
    assert r.status_code == 409
    assert r.json()["detail"] == "Já existe uma tarefa igual na fila."
    db_session.expire_all()
    assert db_session.get(Job, falha.id).status == "failed"


def test_retry_com_chave_de_outra_tarefa_ja_concluida_funciona(client, db_session):
    falha = _job(db_session, "failed", dedupe_key="k1")
    _job(db_session, "done", dedupe_key="k1")
    db_session.commit()
    assert client.post(f"/api/jobs/{falha.id}/retry").status_code == 200


# ------------------------------------------------------------------ retry de todas


def test_retry_failed_sem_corpo_repete_todas_as_com_falha(client, db_session):
    a = _job(db_session, "failed", queue="enrich")
    b = _job(db_session, "failed", queue="media")
    feita = _job(db_session, "done")
    db_session.commit()
    r = client.post("/api/jobs/retry-failed")
    assert r.status_code == 200 and r.json() == {"retried": 2}
    db_session.expire_all()
    assert {db_session.get(Job, x.id).status for x in (a, b)} == {"pending"}
    assert db_session.get(Job, feita.id).status == "done"


def test_retry_failed_so_da_fila_pedida(client, db_session):
    _job(db_session, "failed", queue="enrich")
    media = _job(db_session, "failed", queue="media")
    db_session.commit()
    r = client.post("/api/jobs/retry-failed", json={"queue": "media"})
    assert r.json() == {"retried": 1}
    status = dict(db_session.execute(select(Job.queue, Job.status)).all())
    assert status == {"enrich": "failed", "media": "pending"}
    assert media.id


def test_retry_failed_corpo_vazio_e_sem_falhas(client, db_session):
    assert client.post("/api/jobs/retry-failed", json={}).json() == {"retried": 0}
    _job(db_session, "pending")
    db_session.commit()
    assert client.post("/api/jobs/retry-failed", json={"queue": None}).json() == {"retried": 0}


def test_retry_failed_pula_as_que_ja_tem_igual_na_fila(client, db_session):
    _job(db_session, "failed", dedupe_key="x:1")
    _job(db_session, "pending", dedupe_key="x:1")
    _job(db_session, "failed", dedupe_key="x:2")
    db_session.commit()
    assert client.post("/api/jobs/retry-failed").json() == {"retried": 1}


def test_retry_failed_duas_com_a_mesma_chave_nao_quebra_o_indice_unico(client, db_session):
    _job(db_session, "failed", dedupe_key="y:1")
    _job(db_session, "failed", dedupe_key="y:1")
    db_session.commit()
    assert client.post("/api/jobs/retry-failed").json() == {"retried": 1}


def test_rotas_aparecem_no_openapi(client):
    paths = set(client.get("/openapi.json").json()["paths"])
    assert {"/api/jobs", "/api/jobs/{job_id}/retry", "/api/jobs/retry-failed"} <= paths
