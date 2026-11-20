"""GET/PATCH /api/settings, reset, rescore e os metadados de settings_meta."""

import pytest
from sqlalchemy import select

from adspy.jobs.scheduler import get_setting
from adspy.models import Job
from adspy.seeds.data import SETTINGS_DEFAULTS_STATIC
from adspy.seeds.run import seed_settings
from adspy.settings_meta import GROUPS, META_BY_KEY, SETTINGS_META, default_of, get_path


@pytest.fixture
def semeado(db_session):
    seed_settings(db_session)
    db_session.commit()
    return db_session


def itens(client) -> dict[str, dict]:
    r = client.get("/api/settings")
    assert r.status_code == 200, r.text
    return {i["key"]: i for i in r.json()["items"]}


def test_get_lista_so_chaves_editaveis_com_o_formato_combinado(client, semeado):
    corpo = client.get("/api/settings").json()
    assert {g["key"] for g in corpo["groups"]} == {
        "selos", "nota", "coleta", "midia", "precificacao", "oportunidade", "sensiveis", "ia",
        "operacao",
    }
    todos = {i["key"]: i for i in corpo["items"]}
    assert set(todos) == {m.key for m in SETTINGS_META}
    for i in corpo["items"]:
        assert {"key", "value", "default", "label", "description", "group", "type"} <= set(i)
        assert i["group"] in {k for k, _ in GROUPS}
        assert i["type"] in {"number", "text", "bool", "list", "json"}
        assert i["label"] and i["description"]
        assert i["value"] == i["default"]  # banco recém-semeado
    assert todos["badge_rules.campeao.any.0.min_days"]["value"] == 14
    assert todos["score_weights.variations"]["value"] == 35
    assert todos["collect_window"]["value"] == "08:00-23:00"
    assert todos["collect_window"]["type"] == "text"
    assert todos["media_policy.archive_min_badge"]["options"] == [
        "teste", "validado", "ascensao", "campeao",
    ]
    # nada de chaves internas do sistema
    assert not any(k.startswith(("schedule", "collect_paused", "collect_budget")) for k in todos)
    # da IA: interruptor, teto mensal e fornecedor por tarefa (a chave da API nunca aparece)
    assert [k for k in todos if k.startswith("ai_")] == [
        "ai_on", "ai_monthly_cap_usd", "ai_routing.anatomy", "ai_routing.translate_adapt",
        "ai_routing.opportunity_verdict", "ai_routing.executive_summary",
    ]
    assert not any("key" in k for k in todos if k.startswith("ai_"))
    assert todos["ai_monthly_cap_usd"]["group"] == "ia"
    assert todos["ai_monthly_cap_usd"]["value"] == 5


def test_get_sem_seed_cai_nos_padroes(client, db_session):
    assert itens(client)["score_weights.longevity"]["value"] == 30


def test_defaults_do_meta_existem_no_seed():
    for m in SETTINGS_META:
        assert default_of(m) is not None, m.key
        raiz = SETTINGS_DEFAULTS_STATIC[m.root]
        assert get_path(raiz, m.path) == default_of(m)


def test_patch_grava_e_devolve_a_lista_atualizada(client, semeado):
    resp = client.patch(
        "/api/settings",
        json={"badge_rules.campeao.any.0.min_days": 20, "score_weights.growth": 10,
              "collect_window": "09:00-22:30"},
    )
    assert resp.status_code == 200, resp.text
    todos = {i["key"]: i for i in resp.json()["items"]}
    assert todos["badge_rules.campeao.any.0.min_days"]["value"] == 20
    assert todos["score_weights.growth"]["value"] == 10
    assert todos["collect_window"]["value"] == "09:00-22:30"
    assert todos["badge_rules.campeao.any.0.min_days"]["default"] == 14
    # o resto da chave raiz continua intacto no banco
    regras = get_setting(semeado, "badge_rules")
    assert regras["campeao"]["any"][0] == {"min_days": 20, "min_variations": 5}
    assert regras["campeao"]["any"][1] == {"min_days": 30, "min_variations": 3}
    assert regras["validado"] == {"min_days": 7, "min_variations": 2}
    assert get_setting(semeado, "score_weights") == {
        "longevity": 30, "variations": 35, "growth": 10, "replication": 15, "impressions": 0,
    }


