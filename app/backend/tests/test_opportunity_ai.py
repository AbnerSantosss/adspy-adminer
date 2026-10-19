"""IA sobre oportunidades (`adspy.modeling.opportunity_ai`) e rotas `/api/.../ai/...`.

A IA é sempre falsa: nenhum teste usa internet nem gasta.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from adspy.jobs import handlers, worker
from adspy.jobs.scheduler import set_setting
from adspy.modeling import llm
from adspy.modeling import opportunity_ai as oai
from adspy.models import AiResult, Creative, CreativeAnalysis, Job, Page, Product

CHAVE = "sk-chave-de-teste-0000"


class FakeClient:
    """Imita `openai.OpenAI`; `respostas` são dicts (viram JSON) ou exceções (são levantadas)."""

    def __init__(self, respostas, prompt_tokens=1000, completion_tokens=500):
        self.respostas = list(respostas)
        self.chamadas: list[dict] = []
        self.usage = (prompt_tokens, completion_tokens)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.chamadas.append(kwargs)
        r = self.respostas.pop(0)
        if isinstance(r, BaseException):
            raise r
        texto = r if isinstance(r, str) else json.dumps(r)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=texto))],
            usage=SimpleNamespace(prompt_tokens=self.usage[0], completion_tokens=self.usage[1]),
        )


class ErroHTTP(Exception):
    def __init__(self, status_code: int, msg: str = "erro") -> None:
        super().__init__(msg)
        self.status_code = status_code


@pytest.fixture(autouse=True)
def _ia_ligada(monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", CHAVE)
    monkeypatch.setattr(llm.settings, "muapi_api_key", "")
    monkeypatch.setattr(llm.settings, "llm_provider", "deepseek")
    yield
    llm.set_client_factory(None)


@pytest.fixture
def fila(test_sessionmaker, monkeypatch):
    monkeypatch.setattr(worker, "SessionLocal", test_sessionmaker)
    handlers.load_all()


def _produto(db, chave="p1", **kw) -> Product:
    kw.setdefault("title", "Corretor de postura")
    kw.setdefault("price_brl", Decimal("149.90"))
    kw.setdefault("category", "saude")
    kw.setdefault("countries", ["US"])
    kw.setdefault("reg_risk", "baixo")
    p = Product(product_key=chave, domain=f"{chave}.com", **kw)
    db.add(p)
    db.flush()
    return p


def _criativo(db, produto: Product | None = None, chave="c1", score=50, **kw) -> Creative:
    page = db.scalar(select(Page).where(Page.page_id == "pg")) or Page(page_id="pg", name="Loja")
    db.add(page)
    db.flush()
    kw.setdefault("body_text", "Fix your posture in 7 days")
    c = Creative(
        creative_key=chave, page_id=page.id, destination="site", display_format="video",
        product_id=produto.id if produto else None, score=score, **kw,
    )
    db.add(c)
    db.flush()
    return c


VEREDITO = {
    "verdict": "modelar",
    "reasons": ["Muitos anúncios ativos há semanas"],
    "risks": ["Concorrência no Brasil"],
    "br_potential": "alto",
    "br_adaptation": "Trocar o preço para reais",
    "confidence": 0.8,
}


# ------------------------------------------------------------------ insumo e hash


def test_input_hash_estavel_e_muda_com_dados_e_versao(db_session, monkeypatch):
    p = _produto(db_session)
    _criativo(db_session, p)
    insumo = oai.build_input(db_session, "product", p.id, oai.TASK_VERDICT)
    h = oai.input_hash(oai.TASK_VERDICT, insumo)
    assert h == oai.input_hash(oai.TASK_VERDICT, oai.build_input(
        db_session, "product", p.id, oai.TASK_VERDICT))
    assert insumo["precificacao"]["recommended_price"] is not None  # calculado na hora
    assert insumo["criativo_principal"]["texto"].startswith("Fix your")

    p.title = "Outro nome"
    db_session.flush()
    h2 = oai.input_hash(oai.TASK_VERDICT, oai.build_input(
        db_session, "product", p.id, oai.TASK_VERDICT))
    assert h2 != h
    monkeypatch.setitem(oai.PROMPT_VERSION, oai.TASK_VERDICT, "veredito-v99")
    assert oai.input_hash(oai.TASK_VERDICT, oai.build_input(
        db_session, "product", p.id, oai.TASK_VERDICT)) != h2


def test_criativo_principal_e_o_de_maior_nota(db_session):
    p = _produto(db_session)
    _criativo(db_session, p, "c1", score=10, body_text="fraco")
    forte = _criativo(db_session, p, "c2", score=90, body_text="forte")
    db_session.add(CreativeAnalysis(creative_id=forte.id, transcript="fala do vídeo",
                                    language="en", cost_usd=0))
    db_session.flush()
    insumo = oai.build_input(db_session, "product", p.id, oai.TASK_SUMMARY)
    principal = insumo["criativo_principal"]
    assert principal["id"] == forte.id and principal["transcricao"] == "fala do vídeo"
    assert principal["idioma"] == "en"


def test_tarefa_errada_para_o_assunto(db_session):
    p = _produto(db_session)
    with pytest.raises(ValueError):
        oai.build_input(db_session, "product", p.id, oai.TASK_TRANSLATE)
    with pytest.raises(oai.SubjectNotFound):
        oai.build_input(db_session, "product", 9999, oai.TASK_VERDICT)


# ------------------------------------------------------------------ execução e cache


def test_veredito_grava_e_segunda_vez_usa_o_cache(db_session):
    p = _produto(db_session)
    cli = FakeClient([VEREDITO])
    r1 = oai.run_task(db_session, "product", p.id, oai.TASK_VERDICT, client=cli)
    r2 = oai.run_task(db_session, "product", p.id, "opportunity-verdict", client=cli)
    assert r1["cached"] is False and r2 == {"id": r1["id"], "cached": True, "cost_usd": 0.0}
    assert len(cli.chamadas) == 1
    linha = db_session.get(AiResult, r1["id"])
    assert linha.status == "ok" and linha.provider == "deepseek"
    assert linha.prompt_version == oai.PROMPT_VERSION[oai.TASK_VERDICT]
    assert linha.output["verdict"] == "modelar"
    assert linha.output["label"] == "Recomendado para modelar"
    assert float(linha.cost_usd) > 0
    assert cli.chamadas[0]["response_format"] == {"type": "json_object"}


def test_force_refaz_e_soma_o_custo(db_session):
    p = _produto(db_session)
    cli = FakeClient([VEREDITO, {**VEREDITO, "verdict": "descartar"}])
    r1 = oai.run_task(db_session, "product", p.id, oai.TASK_VERDICT, client=cli)
    custo1 = float(db_session.get(AiResult, r1["id"]).cost_usd)
    r2 = oai.run_task(db_session, "product", p.id, oai.TASK_VERDICT, client=cli, force=True)
    assert r2["id"] == r1["id"] and len(cli.chamadas) == 2
    linha = db_session.get(AiResult, r1["id"])
    assert linha.output["label"] == "Não recomendado"
    assert float(linha.cost_usd) == pytest.approx(custo1 * 2)


def test_erro_da_ia_grava_erro_mas_nao_apaga_resultado_bom(db_session):
    p = _produto(db_session)
    cli = FakeClient([ErroHTTP(500, "falhou"), VEREDITO, ErroHTTP(500, "de novo")])
    with pytest.raises(llm.LLMError):
        oai.run_task(db_session, "product", p.id, oai.TASK_VERDICT, client=cli)
    (linha,) = db_session.scalars(select(AiResult)).all()
    assert linha.status == "erro" and "HTTP 500" in linha.error and linha.output is None

    oai.run_task(db_session, "product", p.id, oai.TASK_VERDICT, client=cli)
    assert linha.status == "ok" and linha.error is None

    with pytest.raises(llm.LLMError):
        oai.run_task(db_session, "product", p.id, oai.TASK_VERDICT, client=cli, force=True)
    assert linha.status == "ok" and linha.output["verdict"] == "modelar"


def test_teto_atingido_nao_chama_a_ia(db_session):
    p = _produto(db_session)
    db_session.add(AiResult(subject_type="product", subject_id=999, task="x",
                            prompt_version="v", input_hash="h", cost_usd=Decimal("6")))
    db_session.flush()
    cli = FakeClient([VEREDITO])
    with pytest.raises(llm.LLMBudgetError):
        oai.run_task(db_session, "product", p.id, oai.TASK_VERDICT, client=cli)
    assert cli.chamadas == []


def test_teto_soma_resultados_de_ia_do_mes(db_session):
    antes = llm.monthly_spent_usd(db_session)
    db_session.add(AiResult(subject_type="product", subject_id=1, task="x",
                            prompt_version="v", input_hash="h", cost_usd=Decimal("1.25")))
    db_session.add(AiResult(subject_type="product", subject_id=1, task="x",
                            prompt_version="v", input_hash="velho", cost_usd=Decimal("9"),
                            created_at=datetime(2020, 1, 1, tzinfo=UTC)))
    db_session.flush()
    assert llm.monthly_spent_usd(db_session) == pytest.approx(antes + 1.25)


def test_ollama_custa_zero_e_roda_mesmo_com_teto_atingido(db_session):
    set_setting(db_session, llm.PROVIDER_SETTING, "ollama")
    db_session.add(AiResult(subject_type="product", subject_id=999, task="x",
                            prompt_version="v", input_hash="h", cost_usd=Decimal("50")))
    p = _produto(db_session)
    db_session.flush()
    llm.refresh_db_key(db_session)
    llm.check_available(db_session, task=oai.TASK_VERDICT)  # local: o teto não vale
    r = oai.run_task(db_session, "product", p.id, oai.TASK_VERDICT, client=FakeClient([VEREDITO]))
    linha = db_session.get(AiResult, r["id"])
    assert linha.provider == "ollama" and float(linha.cost_usd) == 0


def test_roteamento_manda_a_tarefa_para_outro_fornecedor(db_session):
    set_setting(db_session, llm.ROUTING_SETTING, {oai.TASK_SUMMARY: "ollama"})
    p = _produto(db_session)
    db_session.flush()
    llm.refresh_db_key(db_session)
    assert llm.route_for(oai.TASK_SUMMARY) == "ollama"
    assert llm.route_for(oai.TASK_VERDICT) == "deepseek"
    r = oai.run_task(db_session, "product", p.id, oai.TASK_SUMMARY,
                     client=FakeClient([{"potencial": "alto"}]))
    assert db_session.get(AiResult, r["id"]).provider == "ollama"


# ------------------------------------------------------------------ validação da saída


def test_veredito_invalido_vira_validar_e_confianca_em_porcentagem():
    insumo = {"oportunidade": {"risco_regulatorio": "baixo"}}
    r = oai.validate_output(oai.TASK_VERDICT, {"verdict": "talvez", "confidence": 85,
                                               "br_potential": "Médio"}, insumo)
    assert r["verdict"] == "validar" and r["label"] == "Interessante, mas exige validação"
    assert r["confidence"] == 0.85 and r["br_potential"] == "medio"
    assert oai.validate_output(oai.TASK_VERDICT, {"confidence": -3}, insumo)["confidence"] == 0
    vazio = oai.validate_output(oai.TASK_VERDICT, "lixo", insumo)
    assert set(vazio) == {"verdict", "label", "reasons", "risks", "br_potential",
                          "br_adaptation", "confidence"}


def test_risco_regulatorio_alto_nunca_recomenda_modelar():
    insumo = {"oportunidade": {"risco_regulatorio": "alto"}}
    r = oai.validate_output(oai.TASK_VERDICT, VEREDITO, insumo)
    assert r["verdict"] == "validar" and r["risks"][0] == oai.REG_RISK_ALERT
    descarte = oai.validate_output(oai.TASK_VERDICT, {**VEREDITO, "verdict": "descartar"},
                                   insumo)
    assert descarte["verdict"] == "descartar"
    resumo = oai.validate_output(oai.TASK_SUMMARY, {"veredito": "modelar"}, insumo)
    assert resumo["veredito"] == "validar" and oai.REG_RISK_ALERT in resumo["riscos"]


def test_linguagem_de_garantia_e_suavizada():
    insumo = {"oportunidade": {}}
    r = oai.validate_output(oai.TASK_VERDICT, {
        "reasons": ["Lucro garantido no Brasil", "Vende com certeza", "100% certo"],
        "risks": ["Sem risco nenhum? Não: sem riscos é exagero"],
        "br_adaptation": "Certamente funciona, risco zero",
    }, insumo)
    texto = json.dumps(r, ensure_ascii=False).lower()
    for proibido in ("garantido", "com certeza", "sem risco", "100%", "certamente", "risco zero"):
        assert proibido not in texto, proibido
    assert r["reasons"][0] == "lucro possível no Brasil"


def test_resumo_copia_preco_e_cpa_da_conta_em_codigo(db_session):
    p = _produto(db_session)
    cli = FakeClient([{"potencial": "alto", "preco_recomendado_brl": 9999,
                       "cpa_maximo_brl": 5000, "veredito": "modelar", "texto": "Bom produto."}])
    r = oai.run_task(db_session, "product", p.id, oai.TASK_SUMMARY, client=cli)
    saida = db_session.get(AiResult, r["id"]).output
    pricing = oai.product_pricing(db_session, p)
    assert saida["preco_recomendado_brl"] == pricing["recommended_price"] != 9999
    assert saida["cpa_maximo_brl"] == pricing["cpa_max"] != 5000
    assert saida["veredito_label"] == "Recomendado para modelar"
    # o pedido leva a conta pronta para a IA
    assert str(pricing["recommended_price"]) in cli.chamadas[0]["messages"][1]["content"]


def test_resumo_usa_a_conta_gravada_no_produto(db_session):
    p = _produto(db_session, pricing={"recommended_price": 199.9, "cpa_max": 42.5})
    r = oai.validate_output(oai.TASK_SUMMARY, {}, oai.product_input(db_session, p))
    assert r["preco_recomendado_brl"] == 199.9 and r["cpa_maximo_brl"] == 42.5


def test_traducao_de_anuncio_em_ingles(db_session):
    c = _criativo(db_session, language="en", cta_text="Shop now")
    cli = FakeClient([{
        "idioma_original": "en", "transcricao_pt": "Corrija sua postura",
        "copy_pt": "Corrija sua postura em 7 dias", "gancho_pt": "Dor nas costas?",
        "cta_pt": "Compre agora", "adaptacao_cultural": "Preço em reais",
        "pode_modelar_br": "sim", "ajustes": ["parcelar"], "riscos_culturais": [],
    }])
    r = oai.run_task(db_session, "creative", c.id, "translate-adapt", client=cli)
    saida = db_session.get(AiResult, r["id"]).output
    assert saida["ja_em_portugues"] is False and saida["idioma_original"] == "en"
    assert saida["copy_pt"] == "Corrija sua postura em 7 dias"
    assert saida["pode_modelar_br"] is True and saida["ajustes"] == ["parcelar"]


def test_traducao_de_anuncio_ja_em_portugues_copia_o_original(db_session):
    c = _criativo(db_session, language="pt", body_text="Acabe com a dor nas costas",
                  cta_text="Saiba mais")
    db_session.add(CreativeAnalysis(creative_id=c.id, transcript="Você já tentou de tudo?",
                                    language="pt", cost_usd=0))
    db_session.flush()
    cli = FakeClient([{"transcricao_pt": "inventado", "copy_pt": "inventado",
                       "adaptacao_cultural": "Trocar o depoimento."}])
    r = oai.run_task(db_session, "creative", c.id, oai.TASK_TRANSLATE, client=cli)
    saida = db_session.get(AiResult, r["id"]).output
    assert saida["ja_em_portugues"] is True and saida["idioma_original"] == "pt"
    assert saida["transcricao_pt"] == "Você já tentou de tudo?"
    assert saida["copy_pt"] == "Acabe com a dor nas costas" and saida["cta_pt"] == "Saiba mais"
    assert saida["adaptacao_cultural"].startswith(oai.PT_NOTE)
    assert "Trocar o depoimento." in saida["adaptacao_cultural"]


# ------------------------------------------------------------------ rotas


def _jobs(db) -> list[Job]:
    return list(db.scalars(select(Job).where(Job.kind == oai.AI_TASK_KIND).order_by(Job.id)))


def test_rota_enfileira_sem_duplicar_e_aceita_hifen(client, db_session):
    p = _produto(db_session)
    db_session.commit()
    r1 = client.post(f"/api/products/{p.id}/ai/opportunity-verdict")
    assert r1.status_code == 200, r1.text
    assert r1.json()["status"] == "na_fila" and r1.json()["job_id"]
    r2 = client.post(f"/api/products/{p.id}/ai/opportunity_verdict", json={})
    assert r2.json() == {"job_id": r1.json()["job_id"], "status": "ja_na_fila",
                         "result_id": None}
    (job,) = _jobs(db_session)
    assert job.queue == "analyze" and job.max_attempts == oai.AI_TASK_MAX_ATTEMPTS
    assert job.dedupe_key == f"ai:product:{p.id}:opportunity_verdict"
    assert job.payload == {"subject_type": "product", "subject_id": p.id,
                           "task": "opportunity_verdict"}


def test_rota_404_tarefa_e_produto(client, db_session):
    p = _produto(db_session)
    db_session.commit()
    r = client.post(f"/api/products/{p.id}/ai/inventada")
    assert r.status_code == 404 and r.json()["detail"] == "Tarefa de IA desconhecida."
    assert client.post("/api/products/9999/ai/executive-summary").status_code == 404
    assert client.post("/api/creatives/9999/ai/translate-adapt").status_code == 404


def test_rota_409_sem_chave_traz_ai_error(client, db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    p = _produto(db_session)
    db_session.commit()
    r = client.post(f"/api/products/{p.id}/ai/executive-summary")
    assert r.status_code == 409
    assert r.json() == {"detail": llm.DISABLED_MESSAGE, "ai_error": "desligada"}
    assert _jobs(db_session) == []


def test_rota_409_interruptor_desligado(client, db_session):
    set_setting(db_session, llm.ENABLED_SETTING, False)
    p = _produto(db_session)
    db_session.commit()
    r = client.post(f"/api/products/{p.id}/ai/executive-summary")
    assert r.status_code == 409 and r.json()["ai_error"] == "desligada"
    assert "Ligue a IA" in r.json()["detail"]


def test_rota_409_teto_atingido(client, db_session):
    c = _criativo(db_session)
    db_session.add(AiResult(subject_type="product", subject_id=1, task="x",
                            prompt_version="v", input_hash="h", cost_usd=Decimal("7")))
    db_session.commit()
    r = client.post(f"/api/creatives/{c.id}/ai/translate-adapt")
    assert r.status_code == 409 and r.json()["ai_error"] == "teto"
    assert "Teto mensal" in r.json()["detail"]


def test_fila_roda_e_resultado_aparece_e_depois_fica_pronto(client, db_session, fila):
    p = _produto(db_session)
    db_session.commit()
    job_id = client.post(f"/api/products/{p.id}/ai/opportunity-verdict").json()["job_id"]
    d = client.get("/api/ai/results", params={"subject_type": "product",
                                               "subject_id": p.id}).json()
    assert d["items"] == [] and d["jobs"][0]["status"] == "pending" and d["enabled"] is True

    llm.set_client_factory(lambda: FakeClient([VEREDITO]))
    assert worker.process_one(["analyze"]) is True
    db_session.expire_all()
    assert db_session.get(Job, job_id).status == "done"

    d = client.get("/api/ai/results", params={"subject_type": "product", "subject_id": p.id,
                                               "task": "opportunity-verdict"}).json()
    (item,) = d["items"]
    assert item["status"] == "ok" and item["current"] is True and d["jobs"] == []
    assert item["output"]["label"] == "Recomendado para modelar"
    assert item["task_label"] == llm.TASKS["opportunity_verdict"]

    r = client.post(f"/api/products/{p.id}/ai/opportunity-verdict")
    assert r.json() == {"job_id": None, "status": "pronto", "result_id": item["id"]}
    # dados mudaram: o resultado antigo deixa de ser o atual
    db_session.get(Product, p.id).title = "Nome novo"
    db_session.commit()
    d = client.get("/api/ai/results", params={"subject_type": "product",
                                               "subject_id": p.id}).json()
    assert d["items"][0]["current"] is False
    assert client.post(f"/api/products/{p.id}/ai/opportunity-verdict").json()["status"] == (
        "na_fila"
    )


def test_force_na_rota_enfileira_mesmo_com_resultado(client, db_session):
    p = _produto(db_session)
    oai.run_task(db_session, "product", p.id, oai.TASK_VERDICT, client=FakeClient([VEREDITO]))
    db_session.commit()
    assert client.post(f"/api/products/{p.id}/ai/opportunity-verdict").json()["status"] == (
        "pronto"
    )
    r = client.post(f"/api/products/{p.id}/ai/opportunity-verdict", json={"force": True})
    assert r.json()["status"] == "na_fila"
    assert _jobs(db_session)[0].payload["force"] is True


def test_chave_recusada_na_fila_falha_sem_repetir_e_mostra_o_motivo(client, db_session, fila):
    c = _criativo(db_session)
    db_session.commit()
    job_id = client.post(f"/api/creatives/{c.id}/ai/translate-adapt").json()["job_id"]
    llm.set_client_factory(lambda: FakeClient([ErroHTTP(401, f"invalid key {CHAVE}")]))

    worker.process_one(["analyze"])
    db_session.expire_all()
    job = db_session.get(Job, job_id)
    assert job.status == "failed" and CHAVE not in job.last_error
    assert worker.process_one(["analyze"]) is False  # não voltou para a fila

    d = client.get("/api/ai/results", params={"subject_type": "creative",
                                               "subject_id": c.id})
    assert CHAVE not in d.text
    (item,) = d.json()["items"]
    assert item["status"] == "erro" and item["error"] == llm.AUTH_MESSAGE
    (trabalho,) = d.json()["jobs"]
    assert trabalho["status"] == "failed" and trabalho["last_error"] == llm.AUTH_MESSAGE


def test_results_valida_parametros(client, db_session):
    assert client.get("/api/ai/results", params={"subject_type": "x",
                                                 "subject_id": 1}).status_code == 422
    p = _produto(db_session)
    db_session.commit()
    r = client.get("/api/ai/results", params={"subject_type": "product", "subject_id": p.id,
                                              "task": "translate_adapt"})
    assert r.status_code == 404
    assert client.get("/api/ai/results", params={"subject_type": "product",
                                                 "subject_id": 999}).status_code == 404


def test_providers_sem_nenhuma_informacao_de_chave(client, db_session):
    client.put("/api/settings/ai-key", json={"key": "sk-outra-chave-da-tela-1234"})
    r = client.get("/api/ai/providers")
    assert r.status_code == 200
    d = r.json()
    assert d["active"] == "deepseek" and d["enabled"] is True
    assert [p["id"] for p in d["items"]] == ["deepseek", "muapi", "openai_compat", "ollama"]
    assert "sk-outra-chave-da-tela-1234" not in r.text and CHAVE not in r.text
    assert "1234" not in r.text and "masked" not in r.text and "source" not in r.text
    ollama = d["items"][3]
    assert ollama["local"] is True and ollama["paid"] is False and ollama["needs_key"] is False
    assert {t["id"] for t in d["tasks"]} == set(llm.TASKS)
