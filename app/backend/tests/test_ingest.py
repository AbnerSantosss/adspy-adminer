"""Testes de ingest/upsert.py e das tarefas collect_keyword / collect_page (sem internet)."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select

from adspy.collector import base
from adspy.collector.base import CollectResult
from adspy.collector.fixture import FixtureCollector
from adspy.collector.parse import iter_fixture, parse_many
from adspy.config import settings
from adspy.ingest import tasks
from adspy.ingest.upsert import ingest_ads, ingest_run
from adspy.jobs import scheduler
from adspy.models import (
    Ad,
    CollectRun,
    Creative,
    CreativeSnapshot,
    Job,
    Keyword,
    LandingPage,
    MediaAsset,
    Page,
    Product,
)

FIXTURES = Path(__file__).parent / "fixtures"
HOJE = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def raws_br():
    return list(iter_fixture(FIXTURES / "ads-br-501.jsonl"))


@pytest.fixture(scope="module")
def raws_pagina():
    return list(iter_fixture(FIXTURES / "page-varejo-original-42.jsonl"))


def contagens(s) -> dict[str, int]:
    return {
        "pages": s.scalar(select(func.count()).select_from(Page)),
        "creatives": s.scalar(select(func.count()).select_from(Creative)),
        "ads": s.scalar(select(func.count()).select_from(Ad)),
        "snapshots": s.scalar(select(func.count()).select_from(CreativeSnapshot)),
        "media": s.scalar(select(func.count()).select_from(MediaAsset)),
        "landing_pages": s.scalar(select(func.count()).select_from(LandingPage)),
        "products": s.scalar(select(func.count()).select_from(Product)),
        "jobs": s.scalar(select(func.count()).select_from(Job)),
    }


def jobs_thumb(s) -> int:
    return s.scalar(select(func.count()).select_from(Job).where(Job.kind == "fetch_thumb"))


def jobs_enrich(s) -> int:
    return s.scalar(select(func.count()).select_from(Job).where(Job.kind == "enrich_landing"))


def jobs_sens(s) -> int:
    return s.scalar(
        select(func.count()).select_from(Job).where(Job.kind == "classify_sensitive")
    )


# --------------------------------------------------------------------------- upsert


def test_ingestao_dos_501_anuncios_bate_com_a_classificacao(db_session, raws_br):
    stats = ingest_ads(db_session, raws_br, country="BR", now=HOJE)
    registros = parse_many(raws_br)

    n_criativos = len({r.creative_key for r in registros})
    assert stats.ads_seen == 501 and stats.ads_new == 501 and stats.ads_skipped == 0
    assert stats.creatives_new == n_criativos
    c = contagens(db_session)
    assert c["ads"] == 501
    assert c["creatives"] == n_criativos
    assert c["snapshots"] == n_criativos  # uma foto do dia por criativo
    assert c["pages"] == len({r.page_id for r in registros})

    # destino por anúncio (mesmos números de test_destination: site 104, whatsapp 217...)
    por_destino = Counter(
        db_session.execute(
            select(Creative.destination).join(Ad, Ad.creative_id == Creative.id)
        ).scalars()
    )
    print(f"\ndestino por anúncio: {dict(por_destino)}")
    assert 200 <= por_destino["whatsapp"] <= 235
    assert 120 <= por_destino["social"] <= 140
    assert 30 <= por_destino["app"] <= 45
    assert 70 <= por_destino["site"] <= 115
    assert por_destino["sem_link"] <= 20

    qualificados = db_session.scalar(
        select(func.count())
        .select_from(Ad)
        .join(Creative, Ad.creative_id == Creative.id)
        .where(Creative.qualified.is_(True))
    )
    assert qualificados == stats.ads_qualified
    assert 60 <= qualificados <= 100
    # nenhum DPA qualificado
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(Creative)
            .where(Creative.qualified.is_(True), Creative.display_format == "DPA")
        )
        == 0
    )


def test_funil_e_miniaturas_so_para_qualificados(db_session, raws_br):
    ingest_ads(db_session, raws_br, country="BR", now=HOJE)
    qualificados = db_session.scalar(
        select(func.count()).select_from(Creative).where(Creative.qualified.is_(True))
    )
    sem_funil = db_session.scalar(
        select(func.count())
        .select_from(Creative)
        .where(Creative.qualified.is_(True), Creative.landing_page_id.is_(None))
    )
    nao_qualificado_com_funil = db_session.scalar(
        select(func.count())
        .select_from(Creative)
        .where(Creative.qualified.is_(False), Creative.landing_page_id.isnot(None))
    )
    assert qualificados > 0 and sem_funil == 0 and nao_qualificado_com_funil == 0
    c = contagens(db_session)
    assert 0 < c["products"] <= c["landing_pages"] <= qualificados
    # miniatura: só de criativos qualificados (ou acompanhados por nicho sensível, plano v5),
    # com a origem preenchida e à espera de download
    assets = db_session.execute(
        select(MediaAsset, Creative.qualified | Creative.sens_tracked).join(
            Creative, MediaAsset.creative_id == Creative.id
        )
    ).all()
    assert assets and all(q for _, q in assets)
    assert all(
        a.kind == "thumb" and a.position == 0 and a.status == "pending" and a.source_url
        for a, _ in assets
    )
    # uma tarefa fetch_thumb por miniatura, com o contrato combinado
    jobs = db_session.execute(select(Job).where(Job.kind == "fetch_thumb")).scalars().all()
    assert len(jobs) == len(assets)
    ids = {a.id for a, _ in assets}
    assert {j.payload["media_asset_id"] for j in jobs} == ids
    assert all(
        j.queue == "media" and j.dedupe_key == f"fetch_thumb:{j.payload['media_asset_id']}"
        for j in jobs
    )


def test_idempotencia_rodar_duas_vezes_nao_muda_nada(db_session, raws_br):
    ingest_ads(db_session, raws_br, country="BR", now=HOJE)
    antes = contagens(db_session)
    # além das miniaturas, uma enrich_landing por página de destino pendente (F3-01) e uma
    # classify_sensitive por lote com criativo novo (plano v5)
    assert jobs_thumb(db_session) > 0
    assert jobs_enrich(db_session) == antes["landing_pages"]
    assert jobs_sens(db_session) > 0
    assert antes["jobs"] == (
        jobs_thumb(db_session) + jobs_enrich(db_session) + jobs_sens(db_session)
    )

    segunda = ingest_ads(db_session, raws_br, country="BR", now=HOJE + timedelta(hours=1))
    assert contagens(db_session) == antes
    assert segunda.ads_seen == 501
    assert segunda.ads_new == 0 and segunda.creatives_new == 0 and segunda.pages_new == 0
    assert segunda.thumbs_enqueued == 0
    assert segunda.sens_enqueued == 0


def test_miniatura_baixada_nao_e_enfileirada_de_novo_mas_expirada_sim(db_session, raws_br):
    ingest_ads(db_session, raws_br[:60], country="BR", now=HOJE)
    assets = db_session.execute(select(MediaAsset).order_by(MediaAsset.id)).scalars().all()
    assert len(assets) >= 2
    ok, expirado = assets[0], assets[1]
    ok.status, ok.path = "ok", "thumbs/x.webp"
    expirado.status = "expired"
    db_session.execute(Job.__table__.delete())  # como se o worker já tivesse processado
    db_session.commit()

    stats = ingest_ads(db_session, raws_br[:60], country="BR", now=HOJE + timedelta(days=1))
    db_session.refresh(ok)
    db_session.refresh(expirado)
    assert ok.status == "ok" and ok.path == "thumbs/x.webp"
    assert expirado.status == "pending"
    jobs = db_session.execute(select(Job).where(Job.kind == "fetch_thumb")).scalars().all()
    ids = {j.payload["media_asset_id"] for j in jobs}
    assert expirado.id in ids and ok.id not in ids
    assert stats.thumbs_enqueued == len(jobs)


def test_pagina_varejo_original_tem_4_criativos_e_42_anuncios(db_session, raws_pagina):
    stats = ingest_ads(db_session, raws_pagina, country="BR", now=HOJE)
    criativos = db_session.execute(select(Creative)).scalars().all()
    assert len(criativos) == 4 and stats.creatives_new == 4
    assert sorted(c.active_ads for c in criativos) == [3, 10, 12, 17]
    assert sum(c.active_ads for c in criativos) == 42
    assert all(c.peak_active_ads == c.active_ads for c in criativos)
    assert db_session.scalar(select(func.count()).select_from(Ad)) == 42
    snaps = db_session.execute(select(CreativeSnapshot)).scalars().all()
    assert sorted(s.active_ads for s in snaps) == [3, 10, 12, 17]
    assert all(s.is_active for s in snaps)
    assert db_session.scalar(select(func.count()).select_from(Page)) == 1


def test_pico_so_sobe_e_snapshot_do_dia_e_atualizado(db_session, raws_pagina):
    ingest_ads(db_session, raws_pagina, country="BR", now=HOJE)
    maior = db_session.execute(select(Creative).where(Creative.active_ads == 17)).scalar_one()

    # mesmo dia, mas só os anúncios de um grupo e com collation_count menor
    do_grupo = [a for a in raws_pagina if a.get("collation_id") == maior.creative_key]
    reduzido = [{**a, "collation_count": 5} for a in do_grupo]
    ingest_ads(db_session, reduzido, country="BR", now=HOJE + timedelta(hours=2))
    db_session.refresh(maior)
    assert maior.active_ads == 5 and maior.peak_active_ads == 17
    snap = db_session.get(CreativeSnapshot, (maior.id, HOJE.date()))
    assert snap.active_ads == 5
    assert db_session.scalar(select(func.count()).select_from(CreativeSnapshot)) == 4

    # outro dia: nova foto, a anterior fica
    ingest_ads(db_session, reduzido, country="BR", now=HOJE + timedelta(days=1))
    assert db_session.scalar(select(func.count()).select_from(CreativeSnapshot)) == 5


def test_paises_unidos_e_palavra_chave_nao_promove_pagina(db_session, raws_pagina):
    ingest_ads(db_session, raws_pagina, country="BR", now=HOJE)
    ingest_ads(db_session, raws_pagina, country="us", now=HOJE)
    assert all(c.countries == ["BR", "US"] for c in db_session.execute(select(Creative)).scalars())
    pagina = db_session.execute(select(Page)).scalar_one()
    assert pagina.tracking == "none" and pagina.home_country == "BR"
    assert pagina.name and pagina.next_collect_at is None


def test_anuncio_sem_id_e_pulado(db_session, raws_pagina):
    ruins = [{"snapshot": {}}, {"ad_archive_id": "9"}]
    stats = ingest_ads(db_session, [*raws_pagina[:3], *ruins], country="BR", now=HOJE)
    assert stats.ads_seen == 5 and stats.ads_skipped == 2
    assert db_session.scalar(select(func.count()).select_from(Ad)) == 3


# --------------------------------------------------------------------------- tarefas


@pytest.fixture
def liberado(monkeypatch):
    """Janela aberta o dia todo, orçamento folgado e coletor falso (sem pausa entre coletas)."""
    monkeypatch.setattr(settings, "collect_window", "00:00-24:00")
    monkeypatch.setattr(settings, "collect_daily_ad_budget", 15000)
    monkeypatch.setattr(settings, "collector", "fixture")
    monkeypatch.setattr(base.settings, "collector", "fixture")


def _keyword(s, **kw) -> Keyword:
    k = Keyword(term="frete grátis", country="BR", language="pt", max_ads=500, **kw)
    s.add(k)
    s.commit()
    return k


def test_handler_collect_keyword_enche_o_banco_e_atualiza_a_palavra(db_session, liberado):
    kw = _keyword(db_session)
    tasks.collect_keyword(db_session, {"keyword_id": kw.id})

    run = db_session.execute(select(CollectRun)).scalar_one()
    assert run.kind == "keyword" and run.keyword_id == kw.id and run.country == "BR"
    assert run.status == "ok" and run.complete is True and run.error is None
    assert run.ads_seen == 500 and run.ads_new == 500 and 0 < run.ads_qualified < 500
    assert run.finished_at is not None

    db_session.refresh(kw)
    assert kw.last_run_at is not None
    assert kw.ads_seen_total == 500 and kw.ads_qualified_total == run.ads_qualified
    assert timedelta(hours=23) < kw.next_run_at - kw.last_run_at <= timedelta(hours=24, minutes=1)
    assert db_session.scalar(select(func.count()).select_from(Ad)) == 500
    assert scheduler.get_setting(db_session, scheduler.BUDGET_USED_KEY)["ads"] == 500


def test_handler_repetido_nao_muda_as_contagens(db_session, liberado):
    kw = _keyword(db_session)
    tasks.collect_keyword(db_session, {"keyword_id": kw.id})
    antes = contagens(db_session)
    tasks.collect_keyword(db_session, {"keyword_id": kw.id})
    assert contagens(db_session) == antes
    runs = db_session.execute(select(CollectRun).order_by(CollectRun.id)).scalars().all()
    assert [r.status for r in runs] == ["ok", "ok"]
    assert runs[1].ads_new == 0 and runs[1].ads_seen == 500
    db_session.refresh(kw)
    assert kw.ads_seen_total == 1000  # o acumulado conta o que foi lido, não o que é novo


def test_handler_collect_page_coleta_completa(db_session, liberado, raws_pagina):
    pagina = Page(page_id=str(raws_pagina[0]["page_id"]), name="Varejo Original", tracking="watch")
    db_session.add(pagina)
    db_session.commit()
    tasks.collect_page(db_session, {"page_id": pagina.id})

    run = db_session.execute(select(CollectRun)).scalar_one()
    assert run.kind == "page" and run.page_id == pagina.id
    assert run.status == "ok" and run.complete is True and run.ads_seen == 42
    db_session.refresh(pagina)
    assert pagina.last_complete_collect_at is not None
    assert pagina.next_collect_at > pagina.last_complete_collect_at
    assert sum(c.active_ads for c in db_session.execute(select(Creative)).scalars()) == 42
    assert pagina.tracking == "watch"  # a coleta não mexe na promoção


class _Coletor:
    def __init__(self, resultado: CollectResult | Exception):
        self.resultado = resultado

    def collect_keyword(self, term, country, max_ads):
        if isinstance(self.resultado, Exception):
            raise self.resultado
        return self.resultado

    collect_page = collect_keyword


def test_bloqueio_pausa_6h_e_depois_24h(db_session, liberado, monkeypatch):
    monkeypatch.setattr(tasks, "get_collector", lambda: _Coletor(CollectResult(blocked=True)))
    agora = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)
    monkeypatch.setattr(tasks, "_now", lambda: agora)
    kw = _keyword(db_session)

    tasks.collect_keyword(db_session, {"keyword_id": kw.id})
    run = db_session.execute(select(CollectRun)).scalar_one()
    assert run.status == "blocked" and run.complete is False and "pausadas" in run.error
    assert scheduler.get_paused_until(db_session) == agora + timedelta(hours=6)
    db_session.refresh(kw)
    assert kw.next_run_at == agora + timedelta(hours=6)

    # depois da pausa, um segundo bloqueio no mesmo dia: 24 h
    depois = agora + timedelta(hours=7)
    monkeypatch.setattr(tasks, "_now", lambda: depois)
    tasks.collect_keyword(db_session, {"keyword_id": kw.id})
    assert scheduler.get_paused_until(db_session) == depois + timedelta(hours=24)


def test_com_pausa_ativa_a_tarefa_nao_coleta(db_session, liberado, monkeypatch):
    agora = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)
    monkeypatch.setattr(tasks, "_now", lambda: agora)
    ate = agora + timedelta(hours=3)
    scheduler.set_paused_until(db_session, ate)
    kw = _keyword(db_session)

    tasks.collect_keyword(db_session, {"keyword_id": kw.id})
    # a coleta manual também respeita a pausa
    tasks.collect_keyword(db_session, {"keyword_id": kw.id, "manual": True})
    assert db_session.scalar(select(func.count()).select_from(CollectRun)) == 0
    db_session.refresh(kw)
    assert kw.next_run_at == ate


def test_fora_da_janela_so_a_coleta_manual_roda(db_session, liberado, monkeypatch):
    monkeypatch.setattr(settings, "collect_window", "08:00-09:00")
    agora = datetime(2026, 10, 5, 15, 0, tzinfo=UTC)  # 12:00 em São Paulo
    monkeypatch.setattr(tasks, "_now", lambda: agora)
    kw = _keyword(db_session)

    tasks.collect_keyword(db_session, {"keyword_id": kw.id})
    assert db_session.scalar(select(func.count()).select_from(CollectRun)) == 0
    db_session.refresh(kw)
    assert kw.next_run_at == agora  # volta a ficar vencida para o agendador

    tasks.collect_keyword(db_session, {"keyword_id": kw.id, "manual": True})
    assert db_session.scalar(select(func.count()).select_from(CollectRun)) == 1


def test_falha_do_coletor_vira_run_com_erro_e_tenta_de_novo_em_1h(
    db_session, liberado, monkeypatch
):
    monkeypatch.setattr(tasks, "get_collector", lambda: _Coletor(RuntimeError("navegador caiu")))
    kw = _keyword(db_session)
    tasks.collect_keyword(db_session, {"keyword_id": kw.id})  # não levanta

    run = db_session.execute(select(CollectRun)).scalar_one()
    assert run.status == "error" and run.ads_seen == 0 and "navegador caiu" in run.error
    assert run.finished_at is not None
    db_session.refresh(kw)
    assert kw.last_run_at is None
    assert kw.next_run_at - run.started_at <= timedelta(hours=1, seconds=5)
    assert scheduler.get_paused_until(db_session) is None


def test_pagina_incompleta_fica_partial(db_session, liberado, monkeypatch, raws_pagina):
    parcial = CollectResult(ads=raws_pagina[:10], complete=False)
    monkeypatch.setattr(tasks, "get_collector", lambda: _Coletor(parcial))
    pagina = Page(page_id=str(raws_pagina[0]["page_id"]), name="x", tracking="watch")
    db_session.add(pagina)
    db_session.commit()
    tasks.collect_page(db_session, {"page_id": pagina.id})
    run = db_session.execute(select(CollectRun)).scalar_one()
    assert run.status == "partial" and run.complete is False and run.ads_seen == 10
    db_session.refresh(pagina)
    assert pagina.last_complete_collect_at is None


def test_ingest_run_preenche_contadores_da_execucao(db_session):
    run = CollectRun(kind="page", country="BR")
    db_session.add(run)
    db_session.commit()
    resultado = FixtureCollector(FIXTURES).collect_page("1", "BR")
    stats = ingest_run(db_session, run, resultado, now=HOJE)
    assert (run.ads_seen, run.ads_new) == (42, 42) == (stats.ads_seen, stats.ads_new)
