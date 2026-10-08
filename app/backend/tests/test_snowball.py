"""Bola de neve (enrich/snowball.py) e coleta de páginas `watch` com país ALL."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select

from adspy.collector import base
from adspy.collector.base import CollectResult
from adspy.collector.parse import iter_fixture
from adspy.config import settings
from adspy.enrich.snowball import maybe_promote_page
from adspy.ingest import tasks
from adspy.jobs.scheduler import set_setting
from adspy.models import Creative, LandingPage, Page

AGORA = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)
FIXTURES = Path(__file__).parent / "fixtures"


def mk_page(s, n: int, tracking="none", priority=0, **kw) -> Page:
    p = Page(page_id=f"pg{n}", name=f"Página {n}", tracking=tracking, priority=priority, **kw)
    s.add(p)
    s.flush()
    return p


def mk_landing(s, n=1, **kw) -> LandingPage:
    lp = LandingPage(
        url_key=f"loja{n}.com/p", first_url=f"https://loja{n}.com/p", domain=f"loja{n}.com", **kw
    )
    s.add(lp)
    s.flush()
    return lp


def mk_creative(s, page: Page, n: int, *, ativo=True, qualificado=True) -> Creative:
    c = Creative(
        creative_key=f"ck{page.id}-{n}",
        page_id=page.id,
        display_format="IMAGE",
        destination="landing",
        is_active=ativo,
        qualified=qualificado,
    )
    s.add(c)
    s.flush()
    return c


def test_promove_none_para_auto_com_intervalo_padrao(db_session):
    p, lp = mk_page(db_session, 1), mk_landing(db_session, checkout="Yampi")
    assert maybe_promote_page(db_session, p, lp, AGORA, 150) is True
    assert p.tracking == "auto"
    assert p.collect_interval_h == 24 and p.next_collect_at == AGORA


def test_intervalo_vem_da_configuracao(db_session):
    set_setting(db_session, "collect_default_interval_h", 12)
    p, lp = mk_page(db_session, 1), mk_landing(db_session, store_platform="Shopify")
    maybe_promote_page(db_session, p, lp, AGORA, 150)
    assert p.collect_interval_h == 12


@pytest.mark.parametrize("campo", ["checkout", "info_platform", "store_platform"])
def test_qualquer_sinal_de_funil_promove(db_session, campo):
    p, lp = mk_page(db_session, 1), mk_landing(db_session, **{campo: "X"})
    assert maybe_promote_page(db_session, p, lp, AGORA, 150) is True


def test_sem_funil_nao_promove_nem_com_player_ou_pixel(db_session):
    p = mk_page(db_session, 1)
    lp = mk_landing(db_session, vsl_player="VTurb", pixels={"meta": True})
    assert maybe_promote_page(db_session, p, lp, AGORA, 150) is False
    assert p.tracking == "none" and p.next_collect_at is None


def test_watch_e_auto_nao_sao_tocadas(db_session):
    lp = mk_landing(db_session, checkout="Yampi")
    w = mk_page(db_session, 1, tracking="watch", collect_interval_h=6)
    a = mk_page(db_session, 2, tracking="auto", collect_interval_h=48)
    assert maybe_promote_page(db_session, w, lp, AGORA, 150) is False
    assert maybe_promote_page(db_session, a, lp, AGORA, 150) is False
    assert (w.tracking, w.collect_interval_h) == ("watch", 6)
    assert (a.tracking, a.collect_interval_h) == ("auto", 48)


def test_teto_cheio_a_pior_sem_criativo_qualificado_sai(db_session):
    lp = mk_landing(db_session, checkout="Yampi")
    boa = mk_page(db_session, 1, tracking="auto", priority=90)
    media = mk_page(db_session, 2, tracking="auto", priority=10)
    pior = mk_page(db_session, 3, tracking="auto", priority=1)
    for pg in (boa, media, pior):
        mk_creative(db_session, pg, 1, qualificado=False)
    nova = mk_page(db_session, 9)

    assert maybe_promote_page(db_session, nova, lp, AGORA, 3) is True
    assert nova.tracking == "auto"
    assert pior.tracking == "none" and pior.next_collect_at is None
    assert boa.tracking == "auto" and media.tracking == "auto"


def test_teto_cheio_protege_pagina_com_criativo_ativo_qualificado(db_session):
    lp = mk_landing(db_session, checkout="Yampi")
    protegida = mk_page(db_session, 1, tracking="auto", priority=0)  # pior nota, mas protegida
    mk_creative(db_session, protegida, 1, ativo=True, qualificado=True)
    sacrificavel = mk_page(db_session, 2, tracking="auto", priority=50)
    mk_creative(db_session, sacrificavel, 1, ativo=False, qualificado=True)  # inativo não protege
    nova = mk_page(db_session, 9)

    assert maybe_promote_page(db_session, nova, lp, AGORA, 2) is True
    assert protegida.tracking == "auto"
    assert sacrificavel.tracking == "none"


def test_teto_cheio_sem_candidata_nao_promove_e_registra_no_log(db_session, caplog):
    lp = mk_landing(db_session, checkout="Yampi")
    for n in (1, 2):
        pg = mk_page(db_session, n, tracking="auto", priority=n)
        mk_creative(db_session, pg, 1)
    nova = mk_page(db_session, 9)
    with caplog.at_level("INFO", logger="adspy.enrich.snowball"):
        assert maybe_promote_page(db_session, nova, lp, AGORA, 2) is False
    assert nova.tracking == "none"
    assert "nenhuma pode sair" in caplog.text
    assert db_session.query(Page).filter(Page.tracking == "auto").count() == 2


def test_watch_nao_conta_para_o_teto_nem_sai(db_session):
    lp = mk_landing(db_session, checkout="Yampi")
    mk_page(db_session, 1, tracking="watch", priority=0)
    mk_page(db_session, 2, tracking="watch", priority=0)
    nova = mk_page(db_session, 9)
    assert maybe_promote_page(db_session, nova, lp, AGORA, 1) is True
    assert nova.tracking == "auto"


# --------------------------------------------------------------------------- coleta watch


@pytest.fixture
def liberado(monkeypatch):
    monkeypatch.setattr(settings, "collect_window", "00:00-24:00")
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 15000)
    monkeypatch.setattr(settings, "collector", "fixture")
    monkeypatch.setattr(base.settings, "collector", "fixture")
    monkeypatch.setattr(tasks, "_pausa_entre_coletas", lambda: None)


class _Espiao:
    def __init__(self, ads):
        self.ads = ads
        self.paises: list[str] = []

    def collect_page(self, page_id, country, max_ads):
        self.paises.append(country)
        return CollectResult(ads=self.ads, complete=True)


@pytest.fixture(scope="module")
def raws_pagina():
    return list(iter_fixture(FIXTURES / "page-varejo-original-42.jsonl"))


def test_pagina_watch_coleta_com_all_e_nao_polui_os_paises(
    db_session, liberado, monkeypatch, raws_pagina
):
    espiao = _Espiao(raws_pagina)
    monkeypatch.setattr(tasks, "get_collector", lambda: espiao)
    pg = Page(page_id=str(raws_pagina[0]["page_id"]), name="Concorrente", tracking="watch")
    db_session.add(pg)
    db_session.commit()

    tasks.collect_page(db_session, {"page_id": pg.id})

    assert espiao.paises == ["ALL"]
    db_session.refresh(pg)
    assert pg.home_country is None
    criativos = db_session.execute(select(Creative)).scalars().all()
    assert criativos and all("ALL" not in (c.countries or []) for c in criativos)


@pytest.mark.parametrize(
    "tracking,home,esperado",
    [("auto", "MX", "MX"), ("auto", None, "BR"), ("none", None, "BR"), ("watch", "MX", "ALL")],
)
def test_pais_da_coleta_por_tipo_de_acompanhamento(
    db_session, liberado, monkeypatch, raws_pagina, tracking, home, esperado
):
    espiao = _Espiao([])
    monkeypatch.setattr(tasks, "get_collector", lambda: espiao)
    pg = Page(page_id="777", name="x", tracking=tracking, home_country=home)
    db_session.add(pg)
    db_session.commit()
    tasks.collect_page(db_session, {"page_id": pg.id})
    assert espiao.paises == [esperado]
