"""API de palavras-chave: CRUD, rendimento, duplicidade e 'rodar agora'."""

from __future__ import annotations

from sqlalchemy import select

from adspy.models import CollectRun, Job, Keyword


def make_keyword(db, term="frete grátis", country="BR", **kw) -> Keyword:
    dados = {"term": term, "country": country, "language": "pt"}
    dados.update(kw)
    k = Keyword(**dados)
    db.add(k)
    db.flush()
    return k


def test_lista_vazia(client):
    assert client.get("/api/keywords").json() == {"items": [], "total": 0}


def test_lista_com_rendimento(client, db_session):
    make_keyword(db_session, "a", ads_seen_total=200, ads_qualified_total=50, niche="saúde",
                 interval_h=12, max_ads=300)
    make_keyword(db_session, "b", ads_seen_total=0, ads_qualified_total=0)
    db_session.commit()
    data = client.get("/api/keywords").json()
    assert data["total"] == 2
    por_termo = {k["term"]: k for k in data["items"]}
    a, b = por_termo["a"], por_termo["b"]
    assert a["yield_rate"] == 0.25
    assert b["yield_rate"] is None  # sem anúncios vistos: não inventa 0%
    assert (a["niche"], a["interval_h"], a["max_ads"]) == ("saúde", 12, 300)
    for campo in ("id", "term", "country", "language", "active", "last_run_at", "next_run_at",
                  "ads_seen_total", "ads_qualified_total"):
        assert campo in a


def test_cria_palavra_chave(client, db_session):
    resp = client.post("/api/keywords", json={
        "term": "  Pague   na entrega ", "country": "br", "language": "PT", "niche": " casa ",
        "interval_h": 6, "max_ads": 200,
    })
    assert resp.status_code == 201, resp.text
    k = resp.json()
    assert k["term"] == "Pague na entrega"  # espaços limpos, caixa preservada
    assert (k["country"], k["language"], k["niche"]) == ("BR", "pt", "casa")
    assert (k["interval_h"], k["max_ads"], k["active"]) == (6, 200, True)
    assert k["next_run_at"] is not None  # ativa: o agendador pega já
    assert k["ads_seen_total"] == 0 and k["yield_rate"] is None
    assert db_session.get(Keyword, k["id"]) is not None


def test_cria_com_padroes_e_idioma_deduzido(client):
    k = client.post("/api/keywords", json={"term": "envío gratis", "country": "MX"}).json()
    assert k["language"] == "es" and k["interval_h"] == 24 and k["max_ads"] == 500
    inativa = client.post(
        "/api/keywords", json={"term": "free shipping", "country": "US", "active": False}
    ).json()
    assert inativa["language"] == "en"
    assert inativa["active"] is False and inativa["next_run_at"] is None


def test_duplicada_devolve_409_em_portugues(client):
    corpo = {"term": "Frete Grátis", "country": "BR", "language": "pt"}
    assert client.post("/api/keywords", json=corpo).status_code == 201
    for variacao in (corpo, {**corpo, "term": "frete grátis"}, {**corpo, "country": "br"}):
        resp = client.post("/api/keywords", json=variacao)
        assert resp.status_code == 409
        assert resp.json()["detail"] == "Essa palavra-chave já está cadastrada para esse país."
    # mesmo termo em outro país é permitido
    assert client.post("/api/keywords", json={**corpo, "country": "PT"}).status_code == 201


def test_validacao_do_cadastro(client):
    ruins = [
        {"term": "   ", "country": "BR"},
        {"term": "x", "country": "Brasil"},
        {"term": "x", "country": "B1"},
        {"term": "x", "country": "BR", "interval_h": 0},
        {"term": "x", "country": "BR", "max_ads": 0},
        {"country": "BR"},
        {"term": "x"},
    ]
    for corpo in ruins:
        resp = client.post("/api/keywords", json=corpo)
        assert resp.status_code == 422, corpo
        assert resp.json()["detail"].startswith("Dados inválidos")


