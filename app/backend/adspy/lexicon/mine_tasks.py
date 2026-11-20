"""Tarefas da mineração do léxico e dos conceitos Lá fora × Brasil (plano v5, §2.5, N4).

- `mine_lexicon` (fila compute, semanal): lê os anúncios sensíveis dos últimos 30 dias, o fundo
  (anúncios não sensíveis do mesmo idioma) e as correções do usuário, roda `mine.suggest_terms` e
  `mine.feedback_suggestions` por idioma e grava em `lexicon_suggestions`. Sugestão pendente tem
  os números atualizados; aceita ou recusada nunca é reaberta nem mexida; termo que já está no
  léxico (ativo ou desligado) não vira sugestão.
- `rollup_concepts` (fila compute, diária): refaz `concept_markets` (um conceito por país, com
  anúncios ativos, criativos, anunciantes, primeira e última vez) a partir de
  `creative_sensitive.concepts`; é o que `concepts.cross_market` compara.
- `accept_suggestion` e `reject_suggestion`: usados pela rota do dicionário (sem commit; quem
  chama decide). Aceitar grava o termo no léxico e sobe `lexicon_version`.
"""

from __future__ import annotations

import logging
import re
import time
from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from adspy.jobs.handlers import register
from adspy.jobs.scheduler import local_day, set_setting, utcnow
from adspy.lexicon.classify import FORA, SENSIVEL
from adspy.lexicon.mine import (
    FEEDBACK,
    MINERACAO,
    PRODUTO,
    VERDICT_NOT_SENSITIVE,
    MineDoc,
    Suggestion,
    feedback_suggestions,
    suggest_terms,
)
from adspy.lexicon.normalize import normalize_term
from adspy.lexicon.store import bump_lexicon_version, load_lexicon
from adspy.lexicon.tasks import classify_config, creative_fields
from adspy.markets import MARKET_BY_CODE, normalize_country
from adspy.models import (
    Creative,
    CreativeSensitive,
    LandingPage,
    LexiconSuggestion,
    LexiconTerm,
    Page,
)
from adspy.seeds.lexicon_sensitive import KIND_WEIGHT

log = logging.getLogger(__name__)

MINE_KIND = "mine_lexicon"
ROLLUP_KIND = "rollup_concepts"
LAST_RUN_KEY = "lexicon_mine_last_run"  # dia (ISO) da última mineração; o agendador lê

MINE_DAYS = 30  # anúncios sensíveis vistos nos últimos 30 dias
MINE_LIMIT = 300  # sugestões novas por rodada
MAX_PENDING = 1000  # teto de sugestões pendentes na tabela
BACKGROUND_LIMIT = 20000  # anúncios de fundo por idioma (os mais recentes)
MIN_DOCS = 20  # idioma com menos anúncios sensíveis do que isso não é minerado

PENDENTE = "pendente"
ACEITA = "aceita"
RECUSADA = "recusada"
MANUAL = "manual"

# a ordem decide quem fica quando duas sugestões têm a mesma chave (termo, idioma, tipo)
ORIGIN_ORDER = (MINERACAO, PRODUTO, FEEDBACK)

AUTO_CONCEPT_KINDS = frozenset({"truque", "produto", "remedio"})
_SHORT = re.compile(r"[a-z]{1,3}")
OVERRIDES = frozenset({
    "term", "display", "niche", "key", "kind", "weight", "lang", "concept", "dimension",
    "is_prefix", "short_guard", "collect", "exact_phrase",
})


# --------------------------------------------------------------------------- leitura


def _doc_lang(language: str | None, countries: Iterable[str] | None) -> str | None:
    """Idioma do criativo; sem idioma detectado, o do primeiro país conhecido."""
    if language:
        return language
    for c in countries or ():
        m = MARKET_BY_CODE.get(normalize_country(c) or "")
        if m is not None and m.language:
            return m.language
    return None


