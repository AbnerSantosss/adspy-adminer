"""Tarefa `digital_classify`: passa o classificador de produto digital em todos os criativos.

Percorre `creatives` por id (keyset), em lotes, junta a página de venda e a classificação
sensível, chama `classify_digital` e grava em `creative_digital` (upsert). Quem deixou de pontuar
perde a linha. Cada lote cheio enfileira o próximo, então ~130 mil criativos passam sem carregar
tudo na memória.

Progresso em `settings["digital_classify"]` = `{"version", "last_id", "last_run_at"}`: com
`full=false` só olha criativo com id acima de `last_id` (ainda não visto pela versão atual); se a
versão do classificador mudou, recomeça do zero. Ver [[plano-v7-escalando-e-digitais]].
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from sqlalchemy import delete, exists, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from adspy.digital.classify import VERSION, classify_digital
from adspy.jobs import queue
from adspy.jobs.handlers import register
from adspy.jobs.scheduler import get_setting, set_setting, utcnow
from adspy.models import Creative, CreativeDigital, CreativeSensitive, Job, LandingPage

log = logging.getLogger(__name__)

KIND = "digital_classify"
QUEUE = "compute"
PRIORITY = 80  # a mesma das reclassificações em lote
SETTING_KEY = "digital_classify"
BATCH = 2000
_EM_FILA = ("pending", "running")

# colunas da página de venda e da classificação sensível que o classificador lê
_LANDING_COLS = (
    "title", "text_excerpt", "info_platform", "checkout", "price", "currency",
    "final_url", "first_url", "funnel_type",
)
_SENSITIVE_COLS = ("status", "primary_niche", "concepts", "hooks", "funnel_type")


def _estado(session: Session) -> dict[str, Any]:
    valor = get_setting(session, SETTING_KEY, {})
    return valor if isinstance(valor, dict) else {}


def _em_fila(session: Session) -> Job | None:
    return session.scalar(
        select(Job).where(Job.kind == KIND, Job.status.in_(_EM_FILA)).order_by(Job.id).limit(1)
    )


def enqueue_digital_classify(session: Session, full: bool = False) -> Job | None:
    """Enfileira a classificação do começo. Devolve None se já houver uma na fila ou rodando.

    Não faz commit: quem chama confirma."""
    if _em_fila(session) is not None:
        return None
    return queue.enqueue(
        session, QUEUE, KIND, {"after_id": 0, "batch": BATCH, "full": bool(full)},
        dedupe_key=f"{KIND}:0", priority=PRIORITY,
    )


def digital_status(session: Session) -> dict[str, Any]:
    """Números para `GET /digital/status` (formato de `DigitalStatus`)."""
    estado = _estado(session)
    classified = int(session.scalar(select(func.count()).select_from(CreativeDigital)) or 0)
    pendentes = select(func.count()).select_from(Creative).where(Creative.is_active.is_(True))
    if estado.get("version") == VERSION:
        pendentes = pendentes.where(Creative.id > int(estado.get("last_id") or 0))
    last_run_at = None
    bruto = estado.get("last_run_at")
    if isinstance(bruto, str):
        try:
            last_run_at = datetime.fromisoformat(bruto)
        except ValueError:
            last_run_at = None
    return {
        "classified": classified,
        "pending": int(session.scalar(pendentes) or 0),
        "running": bool(session.scalar(
            select(exists().where(Job.kind == KIND, Job.status.in_(_EM_FILA)))
        )),
        "last_run_at": last_run_at,
    }


def _lote(session: Session, after_id: int, batch: int) -> list[Any]:
    """Um lote de criativos (id > after_id) com as colunas da página e da classificação."""
    colunas = [
        Creative.id, Creative.title, Creative.body_text, Creative.link_url, Creative.language,
        *(getattr(LandingPage, c).label(f"lp_{c}") for c in _LANDING_COLS),
        LandingPage.id.label("lp_id"),
        *(getattr(CreativeSensitive, c).label(f"cs_{c}") for c in _SENSITIVE_COLS),
        CreativeSensitive.creative_id.label("cs_id"),
    ]
    q = (
        select(*colunas)
        .outerjoin(LandingPage, LandingPage.id == Creative.landing_page_id)
        .outerjoin(CreativeSensitive, CreativeSensitive.creative_id == Creative.id)
        .where(Creative.id > after_id)
        .order_by(Creative.id)
        .limit(batch)
    )
    return list(session.execute(q).all())


def classify_row(row: Any) -> Any:
    """Roda o classificador numa linha de `_lote` (separado para os testes)."""
    m = row._mapping
    landing = None if m["lp_id"] is None else {c: m[f"lp_{c}"] for c in _LANDING_COLS}
    sensitive = None if m["cs_id"] is None else {c: m[f"cs_{c}"] for c in _SENSITIVE_COLS}
    return classify_digital(
        title=m["title"], body=m["body_text"], link_url=m["link_url"],
        landing=landing, sensitive=sensitive, language=m["language"],
    )


def classify_batch(session: Session, after_id: int, batch: int = BATCH) -> tuple[int, int, int]:
    """Classifica um lote e grava. Devolve (último id visto, linhas no lote, quantos pontuaram)."""
    rows = _lote(session, after_id, batch)
    if not rows:
        return after_id, 0, 0
    agora = utcnow()
    valores: list[dict[str, Any]] = []
    sem: list[int] = []
    for row in rows:
        try:
            res = classify_row(row)
        except Exception:  # um texto estranho não derruba o lote
            log.exception("digital_classify: falhou no criativo %s", row.id)
            res = None
        if res is None:
            sem.append(row.id)
            continue
        valores.append({
            "creative_id": row.id, "origin": res.origin, "format": res.format,
            "score": float(res.score), "ebook_score": float(res.ebook_score),
            "lang": res.lang, "platform": res.platform, "price": res.price,
            "currency": res.currency, "signals": list(res.signals)[:12],
            "version": VERSION, "classified_at": agora,
        })
    if valores:
        stmt = pg_insert(CreativeDigital).values(valores)
        campos = {c: stmt.excluded[c] for c in valores[0] if c != "creative_id"}
        session.execute(stmt.on_conflict_do_update(index_elements=["creative_id"], set_=campos))
    if sem:
        session.execute(delete(CreativeDigital).where(CreativeDigital.creative_id.in_(sem)))
    return rows[-1].id, len(rows), len(valores)


@register(KIND)
def digital_classify(session: Session, payload: dict) -> None:
    """Um elo da corrente: classifica um lote e enfileira o próximo se o lote veio cheio."""
    full = bool(payload.get("full"))
    batch = max(100, min(int(payload.get("batch") or BATCH), 5000))
    after_id = int(payload.get("after_id") or 0)
    estado = _estado(session)
    if after_id == 0 and not full and estado.get("version") == VERSION:
        after_id = int(estado.get("last_id") or 0)  # só o que a versão atual ainda não viu
    ultimo, vistos, pontuaram = classify_batch(session, after_id, batch)
    novo = {"version": VERSION, "last_id": ultimo, "last_run_at": estado.get("last_run_at")}
    if vistos < batch:
        novo["last_run_at"] = utcnow().isoformat()
    set_setting(session, SETTING_KEY, novo)
    log.info(
        "digital_classify: após %s, %s criativos, %s digitais/ângulo (full=%s)",
        after_id, vistos, pontuaram, full,
    )
    if vistos == batch:
        queue.enqueue(
            session, QUEUE, KIND, {"after_id": ultimo, "batch": batch, "full": full},
            dedupe_key=f"{KIND}:{ultimo}", priority=PRIORITY,
        )