def test_patch(client, db_session):
    k = make_keyword(db_session, "teste", niche=None)
    db_session.commit()
    resp = client.patch(f"/api/keywords/{k.id}", json={
        "niche": "pet", "interval_h": 48, "max_ads": 100, "language": "ES", "active": False,
    })
    assert resp.status_code == 200, resp.text
    j = resp.json()
    assert (j["niche"], j["interval_h"], j["max_ads"], j["language"], j["active"]) == (
        "pet", 48, 100, "es", False
    )
    assert j["term"] == "teste"  # o que não veio não muda
    # niche: null limpa o campo
    assert client.patch(f"/api/keywords/{k.id}", json={"niche": None}).json()["niche"] is None


def test_patch_reativar_agenda_proxima_coleta(client, db_session):
    k = make_keyword(db_session, "off", active=False, next_run_at=None)
    db_session.commit()
    j = client.patch(f"/api/keywords/{k.id}", json={"active": True}).json()
    assert j["active"] is True and j["next_run_at"] is not None


def test_patch_conflito_e_erros(client, db_session):
    a = make_keyword(db_session, "um")
    make_keyword(db_session, "dois")
    db_session.commit()
    assert client.patch(f"/api/keywords/{a.id}", json={"term": "DOIS"}).status_code == 409
    # renomear para o próprio nome (outra caixa) não conflita consigo mesmo
    assert client.patch(f"/api/keywords/{a.id}", json={"term": "UM"}).status_code == 200
    for campo in ("term", "interval_h", "active"):
        nulo = client.patch(f"/api/keywords/{a.id}", json={campo: None})
        assert nulo.status_code == 422
        assert campo in nulo.json()["detail"]
    assert client.patch("/api/keywords/999", json={"niche": "x"}).status_code == 404
    assert client.patch("/api/keywords/999", json={"niche": "x"}).json() == {
        "detail": "Palavra-chave não encontrada."
    }


def test_delete(client, db_session):
    k = make_keyword(db_session)
    run = CollectRun(kind="keyword", keyword_id=k.id, country="BR", status="ok")
    db_session.add(run)
    db_session.commit()
    resp = client.delete(f"/api/keywords/{k.id}")
    assert resp.status_code == 204 and resp.content == b""
    assert client.get("/api/keywords").json()["total"] == 0
    db_session.refresh(run)
    assert run.keyword_id is None  # o histórico de execuções fica
    assert client.delete(f"/api/keywords/{k.id}").status_code == 404


def test_run_enfileira_collect_keyword(client, db_session):
    k = make_keyword(db_session)
    db_session.commit()
    resp = client.post(f"/api/keywords/{k.id}/run")
    assert resp.status_code == 200, resp.text
    corpo = resp.json()
    assert corpo["queued"] is True and isinstance(corpo["job_id"], int)
    job = db_session.get(Job, corpo["job_id"])
    assert (job.queue, job.kind, job.status) == ("collect", "collect_keyword", "pending")
    # "Rodar agora" é manual: ignora janela e orçamento (mas não a pausa por bloqueio).
    assert job.payload == {"keyword_id": k.id, "manual": True}
    assert job.dedupe_key == f"collect_keyword:{k.id}"


def test_run_repetido_nao_duplica_e_nao_da_erro(client, db_session):
    k = make_keyword(db_session)
    db_session.commit()
    primeiro = client.post(f"/api/keywords/{k.id}/run").json()
    segundo = client.post(f"/api/keywords/{k.id}/run")
    assert segundo.status_code == 200
    assert segundo.json() == {"queued": False, "job_id": primeiro["job_id"]}
    jobs = db_session.execute(select(Job).where(Job.kind == "collect_keyword")).scalars().all()
    assert len(jobs) == 1


def test_run_de_palavra_inativa_funciona_e_inexistente_da_404(client, db_session):
    k = make_keyword(db_session, active=False)
    db_session.commit()
    assert client.post(f"/api/keywords/{k.id}/run").json()["queued"] is True
    resp = client.post("/api/keywords/999/run")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Palavra-chave não encontrada."