def _join(*partes: str | None) -> str:
    return "\n".join(p for p in partes if p)


def load_sensitive_docs(session: Session, since: datetime) -> dict[str, list[MineDoc]]:
    """Anúncios sensíveis vistos desde `since` (sem os que o usuário disse que não são), por
    idioma."""
    rows = session.execute(
        select(
            Creative.id, Creative.page_id, Creative.body_text, Creative.title,
            Creative.link_description, Creative.countries, Creative.language,
            CreativeSensitive.primary_niche, CreativeSensitive.primary_subniche,
            CreativeSensitive.ocr_text, Page.name, LandingPage.title.label("lp_title"),
        )
        .join(CreativeSensitive, CreativeSensitive.creative_id == Creative.id)
        .join(Page, Page.id == Creative.page_id)
        .outerjoin(LandingPage, LandingPage.id == Creative.landing_page_id)
        .where(
            CreativeSensitive.status == SENSIVEL,
            func.coalesce(CreativeSensitive.user_verdict, "") != VERDICT_NOT_SENSITIVE,
            Creative.last_seen_at >= since,
        )
        .order_by(Creative.id)
    ).all()
    out: dict[str, list[MineDoc]] = defaultdict(list)
    for r in rows:
        lang = _doc_lang(r.language, r.countries)
        if not lang:
            continue
        out[lang].append(
            MineDoc(
                id=r.id,
                text=_join(r.body_text, r.title, r.link_description, r.ocr_text),
                page=r.page_id,
                countries=tuple(r.countries or ()),
                niche=r.primary_niche,
                key=r.primary_subniche,
                page_name=r.name,
                titles=tuple(t for t in (r.title, r.lp_title) if t),
            )
        )
    return dict(out)


def load_background_docs(session: Session, lang: str, limit: int) -> list[MineDoc]:
    """Fundo de um idioma: os anúncios mais recentes que não são sensíveis (sem linha em
    `creative_sensitive`, `fora`, ou corrigidos como não sensíveis)."""
    rows = session.execute(
        select(
            Creative.id, Creative.page_id, Creative.body_text, Creative.title,
            Creative.link_description, Creative.countries, CreativeSensitive.ocr_text,
        )
        .outerjoin(CreativeSensitive, CreativeSensitive.creative_id == Creative.id)
        .where(
            Creative.language == lang,
            or_(
                CreativeSensitive.creative_id.is_(None),
                CreativeSensitive.status == FORA,
                CreativeSensitive.user_verdict == VERDICT_NOT_SENSITIVE,
            ),
        )
        .order_by(Creative.last_seen_at.desc(), Creative.id.desc())
        .limit(limit)
    ).all()
    return [
        MineDoc(
            id=r.id,
            text=_join(r.body_text, r.title, r.link_description, r.ocr_text),
            page=r.page_id,
            countries=tuple(r.countries or ()),
        )
        for r in rows
    ]


def load_feedback_rows(session: Session) -> dict[str, list[dict[str, Any]]]:
    """Correções do usuário (linhas manuais com `user_verdict`), por idioma, com os campos do
    classificador."""
    rows = session.execute(
        select(CreativeSensitive, Creative, Page.name, Page.categories, LandingPage)
        .join(Creative, Creative.id == CreativeSensitive.creative_id)
        .join(Page, Page.id == Creative.page_id)
        .outerjoin(LandingPage, LandingPage.id == Creative.landing_page_id)
        .where(
            CreativeSensitive.method == MANUAL,
            CreativeSensitive.user_verdict.is_not(None),
        )
        .order_by(CreativeSensitive.creative_id)
    ).all()
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for cs, c, nome, categorias, lp in rows:
        lang = _doc_lang(c.language, c.countries) or "*"
        out[lang].append(
            {
                "id": c.id,
                "verdict": cs.user_verdict,
                "status": cs.status,
                "primary_niche": cs.primary_niche,
                "primary_subniche": cs.primary_subniche,
                "matched": list(cs.matched or []),
                "fields": creative_fields(c, nome, categorias, lp, cs.ocr_text),
                "page": c.page_id,
                "countries": list(c.countries or ()),
            }
        )
    return dict(out)


