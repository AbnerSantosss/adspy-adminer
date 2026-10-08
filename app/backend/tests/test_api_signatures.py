"""API das assinaturas de tecnologia (`/api/signatures`)."""

from __future__ import annotations

from adspy.enrich import signatures as enrich
from adspy.models import TechSignature
from adspy.seeds.run import seed_tech_signatures


def _nova(client, **kw):
    corpo = {"name": "Hotmart", "category": "checkout", "pattern": "pay.hotmart.com"}
    corpo.update(kw)
    return client.post("/api/signatures", json=corpo)


def _lista(client, **params) -> dict:
    r = client.get("/api/signatures", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def _padroes(db) -> set[str]:
    return {s.pattern for s in enrich.load_signatures(db)}


def test_lista_vazia_traz_as_opcoes(client):
    d = _lista(client)
    assert d["items"] == []
    assert d["categories"] == ["checkout", "info_platform", "store_platform", "vsl_player", "pixel"]
    assert d["match_in_options"] == ["html", "url"]
    assert set(d["category_labels"]) == set(d["categories"])


def test_cria_com_padroes_e_devolve_201(client):
    r = _nova(client, name="  Hotmart  ", pattern="  pay.hotmart.com ")
    assert r.status_code == 201, r.text
    assert r.json() == {
        "id": r.json()["id"], "name": "Hotmart", "category": "checkout",
        "pattern": "pay.hotmart.com", "match_in": "html", "active": True,
    }
    r2 = _nova(client, name="Kiwify", pattern="pay.kiwify.com.br", match_in="url", active=False)
    assert r2.status_code == 201
    assert r2.json()["match_in"] == "url" and r2.json()["active"] is False


def test_simbolos_de_codigo_valem_como_texto(client):
    """O trecho é procurado como texto, então `fbq(` é válido."""
    assert _nova(client, name="Meta", category="pixel", pattern="fbq(").status_code == 201


def test_validacoes_dao_422(client):
    assert _nova(client, category="inexistente").status_code == 422
    assert _nova(client, match_in="corpo").status_code == 422
    assert _nova(client, name="   ").status_code == 422
    assert _nova(client, pattern="   ").status_code == 422
    r = client.post("/api/signatures", json={"name": "x"})
    assert r.status_code == 422
    assert _lista(client)["items"] == []


def test_nome_repetido_na_mesma_categoria_da_409(client):
    assert _nova(client).status_code == 201
    r = _nova(client, name="hotmart")
    assert r.status_code == 409
    assert r.json()["detail"] == "Já existe uma assinatura com esse nome."
    # outro trecho da mesma plataforma é permitido
    assert _nova(client, pattern="hotmart.com/checkout").status_code == 201
    # mesmo nome em outra categoria é permitido
    assert _nova(client, category="info_platform").status_code == 201


def test_lista_ordenada_e_filtrada_por_categoria(client):
    _nova(client, name="Zeta", category="vsl_player", pattern="zeta")
    _nova(client, name="Beta", category="checkout", pattern="beta")
    _nova(client, name="Alfa", category="checkout", pattern="alfa")
    _nova(client, name="Loja", category="store_platform", pattern="loja")
    nomes = [(i["category"], i["name"]) for i in _lista(client)["items"]]
    assert nomes == [
        ("checkout", "Alfa"), ("checkout", "Beta"), ("store_platform", "Loja"),
        ("vsl_player", "Zeta"),
    ]
    so_checkout = _lista(client, category="checkout")["items"]
    assert [i["name"] for i in so_checkout] == ["Alfa", "Beta"]
    assert _lista(client, category="pixel")["items"] == []


def test_altera_parcialmente(client):
    a = _nova(client).json()
    r = client.patch(f"/api/signatures/{a['id']}", json={"active": False})
    assert r.status_code == 200
    assert r.json() == {**a, "active": False}
    r = client.patch(
        f"/api/signatures/{a['id']}",
        json={"name": "Hotmart 2", "pattern": "hotmart.com", "match_in": "url"},
    )
    assert r.json()["name"] == "Hotmart 2" and r.json()["match_in"] == "url"
    assert r.json()["pattern"] == "hotmart.com" and r.json()["active"] is False
    assert client.patch(f"/api/signatures/{a['id']}", json={"category": "xis"}).status_code == 422
    assert client.patch(f"/api/signatures/{a['id']}", json={"match_in": "xis"}).status_code == 422
    assert client.patch(f"/api/signatures/{a['id']}", json={"pattern": " "}).status_code == 422
    assert client.patch("/api/signatures/9999", json={"active": True}).status_code == 404


def test_alterar_para_repetir_outra_da_409(client):
    _nova(client, name="Um", pattern="um")
    dois = _nova(client, name="Dois", pattern="um").json()
    r = client.patch(f"/api/signatures/{dois['id']}", json={"name": "Um"})
    assert r.status_code == 409
    # salvar sem mudar nada não conflita consigo mesma
    assert client.patch(f"/api/signatures/{dois['id']}", json={"name": "Dois"}).status_code == 200


def test_apaga(client):
    a = _nova(client).json()
    assert client.delete(f"/api/signatures/{a['id']}").status_code == 204
    assert _lista(client)["items"] == []
    assert client.delete(f"/api/signatures/{a['id']}").status_code == 404


def test_cache_do_enrich_e_invalidado_a_cada_mudanca(client, db_session):
    enrich.invalidate_signatures()
    assert _padroes(db_session) == set()  # aquece o cache vazio

    a = _nova(client, pattern="Pay.Hotmart.com").json()
    assert _padroes(db_session) == {"pay.hotmart.com"}  # criou: cache refeito

    # alterar o trecho não muda contagem nem maior id; só a invalidação evita o dado velho
    client.patch(f"/api/signatures/{a['id']}", json={"pattern": "hotmart.com/novo"})
    assert _padroes(db_session) == {"hotmart.com/novo"}

    client.patch(f"/api/signatures/{a['id']}", json={"active": False})
    assert _padroes(db_session) == set()
    client.patch(f"/api/signatures/{a['id']}", json={"active": True})
    assert _padroes(db_session) == {"hotmart.com/novo"}

    client.delete(f"/api/signatures/{a['id']}")
    assert _padroes(db_session) == set()


def test_assinatura_criada_pela_api_e_detectada(client, db_session):
    enrich.invalidate_signatures()
    _nova(client, name="Minha Plataforma", category="info_platform", pattern="minhaplat.com")
    achou = enrich.detect(
        "<a href='https://pay.MinhaPlat.com/x'>comprar</a>", None,
        enrich.load_signatures(db_session),
    )
    assert achou.info_platform == "Minha Plataforma"


def test_assinaturas_de_fabrica_aparecem(client, db_session):
    seed_tech_signatures(db_session)
    db_session.commit()
    total = db_session.query(TechSignature).count()
    assert total > 0
    d = _lista(client)
    assert len(d["items"]) == total
    cats = [i["category"] for i in d["items"]]
    assert cats == sorted(cats)