def test_patch_do_teto_mensal_de_ia_aceita_decimal(client, semeado):
    resp = client.patch("/api/settings", json={"ai_monthly_cap_usd": 2.5})
    assert resp.status_code == 200, resp.text
    todos = {i["key"]: i for i in resp.json()["items"]}
    assert todos["ai_monthly_cap_usd"]["value"] == 2.5
    assert get_setting(semeado, "ai_monthly_cap_usd") == 2.5  # não é descartado por tipo
    assert itens(client)["ai_monthly_cap_usd"]["value"] == 2.5
    assert client.patch("/api/settings", json={"ai_monthly_cap_usd": -1}).status_code == 422


@pytest.mark.parametrize(
    "corpo,trecho",
    [
        ({"nao.existe": 1}, "Configuração desconhecida: nao.existe."),
        ({"score_weights.growth": "muito"}, "informe um número."),
        ({"score_weights.growth": True}, "informe um número."),
        ({"score_weights.growth": -1}, "o menor valor permitido é 0."),
        ({"badge_rules.validado.min_days": 99999}, "o maior valor permitido é 3650."),
        ({"badge_rules.validado.min_days": 7.5}, "informe um número inteiro."),
        ({"collect_window": "oito às onze"}, "use o formato HH:MM-HH:MM"),
        ({"collect_window": "08:00-25:00"}, "horário fora do dia"),
        ({"collect_window": 8}, "informe um texto."),
        ({"media_policy.archive_min_badge": "ouro"}, "escolha uma destas opções"),
        ({}, "Nenhuma configuração informada."),
    ],
)
def test_patch_invalido_da_422_em_portugues_sem_gravar(client, semeado, corpo, trecho):
    resp = client.patch("/api/settings", json=corpo)
    assert resp.status_code == 422, resp.text
    assert trecho in resp.json()["detail"]
    assert get_setting(semeado, "score_weights")["growth"] == 20  # nada mudou


def test_patch_com_um_erro_nao_grava_os_itens_validos(client, semeado):
    resp = client.patch(
        "/api/settings", json={"score_weights.growth": 5, "score_weights.longevity": "x"}
    )
    assert resp.status_code == 422
    assert get_setting(semeado, "score_weights")["growth"] == 20


def test_patch_nao_deixa_zerar_todos_os_pesos(client, semeado):
    zeros = {f"score_weights.{k}": 0 for k in ("longevity", "variations", "growth", "replication")}
    resp = client.patch("/api/settings", json=zeros)
    assert resp.status_code == 422 and "maior que zero" in resp.json()["detail"]
    assert get_setting(semeado, "score_weights")["longevity"] == 30
    ok = client.patch("/api/settings", json={**zeros, "score_weights.variations": 1})
    assert ok.status_code == 200


def test_patch_cria_a_chave_se_o_banco_nao_foi_semeado(client, db_session):
    resp = client.patch("/api/settings", json={"auto_pages_limit": 80})
    assert resp.status_code == 200, resp.text
    assert get_setting(db_session, "auto_pages_limit") == 80


def test_reset_de_chaves_especificas_e_de_tudo(client, semeado):
    client.patch(
        "/api/settings",
        json={"score_weights.growth": 1, "score_weights.longevity": 2, "auto_pages_limit": 7,
              "collect_window": ""},
    )
    assert itens(client)["collect_window"]["value"] == ""  # vazio libera o dia todo

    r = client.post("/api/settings/reset", json={"keys": ["score_weights.growth"]})
    assert r.status_code == 200, r.text
    todos = {i["key"]: i for i in r.json()["items"]}
    assert todos["score_weights.growth"]["value"] == 20
    assert todos["score_weights.longevity"]["value"] == 2  # não pedida: continua
    assert todos["auto_pages_limit"]["value"] == 7

    r = client.post("/api/settings/reset", json={"keys": ["score_weights"]})  # chave raiz
    assert {i["key"]: i["value"] for i in r.json()["items"]}["score_weights.longevity"] == 30

    r = client.post("/api/settings/reset")  # sem corpo: tudo
    assert r.status_code == 200
    todos = {i["key"]: i for i in r.json()["items"]}
    assert all(i["value"] == i["default"] for i in todos.values())
    assert todos["collect_window"]["value"] == "08:00-23:00"


