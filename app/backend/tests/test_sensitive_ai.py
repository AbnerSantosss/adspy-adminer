"""IA dos nichos sensíveis (`adspy.modeling.sensitive_ai`), bloqueio "não modelar"
(`adspy.modeling.compliance`) e rotas do roteiro em conformidade. Plano v5, N3.

A IA é sempre falsa: nenhum teste usa internet nem gasta.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from adspy.jobs import handlers, queue, worker
from adspy.jobs.scheduler import set_setting
from adspy.modeling import llm
from adspy.modeling import opportunity_ai as oai
from adspy.modeling import sensitive_ai as sai
from adspy.modeling.brief import generate_brief
from adspy.modeling.compliance import (
    GRAVE_FLAGS,
    ModelingBlocked,
    block_info,
    block_reasons,
    ensure_can_model,
)
from adspy.models import AiResult, Creative, CreativeAnalysis, CreativeSensitive, Job, Page

CHAVE = "sk-chave-de-teste-0000"
AGORA = datetime(2026, 10, 23, 15, 0, tzinfo=UTC)


class FakeClient:
    """Imita `openai.OpenAI`; `respostas` são dicts (viram JSON) ou exceções (são levantadas)."""

    def __init__(self, respostas, prompt_tokens=1800, completion_tokens=120):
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


@pytest.fixture
def catalogo():
    """Um nicho do catálogo da semente que tem subnicho (a semente é do N1 e pode crescer)."""
    nicho, subs = next((n, k) for n, k in sai._seed_catalog() if k)
    return nicho, subs[0]


def _ligar(db, **extra):
    set_setting(db, sai.SETTING, {"ai_enabled": True, **extra})
    db.flush()


def _criativo(db, chave="c1", **kw) -> Creative:
    page = db.scalar(select(Page).where(Page.page_id == "pg")) or Page(page_id="pg", name="Loja")
    db.add(page)
    db.flush()
    kw.setdefault("body_text", "Descubra o chá que a sua avó tomava todas as manhãs em casa")
    c = Creative(creative_key=chave, page_id=page.id, destination="site", display_format="video",
                 score=50, **kw)
    db.add(c)
    db.flush()
    return c


def _sensivel(db, c: Creative, **kw) -> CreativeSensitive:
    kw.setdefault("status", "duvidoso")
    kw.setdefault("method", "regra")
    linha = CreativeSensitive(creative_id=c.id, **kw)
    db.add(linha)
    db.flush()
    return linha


def _resposta(nicho=None, sub=None, sensivel=True, bandeiras=(), confianca=0.8):
    return {
        "sensivel": sensivel, "nicho": nicho, "subnicho": sub, "bandeiras": list(bandeiras),
        "motivo": "Fala de perda de peso e de um chá para o inchaço", "confianca": confianca,
    }


def _resultados(db, task=sai.TASK_CLASSIFY) -> list[AiResult]:
    return list(db.scalars(select(AiResult).where(AiResult.task == task).order_by(AiResult.id)))


# ------------------------------------------------------------------ validação


def test_valida_classificacao_so_aceita_o_catalogo(catalogo):
    nicho, sub = catalogo
    cat = sai.niche_catalog()
    saida = sai.validate_classification(
        {"sensivel": "sim", "nicho": nicho.upper(), "subnicho": sub,
         "bandeiras": ["celebridade", "inventada", "glp1", "celebridade"], "confianca": 150},
        cat,
    )
    assert saida["sensivel"] is True and saida["nicho"] == nicho and saida["subnicho"] == sub
    assert saida["bandeiras"] == ["celebridade", "glp1"] and saida["confianca"] == 1.0

    fora = sai.validate_classification(
        {"sensivel": True, "nicho": "astrologia", "subnicho": sub, "bandeiras": "antes_depois"},
        cat,
    )
    assert fora["nicho"] is None and fora["subnicho"] is None
    assert fora["bandeiras"] == ["antes_depois"]
    # subnicho de outro nicho é descartado
    outro = next(n for n in cat if n != nicho)
    assert sai.validate_classification(
        {"sensivel": True, "nicho": outro, "subnicho": sub}, cat
    )["subnicho"] is None
    assert sai.validate_classification({"nicho": nicho}, cat) is None
    assert sai.validate_classification(["sensivel"], cat) is None


def test_pedido_de_classificacao_tem_catalogo_e_nao_tem_a_nota_da_regra(db_session):
    c = _criativo(db_session, title="Chá seca barriga", countries=["BR"], language="PT")
    _sensivel(db_session, c, score=0.42, ocr_text="SÓ HOJE 50% OFF")
    insumo = sai.classify_input(db_session, c)
    assert insumo["texto_da_imagem"] == "SÓ HOJE 50% OFF"
    assert insumo["anuncio"]["idioma"] == "pt" and insumo["anuncio"]["paises"] == ["BR"]
    sistema, usuario = sai.build_classify_messages(insumo)
    assert "emagrecimento:" in sistema["content"] and "celebridade" in sistema["content"]
    assert "Chá seca barriga" in usuario["content"] and "0.42" not in usuario["content"]


# ------------------------------------------------------------------ classificação


def test_duvidoso_vira_sensivel_com_o_nicho_da_ia(db_session, catalogo):
    nicho, sub = catalogo
    _ligar(db_session)
    c = _criativo(db_session)
    regra = {"field": "body", "term": "cha", "kind": "medio", "weight": 0.3}
    _sensivel(db_session, c, matched=[regra], risk_flags=["selo_orgao"], reg_risk="medio")
    cli = FakeClient([_resposta(nicho, sub, bandeiras=["antes_depois", "xpto"])])

    r = sai.classify_creative(db_session, c.id, client=cli, now=AGORA)
    assert r["code"] == "ok" and r["cost_usd"] > 0
    linha = db_session.get(CreativeSensitive, c.id)
    assert (linha.status, linha.method, linha.primary_niche, linha.primary_subniche) == (
        "sensivel", "ia", nicho, sub
    )
    assert linha.niches == [nicho] and linha.subniches == [sub]
    assert linha.risk_flags == ["selo_orgao", "antes_depois"]
    assert linha.do_not_model is False and linha.reg_risk == "medio"
    assert linha.matched[0] == regra
    ia = linha.matched[-1]
    assert ia["field"] == "ia" and ia["flags"] == ["antes_depois"] and ia["ai_result_id"] == r["id"]
    assert ia["prompt_version"] == sai.PROMPT_VERSION[sai.TASK_CLASSIFY]
    (res,) = _resultados(db_session)
    assert res.status == "ok" and res.subject_type == "creative" and res.subject_id == c.id
    assert res.cost_usd > 0 and res.provider == "deepseek"
    assert len(cli.chamadas) == 1


def test_bandeira_grave_liga_nao_modelar_e_risco_alto(db_session, catalogo):
    nicho, _ = catalogo
    _ligar(db_session)
    c = _criativo(db_session)
    _sensivel(db_session, c)
    cli = FakeClient([_resposta(nicho, bandeiras=["celebridade", "antes_depois"])])
    assert sai.classify_creative(db_session, c.id, client=cli, now=AGORA)["code"] == "ok"
    linha = db_session.get(CreativeSensitive, c.id)
    assert linha.do_not_model is True and linha.reg_risk == "alto"
    assert block_reasons(db_session, c.id) == ["uso de pessoa pública"]


def test_nao_sensivel_vira_fora_sem_nicho(db_session):
    _ligar(db_session)
    c = _criativo(db_session, body_text="Ração light para cachorro")
    _sensivel(db_session, c, niches=["emagrecimento"], primary_niche="emagrecimento")
    cli = FakeClient([_resposta(sensivel=False)])
    assert sai.classify_creative(db_session, c.id, client=cli, now=AGORA)["code"] == "ok"
    linha = db_session.get(CreativeSensitive, c.id)
    assert linha.status == "fora" and linha.niches == [] and linha.primary_niche is None


def test_sensivel_sem_nicho_do_catalogo_mantem_o_da_regra_ou_fica_duvidoso(db_session):
    _ligar(db_session)
    a = _criativo(db_session, "a")
    _sensivel(db_session, a, niches=["calvicie"], primary_niche="calvicie")
    b = _criativo(db_session, "b", body_text="Outro texto qualquer de anúncio")
    _sensivel(db_session, b)
    cli = FakeClient([_resposta("astrologia"), _resposta("astrologia")])
    sai.classify_creative(db_session, a.id, client=cli, now=AGORA)
    sai.classify_creative(db_session, b.id, client=cli, now=AGORA)
    la, lb = db_session.get(CreativeSensitive, a.id), db_session.get(CreativeSensitive, b.id)
    assert (la.status, la.niches, la.primary_niche) == ("sensivel", ["calvicie"], "calvicie")
    assert lb.status == "duvidoso" and lb.primary_niche is None


def test_mesma_pergunta_nao_paga_duas_vezes(db_session, catalogo):
    nicho, _ = catalogo
    _ligar(db_session)
    c = _criativo(db_session)
    _sensivel(db_session, c)
    cli = FakeClient([_resposta(nicho), _resposta(nicho)])
    primeiro = sai.classify_creative(db_session, c.id, client=cli, now=AGORA)
    # a regra reclassificou e apagou a decisão: o cache reaplica sem chamar a IA
    linha = db_session.get(CreativeSensitive, c.id)
    linha.status, linha.method, linha.niches = "duvidoso", "regra", []
    db_session.flush()
    r = sai.classify_creative(db_session, c.id, client=cli, now=AGORA)
    assert r == {"code": "cache", "id": primeiro["id"]} and len(cli.chamadas) == 1
    assert db_session.get(CreativeSensitive, c.id).status == "sensivel"
    # dado novo (texto da imagem) muda a pergunta
    linha.ocr_text = "PERCA PESO SEM DIETA"
    db_session.flush()
    assert sai.classify_creative(db_session, c.id, client=cli, now=AGORA)["code"] == "ok"
    assert len(cli.chamadas) == 2


def test_desligado_por_padrao_nao_chama_a_ia(db_session):
    c = _criativo(db_session)
    _sensivel(db_session, c)
    cli = FakeClient([])
    assert sai.classify_creative(db_session, c.id, client=cli, now=AGORA) == {"code": "desligado"}
    assert sai.ai_enabled(db_session) is False and cli.chamadas == []


def test_sem_chave_termina_sem_erro_e_continua_duvidoso(db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    _ligar(db_session)
    c = _criativo(db_session)
    _sensivel(db_session, c)
    cli = FakeClient([])
    assert sai.classify_creative(db_session, c.id, client=cli, now=AGORA) == {"code": "sem_ia"}
    assert cli.chamadas == [] and _resultados(db_session) == []
    assert db_session.get(CreativeSensitive, c.id).status == "duvidoso"


def test_teto_do_dia_e_do_mes(db_session, catalogo):
    nicho, _ = catalogo
    _ligar(db_session, ai_daily_max=1)
    c = _criativo(db_session)
    _sensivel(db_session, c)
    db_session.add(AiResult(subject_type="creative", subject_id=999, task=sai.TASK_CLASSIFY,
                            prompt_version="sensivel-v1", input_hash="h", status="ok",
                            cost_usd=Decimal("0"), created_at=AGORA))
    db_session.flush()
    cli = FakeClient([_resposta(nicho)])
    assert sai.classified_today(db_session, AGORA) == 1
    assert sai.classify_creative(db_session, c.id, client=cli, now=AGORA) == {
        "code": "teto_diario"
    }
    _ligar(db_session, ai_daily_max=10)
    db_session.add(AiResult(subject_type="product", subject_id=1, task="x", prompt_version="v",
                            input_hash="h2", cost_usd=Decimal("7"), created_at=AGORA))
    db_session.flush()
    assert sai.classify_creative(db_session, c.id, client=cli, now=AGORA) == {
        "code": "teto_mensal"
    }
    assert cli.chamadas == []


def test_marcado_pelo_usuario_nunca_muda(db_session, catalogo):
    nicho, _ = catalogo
    _ligar(db_session)
    c = _criativo(db_session)
    _sensivel(db_session, c, status="fora", method="manual", user_verdict="nao_sensivel")
    cli = FakeClient([])
    assert sai.classify_creative(db_session, c.id, client=cli, now=AGORA) == {"code": "manual"}
    sai.apply_classification(db_session, c.id, _resposta(nicho, bandeiras=["celebridade"]),
                             result_id=None)
    linha = db_session.get(CreativeSensitive, c.id)
    assert linha.status == "fora" and linha.method == "manual" and linha.do_not_model is False


def test_resposta_sem_o_campo_essencial_registra_custo_e_nao_muda(db_session):
    _ligar(db_session)
    c = _criativo(db_session)
    _sensivel(db_session, c)
    r = sai.classify_creative(db_session, c.id, client=FakeClient([{"nicho": "x"}]), now=AGORA)
    assert r["code"] == "invalida" and r["cost_usd"] > 0
    (res,) = _resultados(db_session)
    assert res.status == "erro" and res.cost_usd > 0 and "sensivel" in res.error
    assert db_session.get(CreativeSensitive, c.id).status == "duvidoso"


def test_chave_recusada_grava_erro_sem_a_chave(db_session):
    _ligar(db_session)
    c = _criativo(db_session)
    _sensivel(db_session, c)
    cli = FakeClient([ErroHTTP(401, f"invalid key {CHAVE}")])
    with pytest.raises(llm.LLMError):
        sai.classify_creative(db_session, c.id, client=cli, now=AGORA)
    (res,) = _resultados(db_session)
    assert res.status == "erro" and CHAVE not in (res.error or "")


def test_fila_classifica_e_ia_desligada_nao_vira_falha(db_session, fila, monkeypatch, catalogo):
    nicho, _ = catalogo
    _ligar(db_session)
    a, b = _criativo(db_session, "a"), _criativo(db_session, "b", body_text="Outro anúncio")
    _sensivel(db_session, a)
    _sensivel(db_session, b)
    ja = sai.enqueue_classify(db_session, a.id)
    assert sai.enqueue_classify(db_session, a.id) is None  # já na fila
    db_session.commit()
    assert (ja.queue, ja.kind, ja.payload) == ("analyze", sai.CLASSIFY_KIND, {"creative_id": a.id})

    llm.set_client_factory(lambda: FakeClient([_resposta(nicho)]))
    assert worker.process_one(["analyze"]) is True
    db_session.expire_all()
    assert db_session.get(Job, ja.id).status == "done"
    assert db_session.get(CreativeSensitive, a.id).status == "sensivel"

    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    jb = sai.enqueue_classify(db_session, b.id)
    db_session.commit()
    assert worker.process_one(["analyze"]) is True
    db_session.expire_all()
    assert db_session.get(Job, jb.id).status == "done"  # sem chave não é erro
    assert db_session.get(CreativeSensitive, b.id).status == "duvidoso"


def test_chave_recusada_na_fila_falha_sem_repetir(db_session, fila):
    _ligar(db_session)
    c = _criativo(db_session)
    _sensivel(db_session, c)
    job = sai.enqueue_classify(db_session, c.id)
    db_session.commit()
    llm.set_client_factory(lambda: FakeClient([ErroHTTP(401, f"invalid key {CHAVE}")]))
    worker.process_one(["analyze"])
    db_session.expire_all()
    job = db_session.get(Job, job.id)
    assert job.status == "failed" and CHAVE not in job.last_error
    assert worker.process_one(["analyze"]) is False


# ------------------------------------------------------------------ "não modelar"


def test_bandeiras_graves_batem_com_o_lexico():
    risk = pytest.importorskip("adspy.lexicon.risk")
    assert set(GRAVE_FLAGS) == set(risk.DO_NOT_MODEL)


def test_livre_quando_nao_ha_marca(db_session):
    c = _criativo(db_session)
    assert block_info(db_session, c.id) is None
    _sensivel(db_session, c, status="sensivel", risk_flags=["antes_depois"])
    assert block_info(db_session, c.id) is None
    ensure_can_model(db_session, c.id)
    linha = db_session.get(CreativeSensitive, c.id)
    linha.do_not_model = True  # marcado sem bandeira grave conhecida: motivo genérico
    db_session.flush()
    assert block_info(db_session, c.id) == {
        "blocked": "do_not_model", "reasons": ['marcado como "não modelar"']
    }


def _bloqueado(db) -> Creative:
    c = _criativo(db)
    _sensivel(db, c, status="sensivel", do_not_model=True,
              risk_flags=["antes_depois", "celebridade", "promessa_cura"])
    db.add(CreativeAnalysis(creative_id=c.id, transcript="fala", language="pt", cost_usd=0,
                            anatomy={"hook": "Pergunta", "promise": "Promessa"}))
    db.flush()
    return c


def test_traducao_de_criativo_bloqueado_nao_chama_a_ia(db_session):
    c = _bloqueado(db_session)
    cli = FakeClient([])
    with pytest.raises(ModelingBlocked) as exc:
        oai.run_task(db_session, "creative", c.id, oai.TASK_TRANSLATE, client=cli)
    assert exc.value.reasons == ["promessa de cura", "uso de pessoa pública"]
    assert "roteiro em conformidade" in str(exc.value)
    assert cli.chamadas == [] and _resultados(db_session, oai.TASK_TRANSLATE) == []


def test_roteiro_modelado_de_criativo_bloqueado_nao_chama_a_ia(db_session):
    c = _bloqueado(db_session)
    cli = FakeClient([])
    with pytest.raises(ModelingBlocked):
        generate_brief(db_session, c.id, {"name": "Meu chá"}, client=cli)
    assert cli.chamadas == []


def test_rotas_de_traducao_e_brief_devolvem_409_com_o_motivo(client, db_session):
    c = _bloqueado(db_session)
    db_session.commit()
    r = client.post(f"/api/creatives/{c.id}/ai/translate-adapt")
    assert r.status_code == 409
    corpo = r.json()
    assert corpo["blocked"] == "do_not_model"
    assert corpo["reasons"] == ["promessa de cura", "uso de pessoa pública"]
    assert "não pode ser copiado" in corpo["detail"]
    r = client.post(f"/api/creatives/{c.id}/brief", json={"my_product": {"name": "Meu chá"}})
    assert r.status_code == 409 and r.json()["blocked"] == "do_not_model"
    assert list(db_session.scalars(select(Job))) == []


def test_fila_de_traducao_bloqueada_termina_sem_repetir(db_session, fila):
    c = _bloqueado(db_session)
    # tarefa que entrou na fila antes de o criativo ser marcado
    job = queue.enqueue(
        db_session, oai.QUEUE_AI, oai.AI_TASK_KIND,
        {"subject_type": "creative", "subject_id": c.id, "task": oai.TASK_TRANSLATE},
        dedupe_key=oai.dedupe_key("creative", c.id, oai.TASK_TRANSLATE),
    )
    db_session.commit()
    cli = FakeClient([])
    llm.set_client_factory(lambda: cli)
    assert worker.process_one(["analyze"]) is True
    db_session.expire_all()
    assert db_session.get(Job, job.id).status == "done" and cli.chamadas == []


# ------------------------------------------------------------------ roteiro em conformidade

ROTEIRO = {
    "titulo": "Rotina leve da manhã",
    "angulo": "Bem-estar e rotina, sem promessa",
    "gancho": "Sua manhã pode começar mais leve",
    "cenas": [
        {"tempo": "0-3s", "visual": "Mesa com xícara", "fala": "Sua manhã pode começar mais leve",
         "texto_tela": "Rotina leve"},
        {"tempo": "3-10s", "visual": "Pessoa caminhando", "fala": "Um hábito simples para o dia",
         "texto_tela": "Hábito simples"},
    ],
    "texto_anuncio": "Um chá para fazer parte da sua rotina de bem-estar.",
    "titulo_anuncio": "Chá da manhã",
    "cta": "Saiba mais",
    "publico": "Adultos de 30 a 55 anos",
    "cuidados": ["Sem promessa de cura nem prazo de resultado"],
}


def test_prompt_de_conformidade_tem_as_regras_e_nao_pede_disfarce(db_session):
    c = _bloqueado(db_session)
    sistema, usuario = sai.build_script_messages(sai.script_input(db_session, c))
    texto = sistema["content"]
    for trecho in ("Meta", "Anvisa", "CONAR", "Defesa do Consumidor", "18 anos", "cura",
                   "antes e depois", "celebridade", "Não copie", "grafia disfarçada"):
        assert trecho in texto, trecho
    dados = json.loads(usuario["content"].split("```json\n", 1)[1].rsplit("```", 1)[0])
    assert dados["classificacao"]["nao_modelar"] is True
    assert "celebridade" in dados["classificacao"]["bandeiras_de_risco"]


def test_roteiro_limpo_sai_conforme_com_aviso_e_publico_adulto(db_session):
    c = _bloqueado(db_session)
    cli = FakeClient([ROTEIRO])
    r = sai.run_compliant_script(db_session, c.id, client=cli, now=AGORA)
    assert r["cached"] is False and r["cost_usd"] > 0
    saida = db_session.get(AiResult, r["id"]).output
    assert saida["conforme"] is True and saida["alertas"] == []
    assert saida["publico"].startswith(sai.ADULT_AUDIENCE)
    assert saida["aviso_saude"] == sai.HEALTH_NOTICE
    assert saida["nao_modelar"] == ["promessa de cura", "uso de pessoa pública"]
    assert len(saida["cenas"]) == 2
    # de novo: guardado, sem pagar
    assert sai.run_compliant_script(db_session, c.id, client=cli)["cached"] is True
    assert len(cli.chamadas) == 1


def test_conferencia_do_roteiro_acha_os_problemas(db_session):
    c = _bloqueado(db_session)
    ruim = dict(ROTEIRO)
    ruim["gancho"] = "Cura a calvície em 7 dias, 100% eficaz e resultado garantido"
    ruim["texto_anuncio"] = (
        "Drauzio Varella recomenda: troque a finasterida. Você tem diabetes? Antes e depois. "
        "Descubra o chá que a sua avó tomava todas as manhãs em casa."
    )
    saida = sai.validate_script(ruim, sai.script_input(db_session, c))
    assert saida["conforme"] is False
    assert "garantido" not in saida["gancho"]  # a linguagem de garantia já sai suavizada
    for alerta in ("promessa de cura", "prazo de resultado", "garantia de resultado",
                   "antes e depois", "pergunta ou afirmação sobre condição pessoal de quem lê",
                   "nome de remédio (finasterida)", "pessoa pública (drauzio varella)",
                   "frase copiada do anúncio original"):
        assert alerta in saida["alertas"], alerta


def test_rotas_do_roteiro_em_conformidade(client, db_session, fila):
    c = _bloqueado(db_session)
    db_session.commit()
    assert client.post("/api/creatives/9999/compliant-script").status_code == 404
    assert client.get("/api/creatives/9999/compliant-script").status_code == 404

    r = client.post(f"/api/creatives/{c.id}/compliant-script")
    assert r.status_code == 200 and r.json()["status"] == "na_fila"
    job_id = r.json()["job_id"]
    job = db_session.get(Job, job_id)
    assert (job.queue, job.kind, job.payload) == (
        "analyze", sai.SCRIPT_KIND, {"creative_id": c.id}
    )
    assert client.post(f"/api/creatives/{c.id}/compliant-script").json() == {
        "job_id": job_id, "status": "ja_na_fila", "result_id": None
    }
    d = client.get(f"/api/creatives/{c.id}/compliant-script").json()
    assert d["enabled"] is True and d["items"] == [] and d["jobs"][0]["status"] == "pending"

    llm.set_client_factory(lambda: FakeClient([ROTEIRO]))
    assert worker.process_one(["analyze"]) is True
    db_session.expire_all()
    assert db_session.get(Job, job_id).status == "done"
    d = client.get(f"/api/creatives/{c.id}/compliant-script").json()
    (item,) = d["items"]
    assert item["task"] == "compliant_script" and item["current"] is True and d["jobs"] == []
    assert item["task_label"] == "Roteiro em conformidade" and item["output"]["conforme"] is True
    assert client.post(f"/api/creatives/{c.id}/compliant-script").json() == {
        "job_id": None, "status": "pronto", "result_id": item["id"]
    }
    assert client.post(f"/api/creatives/{c.id}/compliant-script",
                       json={"force": True}).json()["status"] == "na_fila"


def test_rota_do_roteiro_sem_chave_devolve_409(client, db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    c = _criativo(db_session)
    db_session.commit()
    r = client.post(f"/api/creatives/{c.id}/compliant-script")
    assert r.status_code == 409 and r.json()["ai_error"] == "desligada"
    assert list(db_session.scalars(select(Job))) == []
    d = client.get(f"/api/creatives/{c.id}/compliant-script")
    assert d.status_code == 200 and d.json()["enabled"] is False and CHAVE not in d.text
