"""Camada de IA (`adspy.modeling.llm`): custo, JSON com nova tentativa, chave e teto (sem rede)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from adspy.jobs.scheduler import set_setting
from adspy.modeling import llm
from adspy.models import Creative, CreativeAnalysis, ModelingBrief, Page


class FakeClient:
    """Imita `openai.OpenAI`: `.chat.completions.create(...)` devolve as respostas em ordem."""

    def __init__(self, respostas, prompt_tokens=1000, completion_tokens=500):
        self.respostas = list(respostas)
        self.chamadas: list[dict] = []
        self.usage = (prompt_tokens, completion_tokens)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.chamadas.append(kwargs)
        texto = self.respostas.pop(0)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=texto))],
            usage=SimpleNamespace(
                prompt_tokens=self.usage[0], completion_tokens=self.usage[1]
            ),
        )


MSG = [{"role": "user", "content": "oi"}]
CUSTO_UMA_CHAMADA = Decimal("0.00082")  # 1000 * 0,27/M + 500 * 1,10/M


@pytest.fixture(autouse=True)
def _sem_fabrica_real():
    yield
    llm.set_client_factory(None)


def _creative(db, chave="k1") -> Creative:
    page = Page(page_id=f"pg-{chave}", name="Loja")
    db.add(page)
    db.flush()
    c = Creative(creative_key=chave, page_id=page.id, destination="site", display_format="video")
    db.add(c)
    db.flush()
    return c


def test_complete_devolve_texto_e_custo(db_session):
    cli = FakeClient(["  olá  "])
    texto, custo = llm.complete(MSG, client=cli)
    assert texto == "olá"
    assert custo == CUSTO_UMA_CHAMADA and custo > 0
    assert "response_format" not in cli.chamadas[0]


def test_complete_json_pede_modo_json(db_session):
    cli = FakeClient(['{"a": 1}'])
    dados, custo = llm.complete_json(MSG, client=cli)
    assert dados == {"a": 1}
    assert custo == CUSTO_UMA_CHAMADA
    assert cli.chamadas[0]["response_format"] == {"type": "json_object"}


def test_complete_json_aceita_cerca_de_codigo(db_session):
    dados, _ = llm.complete_json(MSG, client=FakeClient(['```json\n{"a": 2}\n```']))
    assert dados == {"a": 2}


def test_complete_json_repete_uma_vez_e_soma_os_custos(db_session):
    cli = FakeClient(["isto não é json", '{"ok": true}'])
    dados, custo = llm.complete_json(MSG, client=cli)
    assert dados == {"ok": True}
    assert len(cli.chamadas) == 2
    assert custo == CUSTO_UMA_CHAMADA * 2
    # a repetição mostra à IA a resposta ruim e pede só o JSON
    reenvio = cli.chamadas[1]["messages"]
    assert reenvio[-2] == {"role": "assistant", "content": "isto não é json"}
    assert "JSON" in reenvio[-1]["content"]


def test_complete_json_quebrado_nas_duas_vezes_levanta_erro(db_session):
    cli = FakeClient(["{quebrado", "[1, 2]"])  # a 2ª é JSON, mas não é objeto
    with pytest.raises(llm.LLMResponseError):
        llm.complete_json(MSG, client=cli)
    assert len(cli.chamadas) == 2


def test_check_available_sem_chave(db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    with pytest.raises(llm.LLMDisabledError) as exc:
        llm.check_available(db_session)
    assert str(exc.value) == "IA desligada. Configure a chave em Configurações."
    assert llm.is_enabled() is False


def test_complete_sem_chave_e_sem_cliente_levanta(db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    with pytest.raises(llm.LLMDisabledError):
        llm.complete(MSG)


def test_check_available_com_chave_e_dentro_do_teto(db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "sk-chave-de-teste-0000")
    llm.check_available(db_session)  # não levanta


def test_check_available_teto_atingido(db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "sk-chave-de-teste-0000")
    c = _creative(db_session)
    db_session.add(
        CreativeAnalysis(
            creative_id=c.id, cost_usd=Decimal("5.00000"), analyzed_at=datetime.now(UTC)
        )
    )
    db_session.flush()
    with pytest.raises(llm.LLMBudgetError) as exc:
        llm.check_available(db_session)
    assert "Teto mensal" in str(exc.value) and "5.00" in str(exc.value)

    set_setting(db_session, "ai_monthly_cap_usd", 20)  # teto maior: volta a liberar
    llm.check_available(db_session)


def test_monthly_spent_soma_analises_e_roteiros_do_mes(db_session):
    agora = datetime.now(UTC)
    mes_passado = agora.replace(day=1, hour=0, minute=0, second=0, microsecond=0) - timedelta(
        days=3
    )
    a, b, c = _creative(db_session, "a"), _creative(db_session, "b"), _creative(db_session, "c")
    db_session.add_all(
        [
            CreativeAnalysis(creative_id=a.id, cost_usd=Decimal("1.50000"), analyzed_at=agora),
            CreativeAnalysis(
                creative_id=b.id, cost_usd=Decimal("9.00000"), analyzed_at=mes_passado
            ),
            CreativeAnalysis(creative_id=c.id, cost_usd=Decimal("7.00000")),  # só transcrita
            ModelingBrief(
                creative_id=a.id, my_product={}, output_md="x", cost_usd=Decimal("0.50000"),
                created_at=agora,
            ),
            ModelingBrief(
                creative_id=a.id, my_product={}, output_md="y", cost_usd=Decimal("4.00000"),
                created_at=mes_passado,
            ),
        ]
    )
    db_session.flush()
    assert llm.monthly_spent_usd(db_session) == pytest.approx(2.0)


def test_status_resume_chave_gasto_e_teto(db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "sk-chave-de-teste-0000")
    set_setting(db_session, "ai_monthly_cap_usd", 0.5)
    c = _creative(db_session)
    db_session.add(
        CreativeAnalysis(
            creative_id=c.id, cost_usd=Decimal("0.60000"), analyzed_at=datetime.now(UTC)
        )
    )
    db_session.flush()
    st = llm.status(db_session)
    assert st == {
        "enabled": True,
        "provider": "deepseek",
        "key_source": "env",
        "model": llm.model_name(),
        "spent_month_usd": 0.6,
        "cap_usd": 0.5,
        "cap_reached": True,
    }


def test_set_client_factory_troca_o_cliente(db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "sk-chave-de-teste-0000")
    cli = FakeClient(["via fábrica"])
    llm.set_client_factory(lambda: cli)
    texto, _ = llm.complete(MSG)
    assert texto == "via fábrica"


@pytest.mark.parametrize(
    "valor, esperado",
    [
        ("", False),
        ("chave_nao_configurada", False),
        ("sua_chave_aqui", False),
        ("sk-abc def", False),
        ("sk-0123456789abcdef0123456789abcdef", True),
        ("gsk_0123456789abcdef0123456789abcdef00", True),
    ],
)
def test_valor_de_exemplo_nao_liga_a_ia(monkeypatch, valor, esperado):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", valor)
    assert llm.looks_like_api_key(valor) is esperado
    assert llm.is_enabled() is esperado


# --------------------------------------------------------------------------- muapi


def _muapi_fake(respostas, *, falha=None, polls_ate_pronto=1):
    """Transporte falso do muapi: registra os envios e devolve `completed` após N consultas."""
    import httpx

    estado = {"envios": [], "consultas": 0, "resultados": list(respostas)}

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.headers["x-api-key"] == "chave-muapi-de-teste-0123456789abcdef"
        if req.url.path.endswith("/account/balance"):
            return httpx.Response(200, json={"balance": 5.139152, "currency": "USD"})
        if req.url.path.endswith("/result"):
            estado["consultas"] += 1
            if falha:
                return httpx.Response(200, json={"status": "failed", "error": falha})
            if estado["consultas"] < polls_ate_pronto:
                return httpx.Response(200, json={"status": "processing"})
            texto = estado["resultados"].pop(0)
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "outputs": [texto],
                    "cost": {"amount_usd": 0.0001},
                    "executionTime": 3200,
                },
            )
        import json as _json

        estado["envios"].append((req.url.path, _json.loads(req.content)))
        return httpx.Response(
            200, json={"request_id": "req-1", "status": "processing", "cost": {"amount_usd": 1e-4}}
        )

    cliente = llm.MuapiClient(
        "chave-muapi-de-teste-0123456789abcdef",
        "https://muapi.test/api/v1",
        transport=httpx.MockTransport(handler),
        sleep=lambda s: None,
        poll_interval_s=0,
    )
    return cliente, estado


def test_messages_to_prompt_junta_sistema_e_usuario():
    msgs = [
        {"role": "system", "content": "Você analisa anúncios."},
        {"role": "user", "content": "Analise isto."},
    ]
    prompt, sistema = llm.messages_to_prompt(msgs)
    assert (prompt, sistema) == ("Analise isto.", "Você analisa anúncios.")
    prompt, sistema = llm.messages_to_prompt(msgs, json=True)
    assert sistema.endswith(llm.MUAPI_JSON_HINT)
    # conversa com mais voltas vira transcrição
    prompt, _ = llm.messages_to_prompt(
        [
            *msgs,
            {"role": "assistant", "content": "{quebrado"},
            {"role": "user", "content": "De novo."},
        ]
    )
    assert prompt == (
        "### Usuário:\nAnalise isto.\n\n### Assistente:\n{quebrado\n\n### Usuário:\nDe novo."
    )


def test_muapi_envia_consulta_e_devolve_custo_real(db_session):
    cli, estado = _muapi_fake(['{"a": 1}'], polls_ate_pronto=3)
    msgs = [{"role": "system", "content": "Sistema."}, {"role": "user", "content": "oi"}]
    dados, custo = llm.complete_json(msgs, client=cli)
    assert dados == {"a": 1}
    assert custo == Decimal("0.00010")  # custo lido da resposta, não estimado por tokens
    assert estado["consultas"] == 3
    caminho, corpo = estado["envios"][0]
    assert caminho == "/api/v1/" + llm.model_name()
    assert corpo["prompt"] == "oi"
    assert corpo["system_prompt"] == "Sistema.\n\n" + llm.MUAPI_JSON_HINT
    assert corpo["max_tokens"] == llm.MUAPI_DEFAULT_MAX_TOKENS
    assert corpo["temperature"] == 0.3


def test_muapi_tarefa_falhou_levanta_erro(db_session):
    cli, _ = _muapi_fake([], falha="modelo indisponível")
    with pytest.raises(llm.MuapiError) as exc:
        llm.complete(MSG, client=cli)
    assert "failed" in str(exc.value) and "modelo indisponível" in str(exc.value)


def test_muapi_sem_resposta_no_tempo_levanta_erro(db_session, monkeypatch):
    import httpx

    def handler(req):
        if req.method == "POST":
            return httpx.Response(200, json={"request_id": "req-2", "status": "processing"})
        return httpx.Response(200, json={"status": "processing"})

    cli = llm.MuapiClient(
        "chave-muapi-de-teste-0123456789abcdef",
        "https://muapi.test/api/v1",
        transport=httpx.MockTransport(handler),
        sleep=lambda s: None,
        poll_interval_s=0,
        timeout_s=0,
    )
    with pytest.raises(llm.MuapiError) as exc:
        llm.complete(MSG, client=cli)
    assert "não respondeu" in str(exc.value)


def test_muapi_lista_modelos_confere_a_chave_e_guarda_o_saldo(db_session):
    cli, _ = _muapi_fake([])
    modelos = cli.models.list()
    assert [m.id for m in modelos.data] == list(llm.MUAPI_MODELS)
    assert cli.balance_usd == pytest.approx(5.139152)


def test_muapi_chave_recusada_vira_erro_401(db_session):
    import httpx

    cli = llm.MuapiClient(
        "chave-muapi-de-teste-0123456789abcdef",
        "https://muapi.test/api/v1",
        transport=httpx.MockTransport(lambda req: httpx.Response(401, json={"detail": "x"})),
    )
    with pytest.raises(httpx.HTTPStatusError) as exc:
        cli.models.list()
    assert "401" in str(exc.value)


def test_fornecedor_e_modelo_do_env_e_da_tela(db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "llm_provider", "muapi")
    monkeypatch.setattr(llm.settings, "muapi_model", "deepseek-v4-pro")
    monkeypatch.setattr(llm.settings, "muapi_api_key", "chave-muapi-do-env-0123456789abcdef")
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    assert llm.active_provider(db_session) == "muapi"
    assert llm.model_name() == "deepseek-v4-pro"
    assert llm.key_source() == "env" and llm.is_enabled()
    assert llm.model_name(provider="deepseek") == llm.settings.llm_model

    # a tela manda: fornecedor DeepSeek (sem chave) desliga a IA
    set_setting(db_session, llm.PROVIDER_SETTING, "deepseek")
    assert llm.active_provider(db_session) == "deepseek"
    assert llm.is_enabled() is False
    # modelo inválido gravado no banco é ignorado
    set_setting(db_session, llm.PROVIDER_SETTING, "muapi")
    set_setting(db_session, llm.MODEL_SETTING, {"muapi": "modelo-que-nao-existe"})
    assert llm.model_name(db_session) == "deepseek-v4-pro"


def test_build_client_escolhe_o_cliente_pelo_fornecedor(monkeypatch):
    cli = llm.build_client("chave-muapi-0123456789abcdef0123", "muapi")
    assert isinstance(cli, llm.MuapiClient)
    assert type(llm.build_client("sk-chave-de-teste-0000", "deepseek")).__name__ == "OpenAI"
