"""Matriz de cobertura dos nichos sensíveis (plano v5, N2): nicho × país.

Para cada par mostra quantas palavras sensíveis estão ativas e quantas pausadas (podadas ou
desligadas), quantas coletas de palavra rodaram desde `since`, quantos anúncios elas leram,
quantos criativos sensíveis novos daquele nicho apareceram no país e o último erro de coleta.
Serve a tela de cobertura e o relatório do plano; só leitura.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.markets import normalize_country
from adspy.models import CollectRun, Creative, CreativeSensitive, Keyword


@dataclass
class Cell:
    """Uma célula da matriz (nicho sensível, país)."""

    niche: str
    country: str
    keywords_active: int = 0
    keywords_paused: int = 0
    runs: int = 0
    ads_seen: int = 0
    sensitive_new: int = 0
    last_error: str | None = None
    last_error_at: datetime | None = None

    def as_dict(self) -> dict:
        return {
            "niche": self.niche,
            "country": self.country,
            "keywords_active": self.keywords_active,
            "keywords_paused": self.keywords_paused,
            "runs": self.runs,
            "ads_seen": self.ads_seen,
            "sensitive_new": self.sensitive_new,
            "last_error": self.last_error,
            "last_error_at": self.last_error_at.isoformat() if self.last_error_at else None,
        }


def matrix(session: Session, since: datetime) -> list[Cell]:
    """Matriz nicho × país desde `since`, ordenada por nicho e país."""
    celulas: dict[tuple[str, str], Cell] = {}

    def _cel(nicho: str, pais: str) -> Cell:
        chave = (nicho, normalize_country(pais))
        if chave not in celulas:
            celulas[chave] = Cell(niche=chave[0], country=chave[1])
        return celulas[chave]

    # palavras: ativas (ligadas e não podadas) e pausadas (podadas ou desligadas)
    for nicho, pais, ativa, podada, n in session.execute(
        select(
            Keyword.sens_niche,
            Keyword.country,
            Keyword.active,
            Keyword.auto_paused_at.is_not(None),
            func.count(),
        )
        .where(Keyword.sens_niche.is_not(None))
        .group_by(
            Keyword.sens_niche, Keyword.country, Keyword.active, Keyword.auto_paused_at.is_not(None)
        )
    ):
        c = _cel(nicho, pais)
        if ativa and not podada:
            c.keywords_active += int(n)
        else:
            c.keywords_paused += int(n)

    # coletas de palavra sensível desde `since`
    for nicho, pais, n, vistos in session.execute(
        select(
            Keyword.sens_niche,
            CollectRun.country,
            func.count(CollectRun.id),
            func.coalesce(func.sum(CollectRun.ads_seen), 0),
        )
        .join(Keyword, Keyword.id == CollectRun.keyword_id)
        .where(
            CollectRun.kind == "keyword",
            CollectRun.started_at >= since,
            Keyword.sens_niche.is_not(None),
        )
        .group_by(Keyword.sens_niche, CollectRun.country)
    ):
        c = _cel(nicho, pais)
        c.runs += int(n)
        c.ads_seen += int(vistos)

    # último erro por célula
    ultimo = (
        select(
            Keyword.sens_niche.label("nicho"),
            CollectRun.country.label("pais"),
            CollectRun.error.label("erro"),
            func.coalesce(CollectRun.finished_at, CollectRun.started_at).label("quando"),
            func.row_number()
            .over(
                partition_by=(Keyword.sens_niche, CollectRun.country),
                order_by=(
                    func.coalesce(CollectRun.finished_at, CollectRun.started_at).desc(),
                    CollectRun.id.desc(),
                ),
            )
            .label("ordem"),
        )
        .join(Keyword, Keyword.id == CollectRun.keyword_id)
        .where(
            CollectRun.kind == "keyword",
            CollectRun.status == "error",
            CollectRun.started_at >= since,
            Keyword.sens_niche.is_not(None),
        )
        .subquery()
    )
    for nicho, pais, erro, quando in session.execute(
        select(ultimo.c.nicho, ultimo.c.pais, ultimo.c.erro, ultimo.c.quando).where(
            ultimo.c.ordem == 1
        )
    ):
        c = _cel(nicho, pais)
        c.last_error = erro
        c.last_error_at = quando

    # criativos sensíveis novos por nicho principal e país
    pais_col = func.unnest(Creative.countries).label("pais")
    novos = (
        select(CreativeSensitive.primary_niche.label("nicho"), pais_col, Creative.id.label("cid"))
        .join(Creative, Creative.id == CreativeSensitive.creative_id)
        .where(
            CreativeSensitive.status == "sensivel",
            CreativeSensitive.primary_niche.is_not(None),
            Creative.first_seen_at >= since,
        )
        .subquery()
    )
    for nicho, pais, n in session.execute(
        select(novos.c.nicho, novos.c.pais, func.count(func.distinct(novos.c.cid))).group_by(
            novos.c.nicho, novos.c.pais
        )
    ):
        _cel(nicho, pais).sensitive_new += int(n)

    return [celulas[k] for k in sorted(celulas)]