def collect_suggestions(
    session: Session,
    *,
    days: int = MINE_DAYS,
    background_limit: int = BACKGROUND_LIMIT,
    min_docs: int = MIN_DOCS,
    now: datetime | None = None,
    params: Mapping[str, Any] | None = None,
) -> tuple[list[Suggestion], dict[str, Any]]:
    """Só leitura: as sugestões da rodada (sem repetir a chave) e números por idioma.

    `params` vai para `suggest_terms` (`min_support`, `min_pages`, `min_lift`, `max_n`)."""
    now = now or utcnow()
    lexicon = load_lexicon(session)
    cfg = classify_config(session)
    sens = load_sensitive_docs(session, now - timedelta(days=days))
    feedback = load_feedback_rows(session)
    stats: dict[str, Any] = {"langs": {}}
    todas: list[Suggestion] = []
    fundos: dict[str, list[MineDoc]] = {}
    for lang in sorted(set(sens) | set(feedback)):
        docs = sens.get(lang, [])
        fb = feedback.get(lang, [])
        if len(docs) < min_docs and not fb:
            stats["langs"][lang] = {"sensitive": len(docs), "skipped": "poucos anúncios"}
            continue
        if lang != "*" and lang not in fundos:
            fundos[lang] = load_background_docs(session, lang, background_limit)
        fundo = fundos.get(lang, [])
        mined: list[Suggestion] = []
        if len(docs) >= min_docs:
            mined = suggest_terms(docs, fundo, lexicon, lang=lang, **dict(params or {}))
        fbs = (
            feedback_suggestions(fb, lexicon, fundo, lang=None if lang == "*" else lang, cfg=cfg)
            if fb
            else []
        )
        stats["langs"][lang] = {
            "sensitive": len(docs),
            "background": len(fundo),
            "feedback_rows": len(fb),
            "mined": len(mined),
            "feedback": len(fbs),
        }
        todas.extend(mined)
        todas.extend(fbs)
    ordem = {o: i for i, o in enumerate(ORIGIN_ORDER)}
    todas.sort(key=lambda s: (ordem.get(s.origin, 9), -s.score, s.term))
    unicas: dict[tuple[str, str, str], Suggestion] = {}
    for s in todas:
        unicas.setdefault(s.key(), s)
    return list(unicas.values()), stats


# --------------------------------------------------------------------------- gravação


def _lexicon_index(
    session: Session, terms: Iterable[str]
) -> dict[str, list[tuple[str, str | None, str, bool]]]:
    """termo -> [(idioma, nicho, tipo, ativo)] de todas as linhas do léxico desses termos."""
    lista = sorted(set(terms))
    out: dict[str, list[tuple[str, str | None, str, bool]]] = defaultdict(list)
    for i in range(0, len(lista), 1000):
        for t, lang, niche, kind, active in session.execute(
            select(
                LexiconTerm.term, LexiconTerm.lang, LexiconTerm.niche, LexiconTerm.kind,
                LexiconTerm.active,
            ).where(LexiconTerm.term.in_(lista[i : i + 1000]))
        ):
            out[t].append((lang, niche, kind, bool(active)))
    return out


