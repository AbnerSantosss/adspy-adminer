"""API do léxico dos nichos sensíveis (plano v5, N5a): árvore, termos, sugestões, teste de texto
e reclassificação. Dados inseridos direto no banco de teste."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import func, select

from adspy.api.routes._sensitive_query import NICHE_GROUPS, TREE_NICHES, clear_facets_cache
from adspy.api.routes.creatives import today
from adspy.lexicon import store
from adspy.models import Creative, CreativeSensitive, Job, LexiconSuggestion, LexiconTerm, Page

TERMOS = "/api/lexicon/terms"
DUPLICATA = "Já existe um termo igual"

_seq = {"n": 0}


@pytest.fixture(autouse=True)
def _caches_limpos():
    clear_facets_cache()
    store.clear_cache()
    yield
    clear_facets_cache()
    store.clear_cache()


def termo(db, **kw) -> LexiconTerm:
    _seq["n"] += 1
    dados = {
        "dimension": "nicho",
        "niche": "calvicie",
        "key": None,
        "lang": "pt",
        "term": f"termo {_seq['n']}",
        "display": f"Termo {_seq['n']}",
        "kind": "forte",
        "weight": 1.0,
    }
    dados.update(kw)
    t = LexiconTerm(**dados)
    db.add(t)
    db.flush()
    return t


def classificado(db, **cs) -> Creative:
    _seq["n"] += 1
    pagina = Page(page_id=f"lp{_seq['n']}", name="Loja")
    db.add(pagina)
    db.flush()
    c = Creative(
        creative_key=f"lkey{_seq['n']}", page_id=pagina.id, display_format="video",
        destination="site", qualified=True, countries=["BR"],
        start_date=today() - timedelta(days=5), body_text="Texto",
    )
    db.add(c)
    db.flush()
    dados = {"niches": ["calvicie"], "score": 0.9, "status": "sensivel", "lexicon_version": 1}
    dados.update(cs)
    db.add(CreativeSensitive(creative_id=c.id, **dados))
    db.flush()
    return c


def sugestao(db, **kw) -> LexiconSuggestion:
    _seq["n"] += 1
    dados = {
        "term": f"sugestao {_seq['n']}",
        "display": f"Sugestão {_seq['n']}",
        "lang": "pt",
        "niche_guess": "calvicie",
        "kind_guess": "medio",
        "support": 5,
        "pages": 2,
        "origin": "mineracao",
    }
    dados.update(kw)
    s = LexiconSuggestion(**dados)
    db.add(s)
    db.flush()
    return s


def versao(db) -> int:
    return store.get_version(db)


# ------------------------------------------------------------------ árvore


def test_arvore_vazia(client):
    resp = client.get("/api/lexicon/tree")
    assert resp.status_code == 200, resp.text
    arvore = resp.json()
    assert arvore["version"] == 0
    assert arvore["groups"] == list(NICHE_GROUPS)
    assert [n["niche"] for n in arvore["niches"]] == list(TREE_NICHES)
    calv = next(n for n in arvore["niches"] if n["niche"] == "calvicie")
    assert calv["priority"] is True and calv["terms"] == 0 and calv["ads"] == 0
    assert [s["key"] for s in calv["subniches"]] == list(TREE_NICHES["calvicie"])
    assert next(n for n in arvore["niches"] if n["niche"] == "visao")["priority"] is False
    assert [d["dimension"] for d in arvore["dimensions"]] == [
        "formato", "gancho", "oferta", "publico", "risco", "funil",
    ]


def test_arvore_conta_termos_e_anuncios(client, db_session):
    sub = TREE_NICHES["calvicie"][0]
    termo(db_session, key=sub)
    termo(db_session, key=sub)
    termo(db_session, key=None)
    termo(db_session, key=sub, active=False)
    termo(db_session, niche="nicho_x", key="sub_x")
    termo(db_session, dimension="risco", niche=None, key="promessa_cura")
    termo(db_session, dimension="funil", niche=None, key="vsl", kind="medio", weight=0.6)
    classificado(db_session, subniches=[sub], risk_flags=["promessa_cura"], funnel_type="vsl")
    classificado(db_session, niches=["calvicie", "nicho_x"], subniches=["sub_x"])
    classificado(db_session, status="duvidoso", subniches=[sub])  # duvidoso não conta
    db_session.commit()

    arvore = client.get("/api/lexicon/tree").json()
    calv = next(n for n in arvore["niches"] if n["niche"] == "calvicie")
    assert calv["group"] == "Masculino"
    assert calv["terms"] == 3 and calv["inactive"] == 1 and calv["ads"] == 2
    subs = {s["key"]: s for s in calv["subniches"]}
    assert subs[sub] == {"key": sub, "terms": 2, "ads": 1}
    assert subs[None] == {"key": None, "terms": 1, "ads": 0}  # termos do nicho sem subnicho

    fora = arvore["niches"][-1]
    assert fora["niche"] == "nicho_x" and fora["group"] == "Outros"
    assert fora["terms"] == 1 and fora["ads"] == 1
    assert fora["subniches"] == [{"key": "sub_x", "terms": 1, "ads": 1}]
    assert arvore["groups"][-1] == "Outros"

    dims = {d["dimension"]: d for d in arvore["dimensions"]}
    assert dims["risco"]["keys"] == [{"key": "promessa_cura", "terms": 1, "ads": 1}]
    assert dims["funil"]["keys"] == [{"key": "vsl", "terms": 1, "ads": 1}]
    assert dims["gancho"] == {"dimension": "gancho", "terms": 0, "keys": []}


# ------------------------------------------------------------------ termos


def test_criar_editar_e_apagar_termo(client, db_session):
    corpo = {"niche": "calvicie", "key": "queda", "lang": "pt", "term": "Queda de Cabelo",
             "kind": "forte", "concept": "queda_cabelo"}
    resp = client.post(TERMOS, json=corpo)
    assert resp.status_code == 201, resp.text
    salvo = resp.json()
    t = salvo["term"]
    assert salvo["lexicon_version"] == 1
    assert t["term"] == "queda de cabelo" and t["display"] == "Queda de Cabelo"
    assert t["dimension"] == "nicho" and t["weight"] == pytest.approx(1.0)
    assert t["source"] == "usuario" and t["active"] is True and t["short_guard"] is False
    assert t["concept"] == "queda_cabelo"

    repetido = client.post(TERMOS, json=corpo)
    assert repetido.status_code == 409 and DUPLICATA in repetido.json()["detail"]
    assert versao(db_session) == 1

    url = f"{TERMOS}/{t['id']}"
    editado = client.patch(url, json={"weight": 1.5, "display": "Queda", "collect": True})
    assert editado.status_code == 200, editado.text
    assert editado.json()["lexicon_version"] == 2
    assert editado.json()["term"]["weight"] == pytest.approx(1.5)
    assert editado.json()["term"]["display"] == "Queda" and editado.json()["term"]["collect"]
    assert client.patch(url, json={"weight": 3}).status_code == 422
    assert client.patch(url, json={"kind": "xyz"}).status_code == 422
    assert client.patch(url, json={"term": "  "}).status_code == 422

    outro = client.post(TERMOS, json={**corpo, "term": "calvo"}).json()["term"]
    assert versao(db_session) == 3
    virou_igual = client.patch(f"{TERMOS}/{outro['id']}", json={"term": "Queda de cabelo"})
    assert virou_igual.status_code == 409 and DUPLICATA in virou_igual.json()["detail"]
    assert versao(db_session) == 3

    apagado = client.delete(url)
    assert apagado.status_code == 200
    assert apagado.json() == {
        "id": t["id"], "deleted": True, "deactivated": False, "lexicon_version": 4,
    }
    assert db_session.get(LexiconTerm, t["id"]) is None
    assert client.patch(url, json={"weight": 1}).status_code == 404
    assert client.delete(url).json()["detail"] == "Termo não encontrado."


def test_listar_termos_com_filtros(client, db_session):
    a = termo(db_session, term="queda de cabelo", display="Queda de cabelo", key="queda")
    b = termo(db_session, term="hair loss", display="Hair loss", lang="en", key="queda")
    c = termo(db_session, term="calvo", display="Calvo", active=False)
    d = termo(db_session, dimension="gancho", niche=None, key="noticia", term="urgente",
              display="Urgente", kind="medio", weight=0.6)
    db_session.commit()

    def q(params: str = "") -> list[int]:
        resp = client.get(f"{TERMOS}?{params}")
        assert resp.status_code == 200, resp.text
        return sorted(i["id"] for i in resp.json()["items"])

    assert q() == sorted([a.id, b.id, c.id, d.id])
    assert q("dimension=gancho") == [d.id]
    assert q("lang=en") == [b.id]
    assert q("active=false") == [c.id]
    assert q("niche=calvicie&key=queda") == sorted([a.id, b.id])
    assert q("q=Quéda") == [a.id]  # busca sem acento também acha
    assert q("q=loss") == [b.id]
    pagina = client.get(f"{TERMOS}?page_size=2&page=2").json()
    assert pagina["total"] == 4 and len(pagina["items"]) == 2


def test_termo_da_semente_so_desliga(client, db_session):
    semente = termo(db_session, source="semente")
    db_session.commit()
    resp = client.delete(f"{TERMOS}/{semente.id}")
    assert resp.status_code == 200
    assert resp.json()["deleted"] is False and resp.json()["deactivated"] is True
    db_session.expire_all()
    assert db_session.get(LexiconTerm, semente.id).active is False


@pytest.mark.parametrize(
    ("mudanca", "texto"),
    [
        ({"dimension": "xyz"}, "dimension"),
        ({"lang": "xx"}, "lang"),
        ({"kind": "xyz"}, "kind"),
        ({"term": "   "}, "O termo está vazio."),
        ({"niche": None}, "Termo de nicho precisa do nicho."),
        ({"weight": 3}, "O peso vai de 0 a 2."),
        ({"weight": -1}, "O peso vai de 0 a 2."),
    ],
)
def test_criar_termo_invalido(client, db_session, mudanca, texto):
    corpo = {"niche": "calvicie", "lang": "pt", "term": "careca", "kind": "forte", **mudanca}
    resp = client.post(TERMOS, json=corpo)
    assert resp.status_code == 422 and texto in resp.json()["detail"]
    assert db_session.scalar(select(func.count()).select_from(LexiconTerm)) == 0
    assert versao(db_session) == 0


def test_termo_curto_e_dimensao_geral(client):
    curto = client.post(TERMOS, json={
        "niche": "calvicie", "lang": "*", "term": "DHT", "kind": "ingrediente",
    }).json()["term"]
    assert curto["term"] == "dht" and curto["short_guard"] is True
    assert curto["weight"] == pytest.approx(0.3)  # peso padrão do tipo

    gancho = client.post(TERMOS, json={
        "dimension": "gancho", "niche": "calvicie", "key": "noticia", "lang": "pt",
        "term": "urgente", "kind": "medio",
    })
    assert gancho.status_code == 201, gancho.text
    g = gancho.json()["term"]
    assert g["dimension"] == "gancho" and g["niche"] is None and g["key"] == "noticia"
    assert g["weight"] == pytest.approx(0.6)


# ------------------------------------------------------------------ sugestões


def test_sugestoes_listar_aceitar_e_recusar(client, db_session):
    s1 = sugestao(db_session, support=10, pages=3)
    s2 = sugestao(db_session, support=10, pages=5)
    s3 = sugestao(db_session, support=2, status="recusada")
    db_session.commit()

    pendentes = client.get("/api/lexicon/suggestions").json()
    assert [i["id"] for i in pendentes["items"]] == [s2.id, s1.id] and pendentes["total"] == 2
    assert client.get("/api/lexicon/suggestions?status=todas").json()["total"] == 3
    recusadas = client.get("/api/lexicon/suggestions?status=recusada").json()
    assert [i["id"] for i in recusadas["items"]] == [s3.id]
    assert client.get("/api/lexicon/suggestions?status=xyz").status_code == 422

    url1 = f"/api/lexicon/suggestions/{s1.id}"
    aceita = client.post(f"{url1}/accept", json={"kind": "forte", "collect": True,
                                                  "key": "entradas"})
    assert aceita.status_code == 200, aceita.text
    corpo = aceita.json()
    assert corpo["suggestion"]["status"] == "aceita" and corpo["lexicon_version"] == 1
    t = corpo["term"]
    assert t["kind"] == "forte" and t["weight"] == pytest.approx(1.0) and t["collect"] is True
    assert t["niche"] == "calvicie" and t["key"] == "entradas" and t["source"] == "minerado"
    assert t["display"] == s1.display

    de_novo = client.post(f"{url1}/accept")
    assert de_novo.status_code == 409 and de_novo.json()["detail"] == "Essa sugestão já foi aceita."
    assert client.post(f"{url1}/reject").status_code == 409

    url2 = f"/api/lexicon/suggestions/{s2.id}"
    assert client.post(f"{url2}/accept", json={"lang": "xx"}).status_code == 422
    tipo_ruim = client.post(f"{url2}/accept", json={"kind": "xyz"})
    assert tipo_ruim.status_code == 422 and "Dados inválidos" in tipo_ruim.json()["detail"]
    recusada = client.post(f"{url2}/reject")
    assert recusada.status_code == 200
    assert recusada.json()["suggestion"]["status"] == "recusada"
    assert recusada.json()["suggestion"]["decided_at"] is not None
    assert client.post(f"{url2}/reject").status_code == 200  # recusar de novo não muda nada

    # aceitar uma recusada vale
    assert client.post(f"/api/lexicon/suggestions/{s3.id}/accept").status_code == 200
    assert versao(db_session) == 2

    for acao in ("accept", "reject"):
        r = client.post(f"/api/lexicon/suggestions/999999/{acao}")
        assert r.status_code == 404 and r.json()["detail"] == "Sugestão não encontrada."


# ------------------------------------------------------------------ teste de texto


def test_teste_de_texto(client, db_session):
    vazio = client.post("/api/lexicon/test", json={"text": "   "})
    assert vazio.status_code == 422 and vazio.json()["detail"] == "O texto está vazio."

    resp = client.post("/api/lexicon/test", json={
        "text": "Acabe com a disfunção erétil de vez.", "lang": "pt",
        "url": "https://exemplo.com/oferta",
    })
    assert resp.status_code == 200, resp.text
    r = resp.json()
    assert r["status"] == "sensivel" and r["primary_niche"] == "desempenho_masculino"
    assert r["primary_subniche"] == "disfuncao_eretil"
    assert r["niches"][0]["niche"] == "desempenho_masculino"
    assert "disfuncao_eretil" in r["niches"][0]["subniches"]
    assert r["matched"] and r["lexicon_version"] == 0  # banco sem termos: usa a semente

    # nada é gravado
    assert db_session.scalar(select(func.count()).select_from(CreativeSensitive)) == 0
    assert db_session.scalar(select(func.count()).select_from(LexiconTerm)) == 0
    assert client.post("/api/lexicon/test", json={"text": "x" * 20001}).status_code == 422


# ------------------------------------------------------------------ reclassificação e caches


def test_reclassificar_sem_repetir_pedido(client, db_session):
    primeiro = client.post("/api/lexicon/reclassify").json()
    assert primeiro["queued"] is True and primeiro["job_id"]
    segundo = client.post("/api/lexicon/reclassify").json()
    assert segundo == {"queued": False, "job_id": primeiro["job_id"]}

    client.post(TERMOS, json={"niche": "calvicie", "lang": "pt", "term": "careca",
                              "kind": "forte"})
    terceiro = client.post("/api/lexicon/reclassify").json()
    assert terceiro["queued"] is True and terceiro["job_id"] != primeiro["job_id"]
    job = db_session.get(Job, terceiro["job_id"])
    assert job.payload["version"] == 1 and job.payload["reclassify"] is True


def test_mudanca_no_lexico_limpa_o_cache_das_facetas(client, db_session):
    classificado(db_session)
    db_session.commit()
    assert client.get("/api/sensitive/facets").json()["cached"] is False
    assert client.get("/api/sensitive/facets").json()["cached"] is True
    client.post(TERMOS, json={"niche": "calvicie", "lang": "pt", "term": "careca",
                              "kind": "forte"})
    assert client.get("/api/sensitive/facets").json()["cached"] is False
