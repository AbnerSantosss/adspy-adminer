"""Concorrentes: leitura do que o usuário cola, ligação da página e diff do período."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from adspy.competitors.diff import competitor_diff
from adspy.competitors.service import attach_page, detach_page, parse_page_input
from adspy.models import Competitor, Creative, CreativeSnapshot, Job, Page

AGORA = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)  # 12:00 em São Paulo, dia 2026-10-05
HOJE = date(2026, 10, 5)

_seq = {"n": 0}


# --------------------------------------------------------------------------- parse_page_input


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("998419193365084", "998419193365084"),
        ("  998419193365084  ", "998419193365084"),
        ("https://www.facebook.com/profile.php?id=100012345678901", "100012345678901"),
        ("facebook.com/profile.php?id=123456789", "123456789"),
        ("https://m.facebook.com/profile.php?id=123456789&sk=about", "123456789"),
        ("https://www.facebook.com/people/Loja-X/100012345678901/", "100012345678901"),
        (
            "https://www.facebook.com/ads/library/?active_status=all&ad_type=all&country=BR"
            "&view_all_page_id=998419193365084&search_type=page",
            "998419193365084",
        ),
        ("https://www.facebook.com/ads/library/?view_all_page_id=123456789", "123456789"),
    ],
)
def test_parse_aceita_formas_resolviveis(texto, esperado):
    assert parse_page_input(texto) == esperado


@pytest.mark.parametrize(
    "texto",
    [
        "https://www.facebook.com/VarejoOriginal",  # só o nome: não dá para resolver offline
        "facebook.com/VarejoOriginal/",
        "https://www.facebook.com/ads/library/?id=123456789012345",  # `id` aqui é de anúncio
        "https://example.com/profile.php?id=123456789",  # não é da Meta
        "Varejo Original",
        "12",
        "",
        None,
    ],
)
def test_parse_rejeita_o_que_nao_resolve(texto):
    assert parse_page_input(texto) is None


# --------------------------------------------------------------------------- attach_page


def _competitor(db, name="Concorrente") -> Competitor:
    c = Competitor(name=name)
    db.add(c)
    db.flush()
    return c


def test_attach_cria_pagina_watch_e_enfileira_coleta(db_session):
    c = _competitor(db_session)
    page = attach_page(db_session, c, "998419193365084")
    db_session.commit()

    assert page.page_id == "998419193365084"
    assert page.name == "Página 998419193365084"
    assert (page.tracking, page.competitor_id, page.collect_interval_h) == ("watch", c.id, 24)
    assert page.next_collect_at is not None
    job = db_session.execute(select(Job)).scalar_one()
    assert (job.queue, job.kind) == ("collect", "collect_page")
    assert job.dedupe_key == f"collect_page:{page.id}"
    assert job.payload == {"page_id": page.id, "manual": True}


def test_attach_nao_duplica_coleta_pendente(db_session):
    c = _competitor(db_session)
    attach_page(db_session, c, "111111")
    attach_page(db_session, c, "111111")
    db_session.commit()
    assert len(db_session.execute(select(Job)).scalars().all()) == 1
    assert len(db_session.execute(select(Page)).scalars().all()) == 1


def test_attach_pagina_existente_vira_watch_sem_perder_nome(db_session):
    c = _competitor(db_session)
    existente = Page(
        page_id="222222", name="Varejo Original", tracking="auto", collect_interval_h=12
    )
    db_session.add(existente)
    db_session.flush()

    page = attach_page(db_session, c, "222222")
    assert page.id == existente.id
    assert (page.name, page.tracking, page.competitor_id) == ("Varejo Original", "watch", c.id)
    assert page.collect_interval_h == 12  # não mexe no que já estava combinado


def test_detach_desliga_a_pagina(db_session):
    c = _competitor(db_session)
    page = attach_page(db_session, c, "333333")
    detach_page(page)
    assert (page.competitor_id, page.tracking) == (None, "none")


# --------------------------------------------------------------------------- diff


def _page(db, competitor, name="Loja") -> Page:
    _seq["n"] += 1
    p = Page(
        page_id=f"pg{_seq['n']}", name=name, tracking="watch",
        competitor_id=competitor.id if competitor else None,
    )
    db.add(p)
    db.flush()
    return p


def _creative(db, page, **kw) -> Creative:
    _seq["n"] += 1
    dados = {
        "creative_key": f"ck{_seq['n']}",
        "page_id": page.id,
        "display_format": "video",
        "destination": "site",
        "qualified": True,
        "first_seen_at": AGORA - timedelta(days=30),
        "last_seen_at": AGORA,
    }
    dados.update(kw)
    c = Creative(**dados)
    db.add(c)
    db.flush()
    return c


def _snap(db, creative, day, ads, active=True):
    db.add(CreativeSnapshot(creative_id=creative.id, day=day, is_active=active, active_ads=ads))
    db.flush()


def test_diff_novo_pausado_escalado(db_session):
    c = _competitor(db_session)
    outro = _competitor(db_session, "Outro")
    p = _page(db_session, c)
    p_outro = _page(db_session, outro)
    ontem = HOJE - timedelta(days=1)

    novo = _creative(db_session, p, first_seen_at=AGORA - timedelta(hours=3), active_ads=1)
    _snap(db_session, novo, HOJE, 1)

    pausado = _creative(
        db_session, p, is_active=False, inactive_since=ontem, active_ads=0,
        first_seen_at=AGORA - timedelta(days=20),
    )
    _snap(db_session, pausado, ontem, 2)
    _snap(db_session, pausado, HOJE, 0, active=False)

    escalado = _creative(db_session, p, active_ads=5, peak_active_ads=5)
    _snap(db_session, escalado, ontem, 2)
    _snap(db_session, escalado, HOJE, 5)

    estavel = _creative(db_session, p, active_ads=3)
    _snap(db_session, estavel, ontem, 3)
    _snap(db_session, estavel, HOJE, 3)

    caiu = _creative(db_session, p, active_ads=1)
    _snap(db_session, caiu, ontem, 4)
    _snap(db_session, caiu, HOJE, 1)

    antigo_pausado = _creative(
        db_session, p, is_active=False, inactive_since=HOJE - timedelta(days=20)
    )

    de_outro = _creative(db_session, p_outro, first_seen_at=AGORA - timedelta(hours=1))
    _snap(db_session, de_outro, ontem, 1)
    _snap(db_session, de_outro, HOJE, 9)
    db_session.commit()

    r = competitor_diff(db_session, c.id, 1, AGORA)
    assert r["days"] == 1 and r["since"] == ontem
    assert [x.id for x in r["new"]] == [novo.id]
    assert [x.id for x in r["paused"]] == [pausado.id]
    assert [x.id for x in r["scaled"]] == [escalado.id]
    s = r["scaled"][0]
    assert (s.from_active_ads, s.to_active_ads, s.delta) == (2, 5, 3)
    assert s.page.id == p.id and s.creative_key == escalado.creative_key
    assert antigo_pausado.id not in [x.id for x in r["paused"]]
    assert de_outro.id not in [x.id for x in r["new"] + r["scaled"]]


def test_diff_janela_de_7_dias_usa_o_snapshot_mais_antigo_da_janela(db_session):
    c = _competitor(db_session)
    p = _page(db_session, c)
    cr = _creative(db_session, p, active_ads=6, first_seen_at=AGORA - timedelta(days=3))
    # nenhum snapshot em hoje-7: vale o mais antigo dentro da janela (há 3 dias)
    _snap(db_session, cr, HOJE - timedelta(days=3), 2)
    _snap(db_session, cr, HOJE - timedelta(days=1), 4)
    _snap(db_session, cr, HOJE, 6)
    # só um snapshot: não dá para comparar
    sozinho = _creative(db_session, p, active_ads=5)
    _snap(db_session, sozinho, HOJE, 5)
    db_session.commit()

    r7 = competitor_diff(db_session, c.id, 7, AGORA)
    assert [(x.id, x.from_active_ads, x.to_active_ads) for x in r7["scaled"]] == [(cr.id, 2, 6)]
    assert [x.id for x in r7["new"]] == [cr.id]
    # em 1 dia, a base é o snapshot de ontem (4)
    r1 = competitor_diff(db_session, c.id, 1, AGORA)
    assert [(x.from_active_ads, x.to_active_ads) for x in r1["scaled"]] == [(4, 6)]
    assert r1["new"] == []


def test_diff_concorrente_sem_paginas(db_session):
    c = _competitor(db_session)
    db_session.commit()
    r = competitor_diff(db_session, c.id, 7, AGORA)
    assert (r["new"], r["paused"], r["scaled"]) == ([], [], [])