def test_reset_com_chave_desconhecida_da_422(client, semeado):
    r = client.post("/api/settings/reset", json={"keys": ["xyz"]})
    assert r.status_code == 422 and "Configuração desconhecida: xyz." in r.json()["detail"]


def test_reset_nao_apaga_chaves_internas(client, semeado):
    from adspy.jobs.scheduler import set_setting

    set_setting(semeado, "collect_paused_until", "2026-10-05T10:00:00+00:00")
    semeado.commit()
    client.post("/api/settings/reset")
    assert get_setting(semeado, "collect_paused_until") == "2026-10-05T10:00:00+00:00"


def test_rescore_enfileira_uma_vez_so(client, db_session):
    r1 = client.post("/api/settings/rescore")
    assert r1.status_code == 200, r1.text
    assert r1.json()["queued"] is True
    job = db_session.get(Job, r1.json()["job_id"])
    assert (job.queue, job.kind, job.payload) == ("compute", "score_creatives", {"all": True})
    assert job.dedupe_key == "score:all" and job.status == "pending"

    r2 = client.post("/api/settings/rescore").json()
    assert r2 == {"queued": False, "job_id": job.id}
    assert len(db_session.execute(select(Job).where(Job.kind == "score_creatives")).all()) == 1


def test_meta_tem_chaves_unicas_e_limites_coerentes():
    assert len(META_BY_KEY) == len(SETTINGS_META)
    for m in SETTINGS_META:
        if m.min is not None and m.max is not None:
            assert m.min <= m.max, m.key


# ------------------------------------------------------------------ grupo "Operação"


def test_grupo_operacao_traz_os_padroes(client, semeado):
    todos = itens(client)
    esperado = {
        "digest_time": "08:00", "backup_time": "03:30", "backup_keep": 14,
        "cleanup_done_days": 30, "cleanup_failed_days": 90,
    }
    for chave, valor in esperado.items():
        assert todos[chave]["group"] == "operacao" and todos[chave]["value"] == valor, chave


def test_patch_de_horario_normaliza_e_valida(client, semeado):
    r = client.patch("/api/settings", json={"digest_time": "7:05", "backup_keep": 7})
    assert r.status_code == 200, r.text
    todos = {i["key"]: i for i in r.json()["items"]}
    assert todos["digest_time"]["value"] == "07:05" and todos["backup_keep"]["value"] == 7
    for ruim in ("25:00", "08:75", "oito horas", ""):
        r = client.patch("/api/settings", json={"digest_time": ruim})
        assert r.status_code == 422, ruim
        assert "HH:MM" in r.json()["detail"]
    # só o backup aceita vazio: desliga o backup automático
    r = client.patch("/api/settings", json={"backup_time": ""})
    assert r.status_code == 200, r.text
    assert {i["key"]: i for i in r.json()["items"]}["backup_time"]["value"] == ""
    assert client.patch("/api/settings", json={"backup_time": "oito"}).status_code == 422
    assert client.patch("/api/settings", json={"backup_keep": 0}).status_code == 422


# ------------------------------------------------------------------ plano v4: precificação e score


