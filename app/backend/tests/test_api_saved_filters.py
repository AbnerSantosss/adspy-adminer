"""API das receitas de filtro (`/api/saved-filters`)."""

from __future__ import annotations

from adspy.models import SavedFilter
from adspy.seeds import data
from adspy.seeds.run import seed_saved_filters, seed_tech_signatures

NOMES_PRONTAS = [
    "Campeões de dropshipping BR",
    "Infoproduto com VSL",
    "Decolando agora",
    "Copiados por várias páginas",
    "Campeões dos EUA",
    "Em alta",
    "Ofertas agressivas",
    "VSL agressiva",
    "Dropshipping EUA agressivo",
    "Drop Latam contra entrega",
    "Europa com alcance confirmado",
    "Infoproduto em inglês",
]
N_PRONTAS = len(NOMES_PRONTAS)


def _lista(client, **params) -> list[dict]:
    r = client.get("/api/saved-filters", params=params)
    assert r.status_code == 200, r.text
    return r.json()["items"]


def test_lista_vazia(client):
    assert client.get("/api/saved-filters").json() == {"items": []}


def test_cria_lista_altera_e_apaga(client):
    r = client.post(
        "/api/saved-filters",
        json={"name": "  Meus   vídeos ", "params": {"badge": ["campeao"], "country": ["BR"]}},
    )
    assert r.status_code == 201, r.text
    nova = r.json()
    assert nova["name"] == "Meus vídeos"
    assert nova["scope"] == "creatives" and nova["builtin"] is False
    assert nova["params"] == {"badge": ["campeao"], "country": ["BR"]}
    assert set(nova) == {"id", "name", "scope", "params", "builtin"}

    assert [i["id"] for i in _lista(client, scope="creatives")] == [nova["id"]]
    assert _lista(client, scope="products") == []

    r = client.patch(f"/api/saved-filters/{nova['id']}", json={"name": "Vídeos BR"})
    assert r.status_code == 200 and r.json()["name"] == "Vídeos BR"
    assert r.json()["params"] == nova["params"]  # params intactos
    r = client.patch(f"/api/saved-filters/{nova['id']}", json={"params": {"min_replicas": 3}})
    assert r.json()["params"] == {"min_replicas": 3} and r.json()["name"] == "Vídeos BR"

    assert client.delete(f"/api/saved-filters/{nova['id']}").status_code == 204
    assert _lista(client) == []
    assert client.delete(f"/api/saved-filters/{nova['id']}").status_code == 404
    assert client.patch(f"/api/saved-filters/{nova['id']}", json={"name": "x"}).status_code == 404


def test_nome_repetido_no_mesmo_escopo(client):
    corpo = {"name": "Minha receita", "params": {}}
    assert client.post("/api/saved-filters", json=corpo).status_code == 201
    r = client.post("/api/saved-filters", json={**corpo, "name": "minha RECEITA"})
    assert r.status_code == 409 and r.json()["detail"] == "Já existe uma receita com esse nome."
    # em outro escopo pode
    assert client.post("/api/saved-filters", json={**corpo, "scope": "products"}).status_code == 201
    # renomear para um nome já usado também dá 409
    outra = client.post("/api/saved-filters", json={"name": "Outra", "params": {}}).json()
    r = client.patch(f"/api/saved-filters/{outra['id']}", json={"name": "Minha receita"})
    assert r.status_code == 409
    # manter o próprio nome é permitido
    r = client.patch(f"/api/saved-filters/{outra['id']}", json={"name": "Outra"})
    assert r.status_code == 200


def test_validacoes(client):
    assert client.post("/api/saved-filters", json={"name": "   ", "params": {}}).status_code == 422
    r = client.post("/api/saved-filters", json={"name": "x", "scope": "lixo", "params": {}})
    assert r.status_code == 422
    assert client.get("/api/saved-filters", params={"scope": "lixo"}).status_code == 422
    assert client.post("/api/saved-filters", json={"params": {}}).status_code == 422


def test_receita_pronta_nao_muda_nem_some(client, db_session):
    seed_tech_signatures(db_session)
    seed_saved_filters(db_session)
    db_session.commit()
    pronta = _lista(client)[0]
    assert pronta["builtin"] is True
    r = client.patch(f"/api/saved-filters/{pronta['id']}", json={"name": "Outro nome"})
    assert r.status_code == 409 and r.json()["detail"] == "Receita pronta não pode ser alterada."
    r = client.delete(f"/api/saved-filters/{pronta['id']}")
    assert r.status_code == 409 and r.json()["detail"] == "Receita pronta não pode ser apagada."
    assert len(_lista(client)) == N_PRONTAS


def test_prontas_vem_primeiro_e_depois_por_nome(client, db_session):
    seed_tech_signatures(db_session)
    seed_saved_filters(db_session)
    db_session.commit()
    for nome in ("Aaa minha", "Zzz minha"):
        client.post("/api/saved-filters", json={"name": nome, "params": {}})
    itens = _lista(client, scope="creatives")
    assert [i["builtin"] for i in itens] == [True] * N_PRONTAS + [False] * 2
    assert sorted(i["name"] for i in itens[:N_PRONTAS]) == sorted(NOMES_PRONTAS)
    nomes_prontas = [i["name"] for i in itens[:N_PRONTAS]]
    assert nomes_prontas == sorted(nomes_prontas, key=str.lower)
    assert [i["name"] for i in itens[N_PRONTAS:]] == ["Aaa minha", "Zzz minha"]


def test_as_prontas_usam_filtros_que_a_grade_aceita(client, db_session):
    seed_tech_signatures(db_session)
    seed_saved_filters(db_session)
    db_session.commit()
    itens = [i for i in _lista(client, scope="creatives") if i["builtin"]]
    assert sorted(i["name"] for i in itens) == sorted(NOMES_PRONTAS)
    for item in itens:
        assert item["params"], item["name"]
        r = client.get("/api/creatives", params=item["params"])
        assert r.status_code == 200, (item["name"], r.text)
        assert "items" in r.json()


def test_prontas_batem_com_a_constante_do_codigo(client, db_session):
    seed_tech_signatures(db_session)
    seed_saved_filters(db_session)
    db_session.commit()
    esperado = {f["name"]: f["params"] for f in data.SAVED_FILTERS}
    assert set(esperado) == set(NOMES_PRONTAS)
    for item in _lista(client):
        assert item["params"] == esperado[item["name"]]


def test_pronta_antiga_no_banco_e_alinhada_na_listagem(client, db_session):
    """Receita pronta gravada com filtros que não existem mais volta com os atuais."""
    db_session.add(
        SavedFilter(
            name="Decolando agora", scope="creatives", builtin=True,
            params={"has_vsl": True, "badge": ["ascensao"]},
        )
    )
    db_session.commit()
    item = _lista(client)[0]
    assert item["params"] == {"badge": ["ascensao"]}
    db_session.expire_all()
    assert db_session.query(SavedFilter).one().params == {"badge": ["ascensao"]}
