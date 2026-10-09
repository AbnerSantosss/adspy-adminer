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
