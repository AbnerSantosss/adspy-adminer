"""Prova de pausa (plano-backend §7.5) e enfileiramento de `score_creatives` ao fim da coleta."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from adspy.collector import base
from adspy.collector.base import CollectResult
from adspy.collector.parse import iter_fixture
from adspy.config import settings
from adspy.ingest import tasks
from adspy.ingest.upsert import (
    apply_pause_proof,
    ingest_ads,
    seen_creative_keys,
)
from adspy.jobs.scheduler import local_day
from adspy.models import Ad, CollectRun, Creative, CreativeSnapshot, Job, Keyword, Page

FIXTURES = Path(__file__).parent / "fixtures"
DIA1 = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)
DIA2 = DIA1 + timedelta(days=1)


@pytest.fixture(scope="module")
def raws():
    return list(iter_fixture(FIXTURES / "page-varejo-original-42.jsonl"))


@pytest.fixture
def liberado(monkeypatch):
    monkeypatch.setattr(settings, "collect_window", "00:00-24:00")
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 15000)
    monkeypatch.setattr(settings, "collector", "fixture")
    monkeypatch.setattr(base.settings, "collector", "fixture")


class _Coletor:
    def __init__(self, resultado: CollectResult):
        self.resultado = resultado

    def collect_keyword(self, term, country, max_ads):
        return self.resultado

    collect_page = collect_keyword


def _so_dos_criativos(raws, chaves: set[str]) -> list[dict]:
    return [r for r in raws if seen_creative_keys([r]) <= chaves]


def _pagina_ingerida(db_session, raws) -> tuple[Page, list[Creative]]:
    ingest_ads(db_session, raws, country="BR", now=DIA1)
    pagina = db_session.execute(select(Page)).scalar_one()
    criativos = db_session.execute(select(Creative).order_by(Creative.active_ads)).scalars().all()
    return pagina, list(criativos)


def _run(db_session, pagina: Page) -> CollectRun:
    run = CollectRun(kind="page", page_id=pagina.id, country="BR", status="ok", complete=True)
    db_session.add(run)
    db_session.flush()
    return run


# --------------------------------------------------------------------------- função pura


def test_coleta_completa_pausa_o_que_sumiu(db_session, raws):
    pagina, criativos = _pagina_ingerida(db_session, raws)
    sumiu = criativos[0]  # o menor (3 anúncios)
    vistos = {c.creative_key for c in criativos[1:]}
    run = _run(db_session, pagina)

    n = apply_pause_proof(db_session, pagina, vistos, run, DIA2)
    db_session.commit()

    assert n == 1
    db_session.refresh(sumiu)
    assert sumiu.is_active is False
    assert sumiu.inactive_since == local_day(DIA2)
    assert sumiu.active_ads == 3  # última contagem conhecida
    for c in criativos[1:]:
        db_session.refresh(c)
        assert c.is_active is True
    anuncios = db_session.execute(select(Ad).where(Ad.creative_id == sumiu.id)).scalars().all()
    assert anuncios and not any(a.is_active for a in anuncios)
    foto = db_session.get(CreativeSnapshot, (sumiu.id, local_day(DIA2)))
    assert foto.is_active is False and foto.active_ads == 0
    # o dia anterior não é tocado
    assert db_session.get(CreativeSnapshot, (sumiu.id, local_day(DIA1))).is_active is True
    assert run.status == "ok" and run.complete is True and run.error is None
    assert pagina.last_complete_collect_at == DIA2


def test_coleta_completa_que_viu_tudo_nao_pausa_nada(db_session, raws):
    pagina, criativos = _pagina_ingerida(db_session, raws)
    run = _run(db_session, pagina)
    todos = {c.creative_key for c in criativos}
    assert apply_pause_proof(db_session, pagina, todos, run, DIA2) == 0
    assert pagina.last_complete_collect_at == DIA2
    assert all(c.is_active for c in criativos)


def test_trava_dos_50_por_cento_nao_pausa_em_massa(db_session, raws):
    pagina, criativos = _pagina_ingerida(db_session, raws)  # 4 ativos conhecidos
    run = _run(db_session, pagina)
    vistos = {criativos[-1].creative_key}  # 1 de 4 = 25%

    n = apply_pause_proof(db_session, pagina, vistos, run, DIA2)
    db_session.commit()

    assert n == 0
    for c in criativos:
        db_session.refresh(c)
        assert c.is_active is True and c.inactive_since is None
    assert run.status == "partial" and run.complete is False
    assert "menos de 50%" in run.error and "Nada foi pausado" in run.error
    assert pagina.last_complete_collect_at is None


def test_exatamente_50_por_cento_ainda_pausa(db_session, raws):
    pagina, criativos = _pagina_ingerida(db_session, raws)
    run = _run(db_session, pagina)
    vistos = {c.creative_key for c in criativos[2:]}  # 2 de 4 = 50%: a trava é só abaixo disso
    assert apply_pause_proof(db_session, pagina, vistos, run, DIA2) == 2
    assert run.status == "ok" and run.complete is True


def test_pagina_com_menos_de_4_ativos_nao_tem_trava_dos_50(db_session, raws):
    ingest_ads(db_session, raws, country="BR", now=DIA1)
    tres = list(db_session.execute(select(Creative).order_by(Creative.id)).scalars())[:3]
    # recria o cenário com 3 ativos: o quarto já estava pausado
    quarto = db_session.execute(
        select(Creative).where(Creative.id.notin_([c.id for c in tres]))
    ).scalar_one()
    quarto.is_active = False
    db_session.commit()
    pagina = db_session.execute(select(Page)).scalar_one()
    run = _run(db_session, pagina)

    assert apply_pause_proof(db_session, pagina, {tres[0].creative_key}, run, DIA2) == 2
    assert run.status == "ok" and run.complete is True


def test_nenhum_criativo_visto_trava(db_session, raws):
    pagina, criativos = _pagina_ingerida(db_session, raws)
    run = _run(db_session, pagina)
    assert apply_pause_proof(db_session, pagina, set(), run, DIA2) == 0
    assert run.status == "partial" and run.complete is False
    assert "nenhum dos 4" in run.error
    assert all(c.is_active for c in criativos)


def test_campeao_pausado_vira_ex_campeao_e_guarda_o_pico(db_session, raws):
    pagina, criativos = _pagina_ingerida(db_session, raws)
    campeao, outro = criativos[0], criativos[1]
    campeao.badge, campeao.peak_badge = "campeao", "campeao"
    outro.badge, outro.peak_badge = "validado", "validado"
    db_session.commit()
    run = _run(db_session, pagina)
    vistos = {c.creative_key for c in criativos[2:]}
    assert apply_pause_proof(db_session, pagina, vistos, run, DIA2) == 2
    db_session.commit()
    db_session.refresh(campeao)
    db_session.refresh(outro)
    assert (campeao.badge, campeao.peak_badge) == ("ex_campeao", "campeao")
    assert (outro.badge, outro.peak_badge) == ("validado", "validado")


# --------------------------------------------------------------------------- pelas tarefas


def _pagina_watch(db_session, raws) -> Page:
    pagina = Page(page_id=str(raws[0]["page_id"]), name="Varejo Original", tracking="watch")
    db_session.add(pagina)
    db_session.commit()
    return pagina


def _coleta_pagina(db_session, monkeypatch, pagina, resultado, agora):
    monkeypatch.setattr(tasks, "get_collector", lambda: _Coletor(resultado))
    monkeypatch.setattr(tasks, "_now", lambda: agora)
    tasks.collect_page(db_session, {"page_id": pagina.id})
    db_session.expire_all()
    return db_session.execute(select(CollectRun).order_by(CollectRun.id.desc())).scalars().first()


def test_coleta_por_palavra_chave_nunca_pausa(db_session, liberado, monkeypatch, raws):
    pagina, criativos = _pagina_ingerida(db_session, raws)
    kw = Keyword(term="frete grátis", country="BR", language="pt", max_ads=500)
    db_session.add(kw)
    db_session.commit()
    so_um = _so_dos_criativos(raws, {criativos[-1].creative_key})
    monkeypatch.setattr(
        tasks, "get_collector", lambda: _Coletor(CollectResult(ads=so_um, complete=True))
    )
    monkeypatch.setattr(tasks, "_now", lambda: DIA2)
    tasks.collect_keyword(db_session, {"keyword_id": kw.id})
    db_session.expire_all()
    assert all(c.is_active for c in db_session.execute(select(Creative)).scalars())
    run = db_session.execute(select(CollectRun)).scalar_one()
    assert run.kind == "keyword" and run.status == "ok"


def test_coleta_completa_de_pagina_pausa_o_que_sumiu(db_session, liberado, monkeypatch, raws):
    pagina = _pagina_watch(db_session, raws)
    completa = CollectResult(ads=raws, complete=True)
    c1 = _coleta_pagina(db_session, monkeypatch, pagina, completa, DIA1)
    assert c1.status == "ok" and c1.complete is True
    criativos = list(db_session.execute(select(Creative).order_by(Creative.active_ads)).scalars())
    sumiu = criativos[0]
    resto = _so_dos_criativos(raws, {c.creative_key for c in criativos[1:]})

    run = _coleta_pagina(
        db_session, monkeypatch, pagina, CollectResult(ads=resto, complete=True), DIA2
    )
    assert run.status == "ok" and run.complete is True and run.error is None
    sumiu = db_session.get(Creative, sumiu.id)
    assert sumiu.is_active is False and sumiu.inactive_since == local_day(DIA2)
    pagina = db_session.get(Page, pagina.id)
    assert pagina.last_complete_collect_at == DIA2


def test_coleta_parcial_de_pagina_nao_pausa(db_session, liberado, monkeypatch, raws):
    pagina = _pagina_watch(db_session, raws)
    _coleta_pagina(db_session, monkeypatch, pagina, CollectResult(ads=raws, complete=True), DIA1)
    um = _so_dos_criativos(
        raws, {db_session.execute(select(Creative.creative_key).limit(1)).scalar_one()}
    )
    parcial = CollectResult(ads=um, complete=False)
    run = _coleta_pagina(db_session, monkeypatch, pagina, parcial, DIA2)
    assert run.status == "partial" and run.complete is False
    assert all(c.is_active for c in db_session.execute(select(Creative)).scalars())


def test_trava_pelo_handler_deixa_o_run_partial_e_a_pagina_sem_data_completa(
    db_session, liberado, monkeypatch, raws
):
    pagina = _pagina_watch(db_session, raws)
    _coleta_pagina(db_session, monkeypatch, pagina, CollectResult(ads=raws, complete=True), DIA1)
    primeira = db_session.get(Page, pagina.id).last_complete_collect_at
    assert primeira == DIA1
    um = _so_dos_criativos(
        raws, {db_session.execute(select(Creative.creative_key).limit(1)).scalar_one()}
    )
    completa = CollectResult(ads=um, complete=True)
    run = _coleta_pagina(db_session, monkeypatch, pagina, completa, DIA2)
    assert run.status == "partial" and run.complete is False and "menos de 50%" in run.error
    assert all(c.is_active for c in db_session.execute(select(Creative)).scalars())
    assert db_session.get(Page, pagina.id).last_complete_collect_at == primeira  # não avançou


# --------------------------------------------------------------------------- nota ao fim da coleta


def test_coleta_de_pagina_enfileira_score_creatives_sem_duplicar(
    db_session, liberado, monkeypatch, raws
):
    pagina = _pagina_watch(db_session, raws)
    run = _coleta_pagina(
        db_session, monkeypatch, pagina, CollectResult(ads=raws, complete=True), DIA1
    )
    jobs = db_session.execute(select(Job).where(Job.kind == "score_creatives")).scalars().all()
    assert len(jobs) == 1
    assert (jobs[0].queue, jobs[0].status) == ("compute", "pending")
    assert jobs[0].payload == {"page_id": pagina.id, "run_id": run.id}
    assert jobs[0].dedupe_key == f"score:page:{pagina.id}"

    _coleta_pagina(db_session, monkeypatch, pagina, CollectResult(ads=raws, complete=True), DIA2)
    outros = db_session.execute(select(Job).where(Job.kind == "score_creatives")).scalars().all()
    assert len(outros) == 1  # o anterior ainda está na fila


def test_coleta_por_palavra_chave_enfileira_os_criativos_tocados(
    db_session, liberado, monkeypatch, raws
):
    kw = Keyword(term="frete grátis", country="BR", language="pt", max_ads=500)
    db_session.add(kw)
    db_session.commit()
    monkeypatch.setattr(
        tasks, "get_collector", lambda: _Coletor(CollectResult(ads=raws, complete=True))
    )
    monkeypatch.setattr(tasks, "_now", lambda: DIA1)
    tasks.collect_keyword(db_session, {"keyword_id": kw.id})
    job = db_session.execute(select(Job).where(Job.kind == "score_creatives")).scalar_one()
    ids = sorted(db_session.execute(select(Creative.id)).scalars())
    assert job.queue == "compute" and job.payload["creative_ids"] == ids
    assert job.payload["run_id"] == db_session.execute(select(CollectRun.id)).scalar_one()


def test_execucao_sem_anuncios_nao_enfileira_nota(db_session, liberado, monkeypatch, raws):
    pagina = _pagina_watch(db_session, raws)
    _coleta_pagina(db_session, monkeypatch, pagina, CollectResult(ads=[], complete=False), DIA1)
    assert db_session.execute(select(Job).where(Job.kind == "score_creatives")).first() is None
