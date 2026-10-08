"""API da esteira de testes (`/api/pipeline`)."""

from __future__ import annotations

from adspy.models import Creative, MediaAsset, Page, PipelineCard, Product

_seq = {"n": 0}
ETAPAS = ["minerado", "em_analise", "criativos_prontos", "subido", "validado", "descartado"]


def _product(db, **kw) -> Product:
    _seq["n"] += 1
    dados = {
        "product_key": f"e{_seq['n']}.com/p",
        "domain": f"e{_seq['n']}.com",
        "title": f"Produto {_seq['n']}",
        "temperature": 62,
        "image_path": "img/p.jpg",
    }
    dados.update(kw)
    p = Product(**dados)
    db.add(p)
    db.flush()
    return p


def _creative(db, **kw) -> Creative:
    _seq["n"] += 1
    pg = Page(page_id=f"ep{_seq['n']}", name="Loja")
    db.add(pg)
    db.flush()
    dados = {
        "creative_key": f"ek{_seq['n']}",
        "page_id": pg.id,
        "display_format": "video",
        "destination": "site",
        "qualified": True,
        "title": "Título do anúncio",
        "badge": "campeao",
        "score": 81.5,
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def _add(client, **body):
    return client.post("/api/pipeline", json=body)


def _board(client) -> dict:
    return {s["key"]: s for s in client.get("/api/pipeline").json()["stages"]}


def test_quadro_vazio_tem_as_seis_etapas_em_ordem(client):
    stages = client.get("/api/pipeline").json()["stages"]
    assert [s["key"] for s in stages] == ETAPAS
    assert [s["label"] for s in stages] == [
        "Minerado", "Em análise", "Criativos prontos", "Subido", "Validado", "Descartado"
    ]
    assert all(s["count"] == 0 and s["cards"] == [] for s in stages)
    assert client.get("/api/pipeline/summary").json() == {k: 0 for k in ETAPAS}


def test_cria_por_produto(client, db_session):
    p = _product(db_session)
    db_session.commit()
    r = _add(client, product_id=p.id, notes="  testar frete  ")
    assert r.status_code == 201, r.text
    c = r.json()
    assert (c["stage"], c["position"], c["priority"], c["notes"]) == (
        "minerado", 0, "media", "testar frete"
    )
    assert c["product"] == {
        "id": p.id, "name": p.title, "image_url": "/media/img/p.jpg", "temperature": 62.0,
        "band": "aquecendo",
    }
    assert c["creative"] is None
    assert c["created_at"] and c["updated_at"]


def test_cria_por_criativo_e_preenche_o_produto(client, db_session):
    p = _product(db_session)
    cr = _creative(db_session, product_id=p.id)
    db_session.add(
        MediaAsset(creative_id=cr.id, kind="thumb", position=0, status="ok", path="t/1.jpg",
                   source_url="http://x/y.jpg")
    )
    db_session.commit()
    r = _add(client, creative_id=cr.id, stage="em_analise", priority="alta")
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["stage"] == "em_analise" and c["priority"] == "alta"
    assert c["product"]["id"] == p.id
    assert c["creative"] == {
        "id": cr.id, "title": "Título do anúncio", "thumb_url": "/media/t/1.jpg",
        "badge": "campeao", "score": 81.5,
    }


def test_criativo_sem_produto(client, db_session):
    cr = _creative(db_session)
    db_session.commit()
    r = _add(client, creative_id=cr.id)
    assert r.status_code == 201 and r.json()["product"] is None
    assert r.json()["creative"]["thumb_url"] is None
    assert _add(client, creative_id=cr.id).status_code == 409


def test_duplicado_por_produto_e_pelo_criativo_do_produto(client, db_session):
    p = _product(db_session)
    cr = _creative(db_session, product_id=p.id)
    db_session.commit()
    assert _add(client, product_id=p.id).status_code == 201
    r = _add(client, product_id=p.id)
    assert r.status_code == 409 and r.json()["detail"] == "Já está na esteira."
    assert _add(client, creative_id=cr.id).status_code == 409  # mesmo produto


def test_validacoes_da_criacao(client, db_session):
    r = _add(client)
    assert r.status_code == 422 and r.json()["detail"] == "Informe product_id ou creative_id."
    assert _add(client, product_id=999).status_code == 404
    assert _add(client, creative_id=999).status_code == 404
    p = _product(db_session)
    db_session.commit()
    assert _add(client, product_id=p.id, stage="inexistente").status_code == 422
    assert _add(client, product_id=p.id, priority="urgente").status_code == 422


def test_position_e_o_fim_da_etapa(client, db_session):
    ps = [_product(db_session) for _ in range(3)]
    db_session.commit()
    pos = [_add(client, product_id=p.id).json()["position"] for p in ps]
    assert pos == [0, 1, 2]
    ids = [c["product"]["id"] for c in _board(client)["minerado"]["cards"]]
    assert ids == [p.id for p in ps]
    assert _board(client)["minerado"]["count"] == 3


def _tres_cartoes(client, db_session):
    ps = [_product(db_session) for _ in range(3)]
    db_session.commit()
    return [_add(client, product_id=p.id).json()["id"] for p in ps]


def test_mover_na_mesma_etapa_reordena_denso(client, db_session):
    a, b, c = _tres_cartoes(client, db_session)
    r = client.patch(f"/api/pipeline/{c}", json={"position": 0})
    assert r.status_code == 200 and r.json()["position"] == 0
    cards = _board(client)["minerado"]["cards"]
    assert [(x["id"], x["position"]) for x in cards] == [(c, 0), (a, 1), (b, 2)]


def test_mover_de_etapa_reordena_origem_e_destino(client, db_session):
    a, b, c = _tres_cartoes(client, db_session)
    # leva o do meio para "subido" (vazio): vai para o fim
    r = client.patch(f"/api/pipeline/{b}", json={"stage": "subido"})
    assert r.status_code == 200 and (r.json()["stage"], r.json()["position"]) == ("subido", 0)
    quadro = _board(client)
    assert [(x["id"], x["position"]) for x in quadro["minerado"]["cards"]] == [(a, 0), (c, 1)]
    # leva outro para a posição 0 de "subido": o anterior desce
    client.patch(f"/api/pipeline/{c}", json={"stage": "subido", "position": 0})
    quadro = _board(client)
    assert [(x["id"], x["position"]) for x in quadro["subido"]["cards"]] == [(c, 0), (b, 1)]
    assert [(x["id"], x["position"]) for x in quadro["minerado"]["cards"]] == [(a, 0)]
    assert client.get("/api/pipeline/summary").json() == {
        "minerado": 1, "em_analise": 0, "criativos_prontos": 0, "subido": 2,
        "validado": 0, "descartado": 0,
    }


def test_posicao_acima_do_fim_vai_para_o_fim(client, db_session):
    a, b, c = _tres_cartoes(client, db_session)
    client.patch(f"/api/pipeline/{a}", json={"position": 99})
    assert [x["id"] for x in _board(client)["minerado"]["cards"]] == [b, c, a]


def test_mover_atualiza_updated_at(client, db_session):
    a, *_ = _tres_cartoes(client, db_session)
    antes = db_session.get(PipelineCard, a).updated_at
    db_session.expire_all()
    client.patch(f"/api/pipeline/{a}", json={"stage": "validado"})
    db_session.expire_all()
    assert db_session.get(PipelineCard, a).updated_at >= antes


def test_patch_prioridade_notas_e_erros(client, db_session):
    a, *_ = _tres_cartoes(client, db_session)
    r = client.patch(f"/api/pipeline/{a}", json={"priority": "baixa", "notes": "olhar de novo"})
    assert r.status_code == 200
    assert (r.json()["priority"], r.json()["notes"], r.json()["stage"]) == (
        "baixa", "olhar de novo", "minerado"
    )
    assert client.patch(f"/api/pipeline/{a}", json={"notes": ""}).json()["notes"] is None
    assert client.patch(f"/api/pipeline/{a}", json={"stage": "xis"}).status_code == 422
    assert client.patch(f"/api/pipeline/{a}", json={"priority": "xis"}).status_code == 422
    assert client.patch("/api/pipeline/9999", json={"priority": "alta"}).status_code == 404


def test_apagar_fecha_o_buraco(client, db_session):
    a, b, c = _tres_cartoes(client, db_session)
    assert client.delete(f"/api/pipeline/{a}").status_code == 204
    assert [(x["id"], x["position"]) for x in _board(client)["minerado"]["cards"]] == [
        (b, 0), (c, 1)
    ]
    assert client.delete(f"/api/pipeline/{a}").status_code == 404


def test_apagar_o_produto_leva_o_cartao(client, db_session):
    p = _product(db_session)
    db_session.commit()
    _add(client, product_id=p.id)
    db_session.delete(p)
    db_session.commit()
    assert client.get("/api/pipeline/summary").json()["minerado"] == 0
