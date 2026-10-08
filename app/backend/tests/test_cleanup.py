"""Limpeza de operação (ops/cleanup.py): tarefas antigas e cota de mídia."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from adspy.jobs.handlers import HANDLERS
from adspy.jobs.scheduler import set_setting
from adspy.models import Creative, Job, MediaAsset, Page
from adspy.ops import cleanup

AGORA = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)


def _job(s, status, dias, kind="fetch_thumb") -> Job:
    j = Job(queue="media", kind=kind, status=status, finished_at=AGORA - timedelta(days=dias))
    s.add(j)
    s.flush()
    return j


def _kinds_restantes(s) -> list[int]:
    return sorted(s.execute(select(Job.id)).scalars())


def test_apaga_concluidas_com_mais_de_30_dias_e_falhas_com_mais_de_90(db_session):
    velha_ok = _job(db_session, "done", 31)
    recente_ok = _job(db_session, "done", 29)
    velha_falha = _job(db_session, "failed", 91)
    recente_falha = _job(db_session, "failed", 89)
    db_session.commit()
    r = cleanup.cleanup(db_session, now=AGORA)
    db_session.commit()
    assert (r["done_deleted"], r["failed_deleted"]) == (1, 1)
    assert _kinds_restantes(db_session) == sorted([recente_ok.id, recente_falha.id])
    assert velha_ok.id not in _kinds_restantes(db_session)
    assert velha_falha.id not in _kinds_restantes(db_session)


def test_nunca_apaga_pendente_nem_rodando(db_session):
    p = Job(queue="media", kind="a", status="pending", created_at=AGORA - timedelta(days=200))
    r = Job(queue="media", kind="b", status="running", created_at=AGORA - timedelta(days=200))
    db_session.add_all([p, r])
    db_session.commit()
    res = cleanup.cleanup(db_session, now=AGORA)
    assert res["done_deleted"] == 0 and res["failed_deleted"] == 0
    assert len(_kinds_restantes(db_session)) == 2


def test_prazos_vem_da_tabela_settings(db_session):
    _job(db_session, "done", 10)
    _job(db_session, "failed", 20)
    db_session.commit()
    set_setting(db_session, "cleanup_done_days", 7)
    set_setting(db_session, "cleanup_failed_days", 15)
    r = cleanup.cleanup(db_session, now=AGORA)
    assert (r["done_deleted"], r["failed_deleted"]) == (1, 1)


def test_prazo_invalido_volta_ao_padrao(db_session):
    _job(db_session, "done", 31)
    _job(db_session, "done", 10)
    db_session.commit()
    set_setting(db_session, "cleanup_done_days", "sempre")
    r = cleanup.cleanup(db_session, now=AGORA)
    assert r["done_deleted"] == 1  # usou 30 dias


def test_sem_nada_para_apagar(db_session):
    r = cleanup.cleanup(db_session, now=AGORA)
    assert r["done_deleted"] == 0 and r["failed_deleted"] == 0
    assert r["media_over_limit"] is False


def _video(s, gb: float) -> None:
    pagina = Page(page_id="77", name="Loja")
    s.add(pagina)
    s.flush()
    c = Creative(creative_key="cl1", page_id=pagina.id, display_format="video",
                 destination="site", qualified=True)
    s.add(c)
    s.flush()
    s.add(MediaAsset(creative_id=c.id, kind="video", position=0, status="ok",
                     path="1/1/video-0.mp4", bytes=int(gb * 1024**3)))
    s.commit()


def test_cota_de_midia_estourada_so_avisa_e_nao_apaga_video(db_session):
    _video(db_session, 3)
    set_setting(db_session, "media_policy", {"max_gb": 2})
    r = cleanup.cleanup(db_session, now=AGORA)
    db_session.commit()
    assert r["media_over_limit"] is True
    assert r["media_gb"] == 3.0 and r["media_limit_gb"] == 2.0
    assert db_session.scalar(select(MediaAsset.id)) is not None  # vídeo continua lá


def test_cota_de_midia_dentro_do_limite(db_session):
    _video(db_session, 1)
    set_setting(db_session, "media_policy", {"max_gb": 2})
    r = cleanup.cleanup(db_session, now=AGORA)
    assert r["media_over_limit"] is False


def test_sem_politica_de_midia_nao_ha_limite(db_session):
    uso, limite = cleanup.media_quota(db_session)
    assert uso == 0 and limite is None


def test_tarefa_cleanup_ops_registrada_e_funciona(db_session):
    import adspy.ops.tasks  # noqa: F401

    assert "cleanup_ops" in HANDLERS
    _job(db_session, "done", 400)
    db_session.commit()
    HANDLERS["cleanup_ops"](db_session, {})
    db_session.commit()
    assert _kinds_restantes(db_session) == []
