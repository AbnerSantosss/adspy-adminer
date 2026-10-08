"""GET/PATCH /api/pages e POST /api/pages/{id}/collect."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from adspy.models import (
    CollectRun,
    Competitor,
    Creative,
    Job,
    Page,
    PageDailyStat,
)

AGORA = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)


def make_page(s, nome="Loja X", page_id=None, **kw) -> Page:
    p = Page(page_id=page_id or f"fb-{nome}", name=nome, **kw)
    s.add(p)
    s.flush()
    return p


def make_creative(s, pagina, chave, *, ativo=True, qualificado=True, ativos=2) -> Creative:
    c = Creative(
        creative_key=chave, page_id=pagina.id, display_format="IMAGE", destination="site",
        qualified=qualificado, is_active=ativo, active_ads=ativos, peak_active_ads=ativos,
    )
    s.add(c)
    s.flush()
    return c


def test_lista_ordenada_por_criativos_ativos_com_contadores(client, db_session):
    a = make_page(db_session, "Poucos")
    b = make_page(db_session, "Muitos", home_country="BR", categories=["Loja"])
    for i in range(3):
        make_creative(db_session, b, f"b{i}")
    make_creative(db_session, b, "b-pausado", ativo=False, qualificado=False)
    make_creative(db_session, a, "a0")
    make_page(db_session, "Sem criativos")
    db_session.commit()

    resp = client.get("/api/pages")
    assert resp.status_code == 200, resp.text
    corpo = resp.json()
    assert (corpo["total"], corpo["page"], corpo["page_size"]) == (3, 1, 40)
    assert [i["name"] for i in corpo["items"]] == ["Muitos", "Poucos", "Sem criativos"]
    topo = corpo["items"][0]
    assert (topo["active_creatives"], topo["total_creatives"], topo["qualified_creatives"]) == (
        3, 4, 3,
    )
    assert topo["categories"] == ["Loja"] and topo["home_country"] == "BR"
    assert topo["tracking"] == "none" and topo["collect_interval_h"] == 24
    for campo in ("id", "page_id", "name", "profile_uri", "like_count", "competitor_id",
                  "next_collect_at", "last_complete_collect_at", "priority", "first_seen_at"):
        assert campo in topo
    ultimo = corpo["items"][2]
    assert (ultimo["active_creatives"], ultimo["total_creatives"]) == (0, 0)


def test_filtros_de_acompanhamento_busca_e_concorrente(client, db_session):
    conc = Competitor(name="Rival")
    db_session.add(conc)
    db_session.flush()
    make_page(db_session, "Varejo Original", tracking="watch", competitor_id=conc.id)
    make_page(db_session, "Outra Loja", tracking="auto")
    make_page(db_session, "Solta", tracking="none", page_id="999123")
    db_session.commit()

    def nomes(qs):
        r = client.get("/api/pages" + qs)
        assert r.status_code == 200, r.text
        return sorted(i["name"] for i in r.json()["items"])

    assert nomes("?tracking=watch") == ["Varejo Original"]
    assert nomes("?tracking=auto") == ["Outra Loja"]
    assert nomes("?q=varejo") == ["Varejo Original"]
    assert nomes("?q=999123") == ["Solta"]  # busca também pelo id da Meta
    assert nomes(f"?competitor_id={conc.id}") == ["Varejo Original"]
    assert nomes("?q=%25") == []  # % é texto, não coringa


def test_paginacao_e_validacao_do_filtro(client, db_session):
    for i in range(5):
        make_page(db_session, f"P{i}")
    db_session.commit()
    r = client.get("/api/pages?page=2&page_size=2").json()
    assert r["total"] == 5 and len(r["items"]) == 2 and r["page"] == 2
    ruim = client.get("/api/pages?tracking=xyz")
    assert ruim.status_code == 422 and "Acompanhamento inválido" in ruim.json()["detail"]
    assert client.get("/api/pages?page_size=0").status_code == 422


def test_detalhe_traz_serie_diaria_e_ultimas_10_execucoes(client, db_session):
    pg = make_page(db_session, "Detalhe")
    make_creative(db_session, pg, "d1")
    for i in range(3):
        db_session.add(PageDailyStat(
            page_id=pg.id, day=date(2026, 10, 1) + timedelta(days=i), active_creatives=i + 1,
            active_ads=10 * (i + 1), new_creatives=i, paused_creatives=1,
        ))
    for i in range(12):
        db_session.add(CollectRun(
            kind="page", page_id=pg.id, country="BR", status="ok", complete=True,
            started_at=AGORA + timedelta(minutes=i), ads_seen=i,
        ))
    db_session.commit()

    resp = client.get(f"/api/pages/{pg.id}")
    assert resp.status_code == 200, resp.text
    corpo = resp.json()
    assert corpo["name"] == "Detalhe" and corpo["active_creatives"] == 1
    assert [d["day"] for d in corpo["daily"]] == ["2026-10-01", "2026-10-02", "2026-10-03"]
    assert corpo["daily"][2] == {
        "day": "2026-10-03", "active_creatives": 3, "active_ads": 30, "new_creatives": 2,
        "paused_creatives": 1,
    }
    assert len(corpo["runs"]) == 10
    assert [r["ads_seen"] for r in corpo["runs"]][:2] == [11, 10]  # mais recente primeiro
    assert {"id", "started_at", "status", "complete", "ads_new", "ads_qualified", "error"} <= set(
        corpo["runs"][0]
    )


def test_detalhe_sem_dados_diarios_vem_vazio_e_inexistente_da_404(client, db_session):
    pg = make_page(db_session)
    db_session.commit()
    corpo = client.get(f"/api/pages/{pg.id}").json()
    assert corpo["daily"] == [] and corpo["runs"] == []
    r = client.get("/api/pages/9999")
    assert r.status_code == 404 and r.json()["detail"] == "Página não encontrada."


def test_patch_acompanhar_agenda_a_primeira_coleta(client, db_session):
    pg = make_page(db_session)
    db_session.commit()
    resp = client.patch(f"/api/pages/{pg.id}", json={"tracking": "watch", "collect_interval_h": 12})
    assert resp.status_code == 200, resp.text
    corpo = resp.json()
    assert corpo["tracking"] == "watch" and corpo["collect_interval_h"] == 12
    assert corpo["next_collect_at"] is not None
    db_session.refresh(pg)
    assert pg.next_collect_at is not None and pg.next_collect_at <= datetime.now(UTC)


def test_patch_nao_mexe_em_next_collect_existente_e_ajusta_prioridade(client, db_session):
    futuro = AGORA + timedelta(days=3)
    pg = make_page(db_session, tracking="auto", next_collect_at=futuro)
    db_session.commit()
    corpo = client.patch(f"/api/pages/{pg.id}", json={"priority": 42.5}).json()
    assert float(corpo["priority"]) == 42.5 and corpo["tracking"] == "auto"
    db_session.refresh(pg)
    assert pg.next_collect_at == futuro


def test_patch_valida_em_portugues(client, db_session):
    pg = make_page(db_session)
    db_session.commit()
    assert client.patch(f"/api/pages/{pg.id}", json={"tracking": "xyz"}).status_code == 422
    assert client.patch(f"/api/pages/{pg.id}", json={"collect_interval_h": 0}).status_code == 422
    nulo = client.patch(f"/api/pages/{pg.id}", json={"tracking": None})
    assert nulo.status_code == 422 and "não pode ser nulo" in nulo.json()["detail"]
    assert client.patch("/api/pages/9999", json={"tracking": "watch"}).status_code == 404


def test_voltar_para_none_nao_apaga_a_data(client, db_session):
    pg = make_page(db_session, tracking="watch", next_collect_at=AGORA)
    db_session.commit()
    corpo = client.patch(f"/api/pages/{pg.id}", json={"tracking": "none"}).json()
    assert corpo["tracking"] == "none"


def test_coletar_agora_enfileira_collect_page_e_nao_duplica(client, db_session):
    pg = make_page(db_session)
    db_session.commit()
    r1 = client.post(f"/api/pages/{pg.id}/collect")
    assert r1.status_code == 200, r1.text
    assert r1.json()["queued"] is True
    job = db_session.get(Job, r1.json()["job_id"])
    assert (job.queue, job.kind, job.status) == ("collect", "collect_page", "pending")
    assert job.payload == {"page_id": pg.id, "manual": True}
    assert job.dedupe_key == f"collect_page:{pg.id}"

    r2 = client.post(f"/api/pages/{pg.id}/collect").json()
    assert r2 == {"queued": False, "job_id": job.id}
    assert len(db_session.execute(select(Job).where(Job.kind == "collect_page")).all()) == 1
    assert client.post("/api/pages/9999/collect").status_code == 404
