"""Testes do disjuntor do bloqueio silencioso da Meta em ingest/tasks.py (23/10/2026)."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from adspy.collector import base
from adspy.collector.base import CollectResult
from adspy.collector.parse import iter_fixture
from adspy.config import settings
from adspy.ingest import tasks
from adspy.jobs import scheduler
from adspy.models import CollectRun, Creative, Keyword, Page

FIXTURES = Path(__file__).parent / "fixtures"
AGORA = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def raws_pagina():
    return list(iter_fixture(FIXTURES / "page-varejo-original-42.jsonl"))


@pytest.fixture
def liberado(monkeypatch):
    """Janela aberta o dia todo, orçamento folgado, relógio parado e sem pausa entre coletas."""
    monkeypatch.setattr(settings, "collect_window", "00:00-24:00")
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 15000)
    monkeypatch.setattr(settings, "collector", "fixture")
    monkeypatch.setattr(base.settings, "collector", "fixture")
    monkeypatch.setattr(tasks, "_now", lambda: AGORA)


class _Coletor:
    def __init__(self, resultado: CollectResult | Exception):
        self.resultado = resultado

    def collect_keyword(self, term, country, max_ads):
        if isinstance(self.resultado, Exception):
            raise self.resultado
        return self.resultado

    collect_page = collect_keyword


def _usar(monkeypatch, resultado: CollectResult | Exception) -> None:
    monkeypatch.setattr(tasks, "get_collector", lambda: _Coletor(resultado))


def _palavras(s, n: int, *, rendeu: bool = True) -> list[Keyword]:
    kws = [
        Keyword(
            term=f"palavra {i}", country="BR", language="pt", max_ads=500, interval_h=24,
            ads_seen_total=30 if rendeu else 0,
        )
        for i in range(n)
    ]
    s.add_all(kws)
    s.commit()
    return kws


def _coletar(s, kws: list[Keyword]) -> None:
    for kw in kws:
        tasks.collect_keyword(s, {"keyword_id": kw.id})


def test_cinco_vazias_seguidas_pausam_1h_e_puxam_as_palavras(db_session, liberado, monkeypatch):
    _usar(monkeypatch, CollectResult(complete=True))
    kws = _palavras(db_session, 5)
    _coletar(db_session, kws[:4])
    assert scheduler.get_paused_until(db_session) is None
    db_session.refresh(kws[0])
    assert kws[0].next_run_at == AGORA + timedelta(hours=24)  # ainda sem disjuntor

    _coletar(db_session, kws[4:])
    ate = AGORA + tasks.PAUSA_SILENCIOSA
    assert scheduler.get_paused_until(db_session) == ate
    runs = db_session.execute(select(CollectRun).order_by(CollectRun.id)).scalars().all()
    assert [r.status for r in runs] == ["ok"] * 5
    assert "bloqueio silencioso" in runs[-1].error and runs[0].error is None
    for kw in kws:
        db_session.refresh(kw)
        assert kw.next_run_at == ate  # as 4 de antes voltam no fim da pausa, não em 24 h
    assert scheduler.get_setting(db_session, tasks.VAZIAS_KEY) == {"runs": []}


def test_coleta_com_anuncios_zera_a_conta(db_session, liberado, monkeypatch, raws_pagina):
    kws = _palavras(db_session, 9)
    _usar(monkeypatch, CollectResult(complete=True))
    _coletar(db_session, kws[:4])
    _usar(monkeypatch, CollectResult(ads=raws_pagina[:3], complete=True))
    _coletar(db_session, kws[4:5])
    assert scheduler.get_setting(db_session, tasks.VAZIAS_KEY) == {"runs": []}
    _usar(monkeypatch, CollectResult(complete=True))
    _coletar(db_session, kws[5:])
    assert scheduler.get_paused_until(db_session) is None
    assert len(scheduler.get_setting(db_session, tasks.VAZIAS_KEY)["runs"]) == 4


def test_palavra_que_nunca_rendeu_nao_conta(db_session, liberado, monkeypatch):
    _usar(monkeypatch, CollectResult(complete=True))
    novas = _palavras(db_session, 6, rendeu=False)
    _coletar(db_session, novas)
    assert scheduler.get_paused_until(db_session) is None
    assert scheduler.get_setting(db_session, tasks.VAZIAS_KEY) is None


def test_erro_nao_zera_nem_conta(db_session, liberado, monkeypatch):
    kws = _palavras(db_session, 6)
    _usar(monkeypatch, CollectResult(complete=True))
    _coletar(db_session, kws[:4])
    _usar(monkeypatch, RuntimeError("navegador caiu"))
    _coletar(db_session, kws[4:5])
    assert scheduler.get_paused_until(db_session) is None
    _usar(monkeypatch, CollectResult(complete=True))
    _coletar(db_session, kws[5:])
    assert scheduler.get_paused_until(db_session) == AGORA + tasks.PAUSA_SILENCIOSA


def test_bloqueio_declarado_zera_a_conta_e_manda_a_pausa_dele(db_session, liberado, monkeypatch):
    kws = _palavras(db_session, 5)
    _usar(monkeypatch, CollectResult(complete=True))
    _coletar(db_session, kws[:4])
    _usar(monkeypatch, CollectResult(blocked=True))
    _coletar(db_session, kws[4:])
    assert scheduler.get_paused_until(db_session) == AGORA + timedelta(hours=6)
    assert scheduler.get_setting(db_session, tasks.VAZIAS_KEY) == {"runs": []}


def test_pagina_com_criativo_ativo_conta(db_session, liberado, monkeypatch, raws_pagina):
    pagina = Page(page_id=str(raws_pagina[0]["page_id"]), name="Varejo", tracking="watch")
    db_session.add(pagina)
    db_session.commit()
    _usar(monkeypatch, CollectResult(ads=raws_pagina, complete=True))
    tasks.collect_page(db_session, {"page_id": pagina.id})
    assert db_session.scalar(
        select(Creative.id).where(Creative.page_id == pagina.id, Creative.active_ads > 0)
    )

    kws = _palavras(db_session, 4)
    _usar(monkeypatch, CollectResult(complete=True))
    tasks.collect_page(db_session, {"page_id": pagina.id})  # página vazia: 1ª da sequência
    _coletar(db_session, kws)
    ate = AGORA + tasks.PAUSA_SILENCIOSA
    assert scheduler.get_paused_until(db_session) == ate
    db_session.refresh(pagina)
    assert pagina.next_collect_at == ate