def in_lexicon(s: Suggestion, linhas: Iterable[tuple[str, str | None, str, bool]]) -> bool:
    """O léxico já tem o que a sugestão propõe (linha ativa ou desligada pelo usuário)?

    - negativo: um negativo do mesmo termo no mesmo nicho;
    - rebaixamento (`baixo` vindo de correção): nenhuma linha ativa acima de `baixo` sobrou no
      nicho (já foi rebaixado ou desligado);
    - os outros: qualquer linha do termo no mesmo idioma ou em `*` (qualquer nicho e tipo).
    """
    linhas = list(linhas)
    lang = s.lang or "*"
    if s.kind_guess == "negativo":
        return any(k == "negativo" and n == s.niche_guess for _l, n, k, _a in linhas)
    if s.kind_guess == "baixo" and s.origin == FEEDBACK:
        return not any(
            a and n == s.niche_guess and k not in ("baixo", "negativo", "emoji", "ingrediente")
            for _l, n, k, a in linhas
        )
    return any(lg in (lang, "*") or lang == "*" for lg, _n, _k, _a in linhas)


def save_suggestions(
    session: Session,
    sugestoes: Iterable[Suggestion],
    *,
    limit: int = MINE_LIMIT,
    max_pending: int = MAX_PENDING,
) -> dict[str, int]:
    """Grava as sugestões: pendente tem os números atualizados, aceita/recusada fica como
    está, o que já está no léxico é pulado e as novas entram até os tetos (sem commit)."""
    stats = {"inserted": 0, "updated": 0, "known": 0, "decided": 0, "capped": 0}
    lista = list(sugestoes)
    if not lista:
        return stats
    existentes: dict[tuple[str, str, str], LexiconSuggestion] = {
        (x.term, x.lang, x.kind_guess): x for x in session.scalars(select(LexiconSuggestion))
    }
    pendentes = sum(1 for x in existentes.values() if x.status == PENDENTE)
    lex = _lexicon_index(session, (s.term for s in lista))
    novas: list[dict[str, Any]] = []
    for s in lista:
        atual = existentes.get(s.key())
        if atual is not None and atual.status != PENDENTE:
            stats["decided"] += 1
            continue
        if in_lexicon(s, lex.get(s.term, ())):
            stats["known"] += 1
            continue
        valores = s.row()
        if atual is not None:
            for campo in ("display", "niche_guess", "key_guess", "support", "pages", "lift",
                          "countries", "examples", "origin"):
                setattr(atual, campo, valores[campo])
            stats["updated"] += 1
            continue
        if len(novas) >= limit or pendentes + len(novas) >= max_pending:
            stats["capped"] += 1
            continue
        novas.append(valores)
    if novas:
        res = session.execute(
            pg_insert(LexiconSuggestion)
            .values(novas)
            .on_conflict_do_nothing(constraint="ux_lexicon_suggestions_term")
            .returning(LexiconSuggestion.id)
        )
        stats["inserted"] = len(res.all())
    session.flush()
    return stats


