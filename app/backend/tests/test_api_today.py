"""API do painel Hoje (`GET /api/today`)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from adspy.jobs.scheduler import local_day, set_paused_until
from adspy.models import (
    CollectRun,
    Competitor,
    Creative,
    Job,
    Page,
    Product,
    ProductDailyStat,
)

_seq = {"n": 0}


def _page(db, competitor_id=None) -> Page:
    _seq["n"] += 1
    p = Page(page_id=f"tp{_seq['n']}", name=f"Loja {_seq['n']}", competitor_id=competitor_id)
    db.add(p)
    db.flush()
    return p


def _creative(db, page=None, **kw) -> Creative:
    _seq["n"] += 1
    page = page or _page(db)
    dados = {
        "creative_key": f"tk{_seq['n']}",
        "page_id": page.id,
        "display_format": "video",
        "destination": "site",
        "qualified": True,
        "is_active": True,
        "first_seen_at": datetime.now(UTC) - timedelta(days=40),
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def _product(db, **kw) -> Product:
    _seq["n"] += 1
    dados = {
        "product_key": f"t{_seq['n']}.com/p",
        "domain": f"t{_seq['n']}.com",
        "title": f"Produto {_seq['n']}",
        "temperature": 60,
        "active_ads": 4,
        "active_creatives": 2,
    }
    dados.update(kw)
    p = Product(**dados)
    db.add(p)
    db.flush()
    _creative(db, product_id=p.id)
    return p


def _growth(points: float) -> dict:
    return {"signals": [{"key": "growth", "points": points}]}


def test_painel_vazio(client):
    r = client.get("/api/today")
    assert r.status_code == 200
    d = r.json()
    assert d["date"] == local_day().isoformat()
    assert d["empty"] is True
    assert d["new_champions"] == [] and d["rising"] == []
    assert d["competitor_news"] == [] and d["heating_products"] == [] and d["alerts"] == []
    assert d["collect"] == {
        "last_run_at": None,
        "last_status": None,
        "ads_seen_today": 0,
        "runs_today": 0,
        "paused_until": None,
        "failing_streak": 0,
    }


def test_campeao_novo_so_quem_ainda_nao_era_ontem(client, db_session):
    hoje = local_day()
    # 14 dias hoje (13 ontem) com 6 variações: cruzou a regra de 14 dias + 5 variações hoje
    novo = _creative(
        db_session, badge="campeao", score=80, start_date=hoje - timedelta(days=14), active_ads=6
    )
    # 40 dias: já era campeão ontem
    _creative(
        db_session, badge="campeao", score=90, start_date=hoje - timedelta(days=40), active_ads=6
    )
    # campeão marcado como "não era campeão" e pausado não entram
    _creative(
        db_session, badge="campeao", start_date=hoje - timedelta(days=14), active_ads=6,
        not_champion=True,
    )
    _creative(
        db_session, badge="ex_campeao", start_date=hoje - timedelta(days=14), active_ads=6,
        is_active=False,
    )
    db_session.commit()
    d = client.get("/api/today").json()
    assert d["empty"] is False
    assert [c["id"] for c in d["new_champions"]] == [novo.id]
    cartao = d["new_champions"][0]
    # mesmo formato do cartão da grade
    grade = client.get("/api/creatives", params={"badge": "campeao"}).json()["items"]
    assert cartao == next(c for c in grade if c["id"] == novo.id)


def test_campeao_novo_usa_o_snapshot_de_ontem(client, db_session):
    from adspy.models import CreativeSnapshot

    hoje = local_day()
    c = _creative(
        db_session, badge="campeao", score=70, start_date=hoje - timedelta(days=20), active_ads=5
    )
    # ontem tinha só 2 variações (regra de 14 dias pede 5): virou campeão hoje
    db_session.add(CreativeSnapshot(creative_id=c.id, day=hoje - timedelta(days=1),
                                    is_active=True, active_ads=2))
    db_session.commit()
    assert [x["id"] for x in client.get("/api/today").json()["new_champions"]] == [c.id]


def test_ascensao_ordenada_por_crescimento_e_limitada(client, db_session):
    baixo = _creative(db_session, badge="ascensao", score=90, score_breakdown=_growth(10))
    alto = _creative(db_session, badge="ascensao", score=50, score_breakdown=_growth(90))
    _creative(db_session, badge="validado", score=99)
    for i in range(14):
        _creative(db_session, badge="ascensao", score=1 + i, score_breakdown=_growth(0))
    db_session.commit()
    ids = [c["id"] for c in client.get("/api/today").json()["rising"]]
    assert len(ids) == 12
    assert ids[:2] == [alto.id, baixo.id]


def test_aviso_de_coletas_seguidas_com_erro(client, db_session):
    agora = datetime.now(UTC)
    for i in range(3):
        db_session.add(
            CollectRun(
                kind="keyword", country="BR", status="blocked",
                started_at=agora - timedelta(minutes=30 - i), finished_at=agora,
                ads_seen=10,
            )
        )
    db_session.commit()
    d = client.get("/api/today").json()
    assert d["collect"]["failing_streak"] == 3
    assert d["collect"]["last_status"] == "blocked"
    assert d["collect"]["runs_today"] >= 1 or local_day(agora) != local_day()
    erro = [a for a in d["alerts"] if a["code"] == "coletas_com_erro"]
    assert erro and erro[0]["level"] == "erro" and "3" in erro[0]["message"]


def test_sem_aviso_com_duas_falhas(client, db_session):
    agora = datetime.now(UTC)
    for i in range(2):
        db_session.add(
            CollectRun(kind="keyword", country="BR", status="error",
                       started_at=agora - timedelta(minutes=10 - i), finished_at=agora)
        )
    db_session.commit()
    d = client.get("/api/today").json()
    assert d["collect"]["failing_streak"] == 2
    assert not [a for a in d["alerts"] if a["code"] == "coletas_com_erro"]


def test_avisos_de_pausa_tarefas_com_falha_e_teto_de_ia(client, db_session, monkeypatch):
    set_paused_until(db_session, datetime.now(UTC) + timedelta(hours=3))
    db_session.add_all(
        [
            Job(queue="media", kind="fetch_media", status="failed",
                finished_at=datetime.now(UTC) - timedelta(hours=1)),
            Job(queue="media", kind="fetch_media", status="failed",
                finished_at=datetime.now(UTC) - timedelta(hours=2)),
            Job(queue="media", kind="fetch_media", status="failed",
                finished_at=datetime.now(UTC) - timedelta(days=3)),  # fora das 24 h
        ]
    )
    db_session.commit()
    monkeypatch.setattr(
        "adspy.modeling.llm.status",
        lambda session, now=None: {"cap_reached": True},
    )
    d = client.get("/api/today").json()
    por_codigo = {a["code"]: a for a in d["alerts"]}
    assert set(por_codigo) == {"coleta_pausada", "tarefas_com_falha", "teto_ia"}
    assert d["collect"]["paused_until"] is not None
    assert "pausada" in por_codigo["coleta_pausada"]["message"]
    assert por_codigo["tarefas_com_falha"]["message"] == "2 tarefas falharam nas últimas 24 horas."
    assert all(a["level"] == "aviso" for a in d["alerts"])


def test_pausa_vencida_nao_aparece(client, db_session):
    set_paused_until(db_session, datetime.now(UTC) - timedelta(hours=1))
    db_session.commit()
    d = client.get("/api/today").json()
    assert d["collect"]["paused_until"] is None and d["alerts"] == []


def test_novidades_dos_concorrentes(client, db_session):
    quieto = Competitor(name="Quieto")
    ativo = Competitor(name="Ativo")
    db_session.add_all([quieto, ativo])
    db_session.flush()
    _creative(
        db_session, _page(db_session, quieto.id),
        first_seen_at=datetime.now(UTC) - timedelta(days=9),
    )
    pagina = _page(db_session, ativo.id)
    _creative(db_session, pagina, first_seen_at=datetime.now(UTC) - timedelta(hours=2))
    _creative(db_session, pagina, first_seen_at=datetime.now(UTC) - timedelta(hours=3))
    _creative(
        db_session, pagina, is_active=False, inactive_since=local_day(),
        first_seen_at=datetime.now(UTC) - timedelta(days=9),
    )
    db_session.commit()
    news = client.get("/api/today").json()["competitor_news"]
    assert news == [
        {"competitor_id": ativo.id, "name": "Ativo", "new_ads": 2, "paused_ads": 1, "scaled": 0}
    ]


def test_produtos_esquentando_com_e_sem_dados_de_ontem(client, db_session):
    hoje = local_day()
    subiu = _product(db_session, temperature=60, active_ads=4, active_creatives=2)
    db_session.add(
        ProductDailyStat(product_id=subiu.id, day=hoje - timedelta(days=1),
                         active_creatives=1, active_ads=1)
    )
    esfriou = _product(db_session, temperature=40, active_ads=1, active_creatives=1)
    db_session.add(
        ProductDailyStat(product_id=esfriou.id, day=hoje - timedelta(days=1),
                         active_creatives=9, active_ads=30)
    )
    sem_historico = _product(db_session, temperature=70)
    oculto = _product(db_session, temperature=99, hidden=True)
    db_session.commit()
    itens = client.get("/api/today").json()["heating_products"]
    ids = [i["id"] for i in itens]
    assert ids == [subiu.id, sem_historico.id]  # quem esfriou e o oculto ficam de fora
    assert oculto.id not in ids and esfriou.id not in ids
    assert itens[0]["delta_24h"] is not None and itens[0]["delta_24h"] > 0
    assert itens[1]["delta_24h"] is None
    assert set(itens[0]) == {
        "id", "name", "image_url", "main_creative", "temperature", "band", "delta_24h",
        "ads_active",
    }
    assert itens[0]["name"] == subiu.title and itens[0]["ads_active"] == 4


def test_produtos_esquentando_sem_nenhum_historico_ordena_por_temperatura(client, db_session):
    baixo = _product(db_session, temperature=30)
    alto = _product(db_session, temperature=80)
    db_session.commit()
    itens = client.get("/api/today").json()["heating_products"]
    assert [i["id"] for i in itens] == [alto.id, baixo.id]
    assert all(i["delta_24h"] is None for i in itens)


def test_filtros_do_painel_hoje(client, db_session):
    hoje = local_day()
    comum = {"badge": "ascensao", "start_date": hoje - timedelta(days=5), "active_ads": 5}
    calvo = _creative(
        db_session, body_text="Tônico contra a calvície", language="pt", **comum
    )
    outro = _creative(
        db_session, body_text="Escova alisadora", language="es", display_format="image", **comum
    )
    db_session.commit()

    def ids(**params):
        return {c["id"] for c in client.get("/api/today", params=params).json()["rising"]}

    assert ids() == {calvo.id, outro.id}
    assert ids(adult_niche="calvicie") == {calvo.id}
    assert ids(adult_niche="todos") == {calvo.id}
    assert ids(language="es") == {outro.id}
    assert ids(format="image") == {outro.id}
    assert ids(adult_niche="calvicie", language="es") == set()
    assert ids(adult_niche="nao_existe") == {calvo.id, outro.id}
    assert ids(offer_type="outros") == {calvo.id, outro.id}
    assert ids(offer_type="dropshipping") == set()
    assert ids(health_niche="todos") == set()
    assert ids(health_niche="nao_existe") == {calvo.id, outro.id}


def test_filtro_do_hoje_nicho_black_saude(client, db_session):
    hoje = local_day()
    comum = {"badge": "ascensao", "start_date": hoje - timedelta(days=5), "active_ads": 5}
    peso = _creative(db_session, body_text="Bajar de peso sin dieta", language="es", **comum)
    outro = _creative(db_session, body_text="Escova alisadora", language="pt", **comum)
    db_session.commit()

    def ids(**params):
        return {c["id"] for c in client.get("/api/today", params=params).json()["rising"]}

    assert ids() == {peso.id, outro.id}
    assert ids(health_niche="emagrecer") == {peso.id}
    assert ids(health_niche="todos") == {peso.id}
    assert ids(health_niche="menopausa") == set()
    assert ids(health_niche="todos", language="pt") == set()


def test_filtro_do_hoje_vale_para_produtos_esquentando(client, db_session):
    com = _product(db_session, temperature=70)
    sem = _product(db_session, temperature=90)
    _creative(db_session, product_id=com.id, body_text="Minoxidil para barba")
    db_session.commit()
    todos = [p["id"] for p in client.get("/api/today").json()["heating_products"]]
    assert set(todos) == {com.id, sem.id}
    r = client.get("/api/today", params={"adult_niche": "todos"}).json()
    assert [p["id"] for p in r["heating_products"]] == [com.id]