def test_grupos_novos_trazem_os_padroes(client, semeado):
    todos = itens(client)
    lucro = todos["pricing_defaults.min_profit_brl"]
    assert lucro["group"] == "precificacao" and lucro["value"] == 30
    assert lucro["label"] == "Lucro mínimo por venda (R$)" and lucro["unit"] == "R$"
    assert todos["fx_rates.USD"]["value"] == 5.40
    assert "fx_rates.BRL" not in todos and "fx_rates.updated_at" not in todos
    assert todos["opportunity_weights.br_fit"]["group"] == "oportunidade"
    assert todos["opportunity_thresholds.min_confidence"]["value"] == 0.45
    cats = todos["priority_categories"]
    assert cats["type"] == "list" and cats["value"] == [
        "desempenho_masculino", "calvicie", "emagrecimento",
    ]


def test_patch_de_precificacao_aceita_centavos_e_carimba_o_cambio(client, semeado, db_session):
    resp = client.patch(
        "/api/settings", json={"pricing_defaults.gateway_pct": 3.99, "fx_rates.USD": 5.12}
    )
    assert resp.status_code == 200, resp.text
    todos = {i["key"]: i for i in resp.json()["items"]}
    assert todos["pricing_defaults.gateway_pct"]["value"] == 3.99
    cambio = get_setting(db_session, "fx_rates")
    assert cambio["USD"] == 5.12 and cambio["EUR"] == 5.90 and cambio["updated_at"]


def test_lista_de_categorias_normaliza_e_valida(client, semeado):
    resp = client.patch(
        "/api/settings", json={"priority_categories": " Calvicie, emagrecimento ,calvicie,"}
    )
    assert resp.status_code == 200, resp.text
    assert itens(client)["priority_categories"]["value"] == ["calvicie", "emagrecimento"]
    ruim = client.patch("/api/settings", json={"priority_categories": ["calvície"]})
    assert ruim.status_code == 422 and "sem acento" in ruim.json()["detail"]


def test_patch_nao_deixa_zerar_todos_os_pesos_do_opportunity_score(client, semeado):
    zera = {f"opportunity_weights.{k}": 0 for k in SETTINGS_DEFAULTS_STATIC["opportunity_weights"]}
    resp = client.patch("/api/settings", json=zera)
    assert resp.status_code == 422 and "Opportunity Score" in resp.json()["detail"]


def test_nichos_sensiveis_paises_normalizam_e_validam(client, semeado):
    resp = client.patch("/api/settings", json={"sensitive_countries": " br, us ,BR,mx"})
    assert resp.status_code == 200, resp.text
    assert itens(client)["sensitive_countries"]["value"] == ["BR", "US", "MX"]
    ruim = client.patch("/api/settings", json={"sensitive_countries": ["BR", "XX"]})
    assert ruim.status_code == 422 and "XX" in ruim.json()["detail"]
    vazio = client.patch("/api/settings", json={"sensitive_countries": []})
    assert vazio.status_code == 422 and "pelo menos um país" in vazio.json()["detail"]
    piso = client.patch(
        "/api/settings", json={"sensitive_collect.floor_by_niche_countries": ["zz"]}
    )
    assert piso.status_code == 422


def test_nichos_sensiveis_regras_entre_itens(client, semeado):
    padrao = SETTINGS_DEFAULTS_STATIC["sensitive_classify"]
    alto = min(1.0, padrao["min_score"] + 0.1)
    resp = client.patch("/api/settings", json={"sensitive_classify.ai_low": alto})
    assert resp.status_code == 422 and "menor ou igual" in resp.json()["detail"]
    # mudando as duas juntas, a regra vale para o valor final
    ok = client.patch(
        "/api/settings",
        json={"sensitive_classify.min_score": 0.8, "sensitive_classify.ai_low": 0.5},
    )
    assert ok.status_code == 200, ok.text
    faixa = client.patch(
        "/api/settings",
        json={"sensitive_classify.ocr_band.0": 0.9, "sensitive_classify.ocr_band.1": 0.2},
    )
    assert faixa.status_code == 422 and "OCR" in faixa.json()["detail"]
    zera = {
        f"sensitive_collect.market_weights.{k}": 0
        for k in SETTINGS_DEFAULTS_STATIC["sensitive_collect"]["market_weights"]
    }
    resp = client.patch("/api/settings", json=zera)
    assert resp.status_code == 422 and "fatia" in resp.json()["detail"]