def run_mine_lexicon(
    session: Session,
    *,
    days: int = MINE_DAYS,
    limit: int = MINE_LIMIT,
    max_pending: int = MAX_PENDING,
    background_limit: int = BACKGROUND_LIMIT,
    min_docs: int = MIN_DOCS,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Uma rodada da mineração (sem commit)."""
    now = now or utcnow()
    t0 = time.monotonic()
    sugestoes, stats = collect_suggestions(
        session, days=days, background_limit=background_limit, min_docs=min_docs, now=now
    )
    stats.update(save_suggestions(session, sugestoes, limit=limit, max_pending=max_pending))
    stats["suggestions"] = len(sugestoes)
    stats["seconds"] = round(time.monotonic() - t0, 1)
    set_setting(session, LAST_RUN_KEY, local_day(now).isoformat())
    return stats


@register(MINE_KIND)
def mine_lexicon(session: Session, payload: dict) -> None:
    """Mineração semanal do léxico. Payload opcional: days, limit, max_pending,
    background_limit, min_docs."""
    p = payload or {}
    stats = run_mine_lexicon(
        session,
        days=int(p.get("days", MINE_DAYS)),
        limit=int(p.get("limit", MINE_LIMIT)),
        max_pending=int(p.get("max_pending", MAX_PENDING)),
        background_limit=int(p.get("background_limit", BACKGROUND_LIMIT)),
        min_docs=int(p.get("min_docs", MIN_DOCS)),
    )
    session.commit()
    log.info("mine_lexicon: %s", stats)


# --------------------------------------------------------------------------- conceitos

_ROLLUP_SQL = """
WITH base AS (
    SELECT DISTINCT x.concept, upper(p.country) AS country, c.id AS creative_id, c.page_id,
           c.is_active, greatest(c.active_ads, 1) AS ads,
           least(c.start_date, c.first_seen_at::date) AS first_day,
           c.last_seen_at::date AS last_day
    FROM creative_sensitive cs
    JOIN creatives c ON c.id = cs.creative_id
    CROSS JOIN LATERAL unnest(cs.concepts) AS x(concept)
    CROSS JOIN LATERAL unnest(c.countries) AS p(country)
    WHERE cs.status = 'sensivel'
      AND coalesce(cs.user_verdict, '') <> 'nao_sensivel'
      AND coalesce(x.concept, '') <> ''
      AND coalesce(p.country, '') <> ''
      AND upper(p.country) <> 'GLOBAL'
),
agg AS (
    SELECT concept, country,
           sum(CASE WHEN is_active THEN ads ELSE 0 END) AS ads_active,
           count(DISTINCT creative_id) AS creatives,
           count(DISTINCT page_id) AS pages,
           min(first_day) AS first_seen,
           max(last_day) AS last_seen
    FROM base
    GROUP BY concept, country
),
lex AS (
    SELECT DISTINCT ON (concept) concept, niche
    FROM (
        SELECT concept, niche, count(*) AS n
        FROM lexicon_terms
        WHERE dimension = 'nicho' AND concept IS NOT NULL AND niche IS NOT NULL
        GROUP BY concept, niche
    ) t
    ORDER BY concept, n DESC, niche
),
prim AS (
    SELECT DISTINCT ON (concept) concept, niche
    FROM (
        SELECT x.concept, cs.primary_niche AS niche, count(*) AS n
        FROM creative_sensitive cs
        CROSS JOIN LATERAL unnest(cs.concepts) AS x(concept)
        WHERE cs.status = 'sensivel' AND cs.primary_niche IS NOT NULL
        GROUP BY x.concept, cs.primary_niche
    ) t
    ORDER BY concept, n DESC, niche
)
INSERT INTO concept_markets AS cm
    (concept, niche, country, ads_active, creatives, pages, first_seen, last_seen, updated_at)
SELECT a.concept,
       coalesce(
           l.niche,
           CASE WHEN position(':' IN a.concept) > 0 THEN split_part(a.concept, ':', 1) END,
           pr.niche
       ),
       a.country, a.ads_active, a.creatives, a.pages, a.first_seen, a.last_seen, :agora
FROM agg a
LEFT JOIN lex l ON l.concept = a.concept
LEFT JOIN prim pr ON pr.concept = a.concept
ON CONFLICT (concept, country) DO UPDATE SET
    niche = EXCLUDED.niche,
    ads_active = EXCLUDED.ads_active,
    creatives = EXCLUDED.creatives,
    pages = EXCLUDED.pages,
    first_seen = EXCLUDED.first_seen,
    last_seen = EXCLUDED.last_seen,
    updated_at = EXCLUDED.updated_at
"""


def run_rollup_concepts(session: Session, *, now: datetime | None = None) -> dict[str, int]:
    """Refaz `concept_markets` inteira (sem commit): grava as linhas de agora e apaga as que
    sumiram."""
    agora = now or utcnow()
    gravadas = session.execute(text(_ROLLUP_SQL), {"agora": agora}).rowcount or 0
    apagadas = session.execute(
        text("DELETE FROM concept_markets WHERE updated_at <> :agora"), {"agora": agora}
    ).rowcount or 0
    return {"rows": int(gravadas), "deleted": int(apagadas)}


@register(ROLLUP_KIND)
def rollup_concepts(session: Session, payload: dict) -> None:
    """Rollup diário dos conceitos por país."""
    t0 = time.monotonic()
    stats = run_rollup_concepts(session)
    session.commit()
    log.info("rollup_concepts: %s em %.1f s", stats, time.monotonic() - t0)


# --------------------------------------------------------------------------- aceitar e recusar


def _get_suggestion(session: Session, suggestion_id: int) -> LexiconSuggestion:
    s = session.get(LexiconSuggestion, suggestion_id)
    if s is None:
        raise LookupError(f"sugestão {suggestion_id} não existe")
    return s


def _find_term(
    session: Session, dimension: str, niche: str | None, lang: str, term: str, kind: str
) -> LexiconTerm | None:
    return session.scalars(
        select(LexiconTerm).where(
            LexiconTerm.dimension == dimension,
            func.coalesce(LexiconTerm.niche, "") == (niche or ""),
            LexiconTerm.lang == lang,
            LexiconTerm.term == term,
            LexiconTerm.kind == kind,
        )
    ).first()


def _upsert_term(session: Session, valores: dict[str, Any]) -> LexiconTerm:
    """Grava pela chave única do léxico (reativa e atualiza a linha que já existe)."""
    atual = _find_term(
        session, valores["dimension"], valores["niche"], valores["lang"], valores["term"],
        valores["kind"],
    )
    if atual is None:
        atual = LexiconTerm(**valores)
        session.add(atual)
    else:
        for campo, valor in valores.items():
            setattr(atual, campo, valor)
        atual.updated_at = func.now()
    session.flush()
    return atual


def _concept_for(
    session: Session, term: str, niche: str | None, key: str | None, kind: str, dimension: str
) -> str | None:
    """Conceito do mesmo termo no mesmo nicho (qualquer idioma) ou o automático da semente."""
    existente = session.scalar(
        select(LexiconTerm.concept)
        .where(
            LexiconTerm.term == term,
            LexiconTerm.dimension == dimension,
            func.coalesce(LexiconTerm.niche, "") == (niche or ""),
            LexiconTerm.concept.is_not(None),
        )
        .limit(1)
    )
    if existente:
        return existente
    if dimension == "nicho" and kind in AUTO_CONCEPT_KINDS:
        return f"{niche}:{key or 'geral'}:{term.replace(' ', '_')}"
    return None


def accept_suggestion(
    session: Session, suggestion_id: int, *, overrides: Mapping[str, Any] | None = None
) -> LexiconTerm:
    """Aceita a sugestão: grava o termo no léxico, marca `aceita` e sobe `lexicon_version`.

    `overrides` corrige o que a mineração adivinhou (term, display, niche, key, kind, weight,
    lang, concept, dimension, is_prefix, short_guard, collect, exact_phrase). Sugestão de
    rebaixamento (`baixo` vinda de correção) desliga as linhas do termo no nicho e grava a versão
    `baixo` (a carga da semente não religa linha desligada). Aceitar uma recusada vale; aceitar
    duas vezes não (ValueError). Sem commit.
    """
    s = _get_suggestion(session, suggestion_id)
    if s.status == ACEITA:
        raise ValueError(f"sugestão {suggestion_id} já foi aceita")
    o = dict(overrides or {})
    extras = set(o) - OVERRIDES
    if extras:
        raise ValueError(f"campos que não podem ser corrigidos: {', '.join(sorted(extras))}")

    dimension = o.get("dimension") or "nicho"
    kind = o.get("kind") or s.kind_guess or "medio"
    if kind not in KIND_WEIGHT:
        raise ValueError(f"tipo desconhecido: {kind}")
    niche = o["niche"] if "niche" in o else s.niche_guess
    key = o["key"] if "key" in o else s.key_guess
    if dimension == "nicho" and not niche:
        raise ValueError("termo de nicho precisa de nicho")
    if dimension != "nicho":
        niche = None
    term = normalize_term(o.get("term") or o.get("display") or s.term)
    if not term:
        raise ValueError("termo vazio")
    display = (o.get("display") or s.display or term).strip()
    lang = o.get("lang") or s.lang or "*"
    weight = float(o["weight"]) if o.get("weight") is not None else KIND_WEIGHT[kind]
    source = "usuario" if s.origin == FEEDBACK else "minerado"
    now = utcnow()

    if kind == "baixo" and s.origin == FEEDBACK and dimension == "nicho" and "kind" not in o:
        termo = _demote(session, s, term=term, niche=niche, weight=weight, now=now)
    else:
        short_default = bool(_SHORT.fullmatch(term)) and kind != "emoji"
        termo = _upsert_term(
            session,
            {
                "concept": o.get("concept")
                or _concept_for(session, term, niche, key, kind, dimension),
                "dimension": dimension,
                "niche": niche,
                "key": key,
                "lang": lang,
                "term": term,
                "display": display,
                "kind": kind,
                "weight": weight,
                "is_prefix": bool(o.get("is_prefix", False)),
                "short_guard": bool(o.get("short_guard", short_default)),
                "collect": bool(o.get("collect", False)),
                "exact_phrase": bool(o.get("exact_phrase", False)),
                "verified": True,
                "source": source,
                "active": True,
            },
        )
    s.status = ACEITA
    s.decided_at = now
    bump_lexicon_version(session)
    session.flush()
    return termo


def _demote(
    session: Session,
    s: LexiconSuggestion,
    *,
    term: str,
    niche: str | None,
    weight: float,
    now: datetime,
) -> LexiconTerm:
    """Rebaixa o termo no nicho: desliga as linhas acima de `baixo` e grava a versão `baixo`
    em cada idioma delas (ou no idioma da sugestão, se não sobrou nenhuma)."""
    alvos = list(
        session.scalars(
            select(LexiconTerm).where(
                LexiconTerm.dimension == "nicho",
                LexiconTerm.niche == niche,
                LexiconTerm.term == term,
                LexiconTerm.active.is_(True),
                LexiconTerm.kind.not_in(("baixo", "negativo", "emoji", "ingrediente")),
            )
        )
    )
    modelos = alvos or [None]
    primeiro: LexiconTerm | None = None
    vistos: set[str] = set()
    for r in modelos:
        lang = r.lang if r is not None else (s.lang or "*")
        if r is not None:
            r.active = False
            r.updated_at = now
        if lang in vistos:
            continue
        vistos.add(lang)
        novo = _upsert_term(
            session,
            {
                "concept": r.concept if r is not None else None,
                "dimension": "nicho",
                "niche": niche,
                "key": r.key if r is not None else s.key_guess,
                "lang": lang,
                "term": term,
                "display": r.display if r is not None else (s.display or term),
                "kind": "baixo",
                "weight": weight,
                "is_prefix": bool(r.is_prefix) if r is not None else False,
                "short_guard": bool(r.short_guard) if r is not None else False,
                "collect": False,
                "exact_phrase": bool(r.exact_phrase) if r is not None else False,
                "verified": True,
                "source": "usuario",
                "active": True,
            },
        )
        primeiro = primeiro or novo
    assert primeiro is not None
    return primeiro


def reject_suggestion(session: Session, suggestion_id: int) -> LexiconSuggestion:
    """Recusa a sugestão (fica guardada para não voltar). Recusar de novo não muda nada; recusar
    uma aceita é erro (ValueError). Sem commit."""
    s = _get_suggestion(session, suggestion_id)
    if s.status == ACEITA:
        raise ValueError(f"sugestão {suggestion_id} já foi aceita")
    if s.status != RECUSADA:
        s.status = RECUSADA
        s.decided_at = utcnow()
        session.flush()
    return s
