"""Testes do agendador (jobs/scheduler.py): janela, pausa, orçamento e recuperação de atraso."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from adspy.config import settings
from adspy.jobs import scheduler
from adspy.models import CollectRun, Job, Keyword, Page

# 12:00 UTC = 09:00 em São Paulo (dentro de 08:00-23:00)
AGORA = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def janela_padrao(monkeypatch):
    monkeypatch.setattr(settings, "tz", "America/Sao_Paulo")
    monkeypatch.setattr(settings, "collect_window", "08:00-23:00")
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 15000)


def _keyword(s, term="frete grátis", **kw) -> Keyword:
    k = Keyword(term=term, country="BR", language="pt", **kw)
    s.add(k)
    s.commit()
    return k


def n_jobs(s, kind=None) -> int:
    q = select(func.count()).select_from(Job)
    if kind:
        q = q.where(Job.kind == kind)
    return s.scalar(q)


# --------------------------------------------------------------------------- janela


@pytest.mark.parametrize(
    ("utc_hhmm", "janela", "esperado"),
    [
        ("11:00", "08:00-23:00", True),  # 08:00 em SP: início é inclusivo
        ("10:59", "08:00-23:00", False),  # 07:59
        ("01:59", "08:00-23:00", True),  # 22:59
        ("02:00", "08:00-23:00", False),  # 23:00: fim é exclusivo
        ("12:00", "00:00-24:00", True),
        ("12:00", "09:00-09:00", True),  # início = fim: dia todo
        ("12:00", "", True),
        ("12:00", "lixo", True),  # inválida: não restringe
        ("01:00", "22:00-06:00", True),  # 22:00 em SP, cruza a meia-noite
        ("12:00", "22:00-06:00", False),
    ],
)
def test_is_within_window(utc_hhmm, janela, esperado):
    h, m = map(int, utc_hhmm.split(":"))
    quando = datetime(2026, 10, 5, h, m, tzinfo=UTC)
    assert scheduler.is_within_window(quando, janela, "America/Sao_Paulo") is esperado


# --------------------------------------------------------------------------- palavras-chave


def test_palavra_3_dias_atrasada_gera_exatamente_uma_tarefa(db_session):
    kw = _keyword(db_session, interval_h=24, next_run_at=AGORA - timedelta(days=3))
    r = scheduler.tick(db_session, AGORA)
    db_session.commit()

    assert (r.keywords, r.pages, r.skipped) == (1, 0, None)
    jobs = db_session.execute(select(Job)).scalars().all()
    assert len(jobs) == 1
    assert jobs[0].kind == "collect_keyword" and jobs[0].queue == "collect"
    assert jobs[0].payload == {"keyword_id": kw.id}
    assert jobs[0].priority == scheduler.PRIORITY_KEYWORD
    # recuperação de atraso: conta a partir de agora, não dos 3 dias perdidos
    db_session.refresh(kw)
    assert kw.next_run_at == AGORA + timedelta(hours=24)


def test_tick_duas_vezes_continua_com_uma_tarefa(db_session):
    _keyword(db_session, interval_h=24, next_run_at=AGORA - timedelta(days=3))
    scheduler.tick(db_session, AGORA)
    db_session.commit()
    segundo = scheduler.tick(db_session, AGORA + timedelta(minutes=1))
    db_session.commit()
    assert segundo.total == 0
    assert n_jobs(db_session) == 1


def test_dedupe_mesmo_com_next_run_at_reposto(db_session):
    """Mesmo que o alvo volte a ficar vencido, a tarefa pendente impede a duplicata."""
    kw = _keyword(db_session, next_run_at=AGORA - timedelta(hours=1))
    scheduler.tick(db_session, AGORA)
    db_session.commit()
    kw.next_run_at = AGORA - timedelta(hours=1)
    db_session.commit()
    r = scheduler.tick(db_session, AGORA + timedelta(minutes=1))
    db_session.commit()
    assert r.keywords == 0 and n_jobs(db_session) == 1


def test_palavra_nova_sem_next_run_at_e_coletada_e_futura_nao(db_session):
    _keyword(db_session, term="nova")
    _keyword(db_session, term="futura", next_run_at=AGORA + timedelta(hours=2))
    _keyword(db_session, term="desativada", active=False)
    r = scheduler.tick(db_session, AGORA)
    db_session.commit()
    assert r.keywords == 1
    assert n_jobs(db_session, "collect_keyword") == 1


def test_fora_da_janela_gera_zero(db_session):
    _keyword(db_session, next_run_at=AGORA - timedelta(days=3))
    noite = datetime(2026, 10, 5, 4, 0, tzinfo=UTC)  # 01:00 em São Paulo
    r = scheduler.tick(db_session, noite)
    db_session.commit()
    assert r.total == 0 and "janela" in r.skipped
    assert n_jobs(db_session) == 0


def test_pausa_no_futuro_gera_zero_e_depois_da_pausa_volta(db_session):
    kw = _keyword(db_session, next_run_at=AGORA - timedelta(days=3))
    scheduler.set_paused_until(db_session, AGORA + timedelta(hours=2))
    db_session.commit()
    assert scheduler.PAUSED_UNTIL_KEY == "collect_paused_until"

    r = scheduler.tick(db_session, AGORA)
    db_session.commit()
    assert r.total == 0 and "pausada" in r.skipped
    assert n_jobs(db_session) == 0
    db_session.refresh(kw)
    assert kw.next_run_at == AGORA - timedelta(days=3)  # nada foi mexido

    r = scheduler.tick(db_session, AGORA + timedelta(hours=2, minutes=1))
    db_session.commit()
    assert r.keywords == 1 and n_jobs(db_session) == 1


def test_pausa_no_passado_ou_valor_invalido_nao_bloqueia(db_session):
    _keyword(db_session, next_run_at=AGORA - timedelta(days=1))
    scheduler.set_setting(db_session, scheduler.PAUSED_UNTIL_KEY, "isso não é data")
    db_session.commit()
    assert scheduler.get_paused_until(db_session) is None
    scheduler.set_paused_until(db_session, AGORA - timedelta(hours=1))
    assert scheduler.tick(db_session, AGORA).keywords == 1


def test_orcamento_estourado_gera_zero(db_session, monkeypatch):
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 1000)
    _keyword(db_session, next_run_at=AGORA - timedelta(days=3))
    db_session.add(
        CollectRun(kind="keyword", country="BR", started_at=AGORA - timedelta(hours=2),
                   status="ok", ads_seen=1000)
    )
    db_session.commit()
    assert scheduler.ads_seen_today(db_session, AGORA) == 1000

    r = scheduler.tick(db_session, AGORA)
    db_session.commit()
    assert r.total == 0 and "orçamento" in r.skipped
    assert n_jobs(db_session) == 0


def test_orcamento_de_ontem_nao_conta_hoje(db_session, monkeypatch):
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 1000)
    _keyword(db_session, next_run_at=AGORA - timedelta(days=3))
    db_session.add(
        CollectRun(kind="keyword", country="BR", started_at=AGORA - timedelta(days=1),
                   status="ok", ads_seen=5000)
    )
    db_session.commit()
    assert scheduler.ads_seen_today(db_session, AGORA) == 0
    assert scheduler.tick(db_session, AGORA).keywords == 1


def test_collect_gate_manual_ignora_janela_e_orcamento_mas_nao_a_pausa(db_session, monkeypatch):
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 0)
    noite = datetime(2026, 10, 5, 4, 0, tzinfo=UTC)
    assert scheduler.collect_gate(db_session, noite) is not None
    assert scheduler.collect_gate(db_session, noite, manual=True) is None
    scheduler.set_paused_until(db_session, noite + timedelta(hours=1))
    assert "pausada" in scheduler.collect_gate(db_session, noite, manual=True)


# --------------------------------------------------------------------------- páginas


def test_paginas_watch_auto_e_none(db_session):
    watch = Page(page_id="1", name="watch", tracking="watch")
    auto_baixa = Page(page_id="2", name="auto baixa", tracking="auto", priority=10)
    auto_alta = Page(page_id="3", name="auto alta", tracking="auto", priority=90)
    nenhuma = Page(page_id="4", name="none", tracking="none")
    futura = Page(page_id="5", name="futura", tracking="watch",
                  next_collect_at=AGORA + timedelta(hours=3))
    db_session.add_all([watch, auto_baixa, auto_alta, nenhuma, futura])
    db_session.commit()

    r = scheduler.tick(db_session, AGORA)
    db_session.commit()
    assert (r.pages, r.keywords) == (3, 0)
    jobs = db_session.execute(
        select(Job).where(Job.kind == "collect_page").order_by(Job.priority, Job.id)
    ).scalars().all()
    por_prioridade = [(j.priority, j.payload["page_id"]) for j in jobs]
    assert por_prioridade == [
        (scheduler.PRIORITY_PAGE_WATCH, watch.id),
        (scheduler.PRIORITY_PAGE_AUTO, auto_alta.id),
        (scheduler.PRIORITY_PAGE_AUTO, auto_baixa.id),
    ]
    for p in (watch, auto_alta, auto_baixa):
        db_session.refresh(p)
        assert p.next_collect_at > AGORA
    db_session.refresh(nenhuma)
    assert nenhuma.next_collect_at is None

    # segundo tick: nada novo
    assert scheduler.tick(db_session, AGORA + timedelta(minutes=1)).total == 0
    db_session.commit()
    assert n_jobs(db_session, "collect_page") == 3


def test_tick_nao_faz_commit_e_aceita_banco_vazio(db_session):
    r = scheduler.tick(db_session, AGORA)
    assert r.total == 0 and r.skipped is None


def test_rodizio_no_grupo_quem_nunca_rodou_vai_primeiro(db_session, monkeypatch):
    """A fatia da LATAM cabe uma palavra só: a de CO (nunca rodou) vai à frente da de MX (id
    menor, rodou ontem). MX também entra hoje pelo piso de uma coleta por país por dia."""
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 2000)  # latam = 25% = 500 anúncios
    mx = Keyword(
        term="faja", country="MX", language="es", max_ads=500, interval_h=24,
        next_run_at=AGORA - timedelta(hours=1), last_run_at=AGORA - timedelta(days=1),
    )
    co = Keyword(
        term="faja", country="CO", language="es", max_ads=500, interval_h=24,
        next_run_at=AGORA - timedelta(hours=1), last_run_at=None,
    )
    db_session.add_all([mx, co])
    db_session.commit()
    assert mx.id < co.id

    r = scheduler.tick(db_session, AGORA)
    db_session.commit()

    assert r.keywords == 2
    jobs = db_session.execute(select(Job).order_by(Job.id)).scalars().all()
    assert [j.payload for j in jobs] == [{"keyword_id": co.id}, {"keyword_id": mx.id}]


def _latam(s, pais: str, qtd: int, *, rodou: datetime | None = None) -> list[Keyword]:
    """`qtd` palavras do país, todas vencidas com o MESMO `next_run_at` (como as sementes)."""
    kws = [
        Keyword(
            term=f"{pais.lower()}{i}", country=pais, language="es", max_ads=500, interval_h=24,
            next_run_at=AGORA - timedelta(days=4), last_run_at=rodou,
        )
        for i in range(qtd)
    ]
    s.add_all(kws)
    s.commit()
    return kws


def _paises_na_fila(s) -> list[str]:
    jobs = s.execute(
        select(Job).where(Job.kind == "collect_keyword").order_by(Job.id)
    ).scalars().all()
    return [s.get(Keyword, int(j.payload["keyword_id"])).country for j in jobs]


def _cenario_latam(s) -> None:
    """Cenário de 11/10/2026: MX de id menor e já rodado, CO/CL/PE/AR nunca rodaram, todos com o
    mesmo `next_run_at`; o desempate por id fazia CO e CL gastarem a fatia antes de PE e AR."""
    _latam(s, "MX", 7, rodou=AGORA - timedelta(days=4))
    _latam(s, "CO", 10)
    _latam(s, "CL", 9)
    _latam(s, "PE", 9)
    _latam(s, "AR", 9)


def test_fatia_latam_pequena_todo_pais_roda_no_dia(db_session, monkeypatch):
    """Fatia da LATAM de 500 anúncios (uma palavra só): mesmo assim cada país ganha uma coleta
    no dia, e PE e AR (ids maiores, nunca rodaram) não ficam de fora."""
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 2000)  # latam = 25% = 500
    _cenario_latam(db_session)

    scheduler.tick(db_session, AGORA)
    db_session.commit()
    paises = _paises_na_fila(db_session)
    assert sorted(paises) == ["AR", "CL", "CO", "MX", "PE"]  # um de cada, nenhum repetido
    assert paises[:3] == ["CO", "CL", "PE"]  # quem nunca rodou vai à frente de MX

    # ticks seguintes no mesmo dia não repetem país: a fatia acabou e todos já tiveram a vez
    scheduler.tick(db_session, AGORA + timedelta(minutes=1))
    db_session.commit()
    assert len(_paises_na_fila(db_session)) == 5


def test_fatia_latam_normal_rodizio_por_pais_sem_repetir_antes_da_hora(db_session, monkeypatch):
    """Fatia padrão (25% de 15 000 = 3 750, cabem 8 palavras de 500): os 5 países entram um de
    cada antes de algum repetir, e a ordem da fila segue o rodízio."""
    _cenario_latam(db_session)

    scheduler.tick(db_session, AGORA)
    db_session.commit()
    paises = _paises_na_fila(db_session)
    assert len(paises) == 8  # 7 x 500 = 3 500 < 3 750: a 8.ª ainda entra com o saldo
    assert set(paises[:5]) == {"MX", "CO", "CL", "PE", "AR"}
    assert paises[5:] == ["CO", "CL", "PE"]  # segunda volta, na mesma ordem; AR repete amanhã


def test_pais_que_ja_rodou_hoje_nao_ganha_piso_de_novo(db_session, monkeypatch):
    """Com a fatia gasta, só entra pelo piso o país que ainda não teve coleta hoje."""
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 2000)  # latam = 500
    pe = _latam(db_session, "PE", 2)
    ar = _latam(db_session, "AR", 2)
    db_session.add(CollectRun(kind="keyword", country="PE", keyword_id=pe[0].id,
                              started_at=AGORA - timedelta(hours=1), status="ok", ads_seen=500))
    pe[0].next_run_at = AGORA + timedelta(hours=23)
    db_session.commit()

    scheduler.tick(db_session, AGORA)
    db_session.commit()
    assert _paises_na_fila(db_session) == ["AR"]
    assert db_session.get(Keyword, ar[1].id).next_run_at == AGORA - timedelta(days=4)
