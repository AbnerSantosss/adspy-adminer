"""Reenvio diário dos duvidosos à IA (plano v5, N1b): `adspy.lexicon.backfill`."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from adspy.jobs import handlers, queue, scheduler
from adspy.jobs.scheduler import set_setting
from adspy.lexicon import backfill as bf
from adspy.lexicon.tasks import AI_KIND, AI_PRIORITY
from adspy.models import AiResult, Creative, CreativeSensitive, Job, Page

AGORA = datetime(2026, 10, 20, 12, 0, tzinfo=UTC)


def ligar_ia(s, **extra) -> None:
    set_setting(s, "sensitive_classify", {"ai_enabled": True, **extra})


def mk_page(s) -> Page:
    p = Page(page_id="pg1", name="Página 1")
    s.add(p)
    s.flush()
    return p


def mk_linha(s, page, n, **kw) -> CreativeSensitive:
    c = Creative(creative_key=f"c{page.id}-{n}", page_id=page.id, body_text=f"anúncio {n}",
                 display_format="IMAGE", destination="landing", language="pt")
    s.add(c)
    s.flush()
    kw.setdefault("status", "duvidoso")
    kw.setdefault("method", "regra")
    kw.setdefault("score", 0.5)
    linha = CreativeSensitive(creative_id=c.id, **kw)
    s.add(linha)
    s.flush()
    return linha


def resposta_da_ia(s, creative_id: int, **kw) -> None:
    s.add(AiResult(subject_type="creative", subject_id=creative_id, task="sensitive_classify",
                   prompt_version="v1", input_hash=f"h{creative_id}", **kw))
    s.flush()


def ia_na_fila(s) -> list[int]:
    return [
        j.payload["creative_id"]
        for j in s.scalars(
            select(Job).where(Job.kind == AI_KIND, Job.status == "pending").order_by(Job.id)
        )
    ]


def test_desligado_nao_faz_nada(db_session):
    s = db_session
    pg = mk_page(s)
    mk_linha(s, pg, 1)

    assert bf.backfill_ai(s) == {"code": "desligado", "enfileirados": 0}
    assert bf.enqueue_ai_backfill(s, AGORA.date()) is None
    assert ia_na_fila(s) == []


def test_escolhe_so_duvidosos_da_regra_sem_resposta_e_fora_da_fila(db_session):
    s = db_session
    pg = mk_page(s)
    alto = mk_linha(s, pg, 1, score=0.65)
    baixo = mk_linha(s, pg, 2, score=0.4)
    medio = mk_linha(s, pg, 3, score=0.5)
    mk_linha(s, pg, 4, score=0.69, user_verdict="sensivel")  # o usuário já decidiu
    mk_linha(s, pg, 5, score=0.69, method="ia")  # a IA já decidiu
    mk_linha(s, pg, 6, score=0.9, status="sensivel")
    com_resposta = mk_linha(s, pg, 7, score=0.69)
    resposta_da_ia(s, com_resposta.creative_id, status="erro", error="timeout")  # erro pago
    na_fila = mk_linha(s, pg, 8, score=0.69)
    queue.enqueue(s, "analyze", AI_KIND, {"creative_id": na_fila.creative_id},
                  dedupe_key=f"{AI_KIND}:{na_fila.creative_id}", priority=AI_PRIORITY)
    feito = mk_linha(s, pg, 9, score=0.3)
    j = queue.enqueue(s, "analyze", AI_KIND, {"creative_id": feito.creative_id},
                      dedupe_key=f"{AI_KIND}:{feito.creative_id}", priority=AI_PRIORITY)
    j.status = "done"  # rodou com a IA desligada: não deixou resposta, volta para a fila
    s.flush()

    assert bf.pending_doubtful(s, 10) == [
        alto.creative_id, medio.creative_id, baixo.creative_id, feito.creative_id,
    ]
    assert bf.pending_doubtful(s, 2) == [alto.creative_id, medio.creative_id]
    assert bf.pending_doubtful(s, 0) == []


def test_respeita_o_teto_do_dia(db_session):
    s = db_session
    pg = mk_page(s)
    ligar_ia(s, ai_daily_max=4)
    linhas = [mk_linha(s, pg, n, score=0.4 + n / 100) for n in range(1, 6)]
    resposta_da_ia(s, 999_001)  # chamada de hoje (de outro criativo): gasta o teto
    queue.enqueue(s, "analyze", AI_KIND, {"creative_id": 999_002},
                  dedupe_key=f"{AI_KIND}:999002", priority=AI_PRIORITY)  # já na fila: gasta

    r = bf.backfill_ai(s)

    assert r == {"code": "ok", "teto": 4, "feitos": 1, "na_fila": 1, "enfileirados": 2}
    # os de maior nota primeiro, no mesmo contrato da classificação
    assert ia_na_fila(s) == [999_002, linhas[4].creative_id, linhas[3].creative_id]
    job = s.scalars(select(Job).where(Job.dedupe_key == f"{AI_KIND}:{linhas[4].creative_id}")).one()
    assert (job.queue, job.priority) == ("analyze", AI_PRIORITY)
    # de novo no mesmo dia: o teto acabou
    r = bf.backfill_ai(s)
    assert r["code"] == "teto_diario" and r["enfileirados"] == 0
    assert len(ia_na_fila(s)) == 3


def test_chamada_de_ontem_nao_gasta_o_teto_de_hoje(db_session):
    s = db_session
    pg = mk_page(s)
    ligar_ia(s, ai_daily_max=1)
    linha = mk_linha(s, pg, 1)
    resposta_da_ia(s, 999_001, created_at=datetime.now(UTC) - timedelta(days=2))

    assert bf.backfill_ai(s)["enfileirados"] == 1
    assert ia_na_fila(s) == [linha.creative_id]


def test_tarefa_diaria_com_dedupe_e_so_com_a_ia_ligada(db_session):
    s = db_session
    dia = AGORA.date()
    assert bf.enqueue_ai_backfill(s, dia) is None  # desligada
    ligar_ia(s)
    job = bf.enqueue_ai_backfill(s, dia)
    assert job is not None
    assert (job.queue, job.kind, job.dedupe_key, job.priority) == (
        "ops", bf.BACKFILL_KIND, f"{bf.BACKFILL_KIND}:{dia.isoformat()}", bf.BACKFILL_PRIORITY,
    )
    assert bf.enqueue_ai_backfill(s, dia) is None  # mesmo dia: o dedupe barra


def test_run_daily_tasks_enfileira_o_reenvio_so_com_a_ia_ligada(db_session):
    s = db_session

    def reenvios() -> list[Job]:
        return s.scalars(select(Job).where(Job.kind == bf.BACKFILL_KIND)).all()

    scheduler.run_daily_tasks(s, AGORA)
    assert reenvios() == []
    ligar_ia(s)
    scheduler.run_daily_tasks(s, AGORA + timedelta(days=1))
    assert len(reenvios()) == 1


def test_handler_registrado_e_executado(db_session):
    s = db_session
    handlers.load_all()
    tarefa = handlers.HANDLERS[bf.BACKFILL_KIND]
    pg = mk_page(s)
    linha = mk_linha(s, pg, 1)

    tarefa(s, {})  # desligada: não faz nada
    assert ia_na_fila(s) == []
    ligar_ia(s)
    tarefa(s, {})
    assert ia_na_fila(s) == [linha.creative_id]
