"""Painel Hoje (`GET /api/today`): o que mudou desde ontem e o que precisa de atenção."""

from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from adspy.api.routes._creative_filters import (
    EM_ALTA_MAX_DAYS,
    EM_ALTA_MIN_ADS,
    adult_niche_condition,
    growing_condition,
    health_niche_condition,
    health_niches_valid,
    offer_type_condition,
)
from adspy.api.routes._shared import country_condition, flatten, market_codes, media_url
from adspy.api.routes.creatives import _card, _card_select, _mark_analysis
from adspy.api.routes.health import FAILED_JOBS_WINDOW, failing_streak
from adspy.api.routes.products import _band, _top_creatives
from adspy.competitors.diff import competitor_diff
from adspy.db import get_db
from adspy.jobs.scheduler import (
    ads_seen_today,
    get_paused_until,
    get_tz,
    local_day,
    utcnow,
)
from adspy.modeling import llm
from adspy.models import (
    CollectRun,
    Competitor,
    Creative,
    CreativeSnapshot,
    Job,
    LandingPage,
    Product,
    ProductDailyStat,
)
from adspy.schemas.creatives import CreativeCard
from adspy.schemas.today import (
    CompetitorNews,
    HeatingProduct,
    TodayAlert,
    TodayCollect,
    TodayOut,
)
from adspy.scoring.creative import ScoreInput, evaluate_badge
from adspy.scoring.product import TempInput, temperature
from adspy.scoring.tasks import load_config
from adspy.seeds.data import ADULT_NICHE_ALL, ADULT_NICHES
from adspy.stats.rollup import load_temperature_weights

log = logging.getLogger(__name__)

router = APIRouter(tags=["hoje"])

CARDS_LIMIT = 12
TRENDING_LIMIT = 6
NEWS_LIMIT = 10
HEATING_LIMIT = 5
HEATING_CANDIDATES = 500
RISING_POOL = 200
STREAK_ALERT = 3
VELOCITY_WINDOW = timedelta(hours=72)


# --------------------------------------------------------------------------- coleta e avisos


def _collect_info(db: Session, agora: datetime) -> TodayCollect:
    ultima = db.execute(
        select(CollectRun.started_at, CollectRun.status)
        .order_by(CollectRun.started_at.desc(), CollectRun.id.desc())
        .limit(1)
    ).first()
    tz = get_tz()
    inicio = datetime.combine(local_day(agora, tz), time.min, tzinfo=tz)
    rodadas = db.execute(
        select(func.count()).select_from(CollectRun).where(CollectRun.started_at >= inicio)
    ).scalar_one()
    pausa = get_paused_until(db)
    return TodayCollect(
        last_run_at=ultima[0] if ultima else None,
        last_status=ultima[1] if ultima else None,
        ads_seen_today=ads_seen_today(db, agora),
        runs_today=int(rodadas),
        paused_until=pausa if pausa is not None and pausa > agora else None,
        failing_streak=failing_streak(db),
    )


def _alerts(db: Session, collect: TodayCollect, agora: datetime) -> list[TodayAlert]:
    avisos: list[TodayAlert] = []
    if collect.paused_until is not None:
        quando = collect.paused_until.astimezone(get_tz()).strftime("%d/%m às %H:%M")
        avisos.append(
            TodayAlert(
                level="aviso",
                code="coleta_pausada",
                message=f"A coleta está pausada até {quando}.",
            )
        )
    if collect.failing_streak >= STREAK_ALERT:
        avisos.append(
            TodayAlert(
                level="erro",
                code="coletas_com_erro",
                message=(
                    f"As últimas {collect.failing_streak} coletas seguidas terminaram em erro "
                    "ou bloqueio. Veja a tela Coleta."
                ),
            )
        )
    falhas = db.execute(
        select(func.count())
        .select_from(Job)
        .where(Job.status == "failed", Job.finished_at >= agora - FAILED_JOBS_WINDOW)
    ).scalar_one()
    if falhas:
        avisos.append(
            TodayAlert(
                level="aviso",
                code="tarefas_com_falha",
                message=(
                    "1 tarefa falhou nas últimas 24 horas."
                    if falhas == 1
                    else f"{falhas} tarefas falharam nas últimas 24 horas."
                ),
            )
        )
    try:
        teto = bool(llm.status(db)["cap_reached"])
    except Exception as exc:  # o painel não pode cair por causa da IA
        log.warning("Não foi possível ler o estado da IA: %s", exc)
        db.rollback()
        teto = False
    if teto:
        avisos.append(
            TodayAlert(
                level="aviso",
                code="teto_ia",
                message="O teto mensal de gasto com IA foi atingido. As análises ficam paradas.",
            )
        )
    return avisos


# --------------------------------------------------------------------------- criativos


def _filter_conditions(
    adult_niche: list[str],
    offer_type: str | None,
    formatos: list[str],
    idiomas: list[str],
    health_niche: list[str] | None = None,
) -> tuple:
    """Filtros da tela Hoje, com as mesmas regras da grade de criativos."""
    conds = []
    for cond in (
        adult_niche_condition(adult_niche) if adult_niche else None,
        health_niche_condition(health_niche) if health_niche else None,
        offer_type_condition(offer_type) if offer_type else None,
    ):
        if cond is not None:
            conds.append(cond)
    if formatos:
        conds.append(func.lower(Creative.display_format).in_(formatos))
    if idiomas:
        conds.append(Creative.language.in_(idiomas))
    return tuple(conds)


def _visible(paises: list[str] | None = None, filtros: tuple = ()):
    conds = [
        Creative.qualified.is_(True),
        Creative.is_active.is_(True),
        Creative.not_champion.is_(False),
    ]
    if paises:
        conds.append(country_condition(Creative.countries, paises))
    return (*conds, *filtros)


def _trending(
    db: Session, hoje: date, paises: list[str], filtros: tuple = ()
) -> list[CreativeCard]:
    """Em alta agora: até 14 dias no ar, 3 ou mais variações e crescimento medido (plano v3)."""
    rows = db.execute(
        _card_select()
        .where(
            *_visible(paises, filtros),
            growing_condition(),
            Creative.active_ads >= EM_ALTA_MIN_ADS,
            Creative.start_date >= hoje - timedelta(days=EM_ALTA_MAX_DAYS),
        )
        .order_by(
            Creative.growth_7d_pct.desc().nulls_last(),
            Creative.growth_72h_delta.desc().nulls_last(),
            Creative.score.desc(),
            Creative.id.desc(),
        )
        .limit(TRENDING_LIMIT)
    ).all()
    return _mark_analysis(db, [_card(r, hoje) for r in rows])


def _new_champions(
    db: Session, hoje: date, paises: list[str] | None = None, filtros: tuple = ()
) -> list[CreativeCard]:
    """Campeões ativos que ainda não eram campeões ontem.

    O modelo não guarda quando o selo mudou (não há `badge_since`). Aproximação: refaz a regra de
    Campeão (`settings.badge_rules`) com os dados de ontem: dias no ar menos 1, variações do
    snapshot de ontem (sem snapshot, as de hoje) e as réplicas atuais. Quem passava na regra
    ontem não é novo. Ordem: nota decrescente.
    """
    rows = db.execute(
        _card_select()
        .where(Creative.badge == "campeao", *_visible(paises, filtros))
        .order_by(Creative.score.desc(), Creative.id.desc())
    ).all()
    if not rows:
        return []
    ontem = hoje - timedelta(days=1)
    ids = [r[0].id for r in rows]
    ads_ontem = dict(
        db.execute(
            select(CreativeSnapshot.creative_id, CreativeSnapshot.active_ads).where(
                CreativeSnapshot.creative_id.in_(ids), CreativeSnapshot.day == ontem
            )
        ).all()
    )
    _pesos, regras = load_config(db)
    novos = []
    for row in rows:
        c = row[0]
        dias = None if c.start_date is None else max(0, (ontem - c.start_date).days)
        antes = evaluate_badge(
            ScoreInput(
                today=ontem,
                days_active=dias,
                active_ads=ads_ontem.get(c.id, c.active_ads),
                replicas=c.replicas,
            ),
            regras,
        )[0]
        if antes != "campeao":
            novos.append(row)
        if len(novos) >= CARDS_LIMIT:
            break
    return _mark_analysis(db, [_card(r, hoje) for r in novos])


def _growth_points(c: Creative) -> float:
    for s in (c.score_breakdown or {}).get("signals", []):
        if s.get("key") == "growth":
            return float(s.get("points") or 0)
    return 0.0


def _rising(
    db: Session, hoje: date, paises: list[str] | None = None, filtros: tuple = ()
) -> list[CreativeCard]:
    """Criativos com selo Em ascensão, do que mais cresceu (sinal de crescimento) para o menos."""
    rows = db.execute(
        _card_select()
        .where(Creative.badge == "ascensao", *_visible(paises, filtros))
        .order_by(Creative.score.desc(), Creative.id.desc())
        .limit(RISING_POOL)
    ).all()
    rows.sort(key=lambda r: (-_growth_points(r[0]), -float(r[0].score), -r[0].id))
    return _mark_analysis(db, [_card(r, hoje) for r in rows[:CARDS_LIMIT]])


# --------------------------------------------------------------------------- concorrentes


def _competitor_news(db: Session, agora: datetime) -> list[CompetitorNews]:
    itens = []
    for cid, nome in db.execute(select(Competitor.id, Competitor.name).order_by(Competitor.id)):
        diff = competitor_diff(db, cid, 1, agora)
        novos, pausados, escalados = len(diff["new"]), len(diff["paused"]), len(diff["scaled"])
        if novos or pausados or escalados:
            itens.append(
                CompetitorNews(
                    competitor_id=cid, name=nome, new_ads=novos, paused_ads=pausados,
                    scaled=escalados,
                )
            )
    itens.sort(key=lambda n: (-(n.new_ads + n.paused_ads + n.scaled), n.name.lower()))
    return itens[:NEWS_LIMIT]


# --------------------------------------------------------------------------- produtos


def _temperature_yesterday(
    db: Session, products: list[Product], hoje: date, agora: datetime
) -> dict[int, float]:
    """Temperatura estimada de ontem, com a mesma fórmula de hoje e os dados de ontem.

    A temperatura não é guardada por dia; o que existe são os `product_daily_stats` (anúncios e
    criativos ativos). Produto sem registro de ontem fica de fora (delta desconhecido).
    """
    ids = [p.id for p in products]
    if not ids:
        return {}
    ontem = hoje - timedelta(days=1)
    pesos = load_temperature_weights(db)
    stats = {
        r.product_id: r
        for r in db.execute(
            select(ProductDailyStat).where(
                ProductDailyStat.product_id.in_(ids), ProductDailyStat.day == ontem
            )
        ).scalars()
    }
    if not stats:
        return {}
    alvo = ontem - timedelta(days=7)
    series: dict[int, list[tuple[date, int]]] = {}
    for pid, dia, ads in db.execute(
        select(
            ProductDailyStat.product_id, ProductDailyStat.day, ProductDailyStat.active_ads
        ).where(
            ProductDailyStat.product_id.in_(list(stats)),
            ProductDailyStat.day >= alvo - timedelta(days=2),
            ProductDailyStat.day <= alvo + timedelta(days=2),
        )
    ):
        series.setdefault(pid, []).append((dia, ads))
    fim = agora - timedelta(hours=24)
    novos_72h = {
        pid: int(n)
        for pid, n in db.execute(
            select(Creative.product_id, func.count())
            .where(
                Creative.product_id.in_(list(stats)),
                Creative.qualified.is_(True),
                Creative.first_seen_at >= fim - VELOCITY_WINDOW,
                Creative.first_seen_at < fim,
            )
            .group_by(Creative.product_id)
        )
    }
    primeiro = db.execute(select(func.min(CreativeSnapshot.day))).scalar()
    system_days = max(0, (ontem - primeiro).days) if primeiro else 0

    saida: dict[int, float] = {}
    for p in products:
        st = stats.get(p.id)
        if st is None:
            continue
        base = None
        if series.get(p.id):
            base = min(series[p.id], key=lambda s: (abs((s[0] - alvo).days), s[0]))
        pct = delta = None
        if base is not None:
            delta = st.active_ads - base[1]
            pct = delta / max(base[1], 1) * 100.0
        res = temperature(
            TempInput(
                active_ads=st.active_ads,
                active_creatives=st.active_creatives,
                growth_pct=pct,
                new_creatives_72h=novos_72h.get(p.id, 0),
                system_days=system_days,
                today=ontem,
                growth_delta=delta,
            ),
            pesos,
            now=fim,
        )
        saida[p.id] = float(res.temperature)
    return saida


def _heating_products(
    db: Session,
    hoje: date,
    agora: datetime,
    paises: list[str] | None = None,
    filtros: tuple = (),
) -> list[HeatingProduct]:
    """Até 5 produtos com a maior alta de temperatura em 24 h.

    Com a estimativa de ontem, entram só os que subiram (delta > 0), do maior para o menor.
    Sem dado de ontem, `delta_24h` é nulo e vale a temperatura (maior primeiro), depois dos que
    têm delta. Com filtros, só entra produto que tem criativo qualificado dentro deles.
    """
    no_filtro = []
    if filtros:
        no_filtro.append(
            Product.id.in_(
                select(Creative.product_id)
                .outerjoin(LandingPage, LandingPage.id == Creative.landing_page_id)
                .where(
                    Creative.product_id.is_not(None), Creative.qualified.is_(True), *filtros
                )
            )
        )
    produtos = list(
        db.execute(
            select(Product)
            .where(
                Product.hidden.is_(False),
                Product.active_ads > 0,
                exists().where(Creative.product_id == Product.id, Creative.qualified.is_(True)),
                *([country_condition(Product.countries, paises)] if paises else []),
                *no_filtro,
            )
            .order_by(Product.temperature.desc(), Product.id)
            .limit(HEATING_CANDIDATES)
        ).scalars()
    )
    ontem = _temperature_yesterday(db, produtos, hoje, agora)
    com_delta: list[tuple[float, Product]] = []
    sem_delta: list[Product] = []
    for p in produtos:
        if p.id in ontem:
            delta = round(float(p.temperature) - ontem[p.id], 2)
            if delta > 0:
                com_delta.append((delta, p))
        else:
            sem_delta.append(p)
    com_delta.sort(key=lambda t: (-t[0], -float(t[1].temperature), t[1].id))
    ordem: list[tuple[float | None, Product]] = [*com_delta, *((None, p) for p in sem_delta)]
    ordem = ordem[:HEATING_LIMIT]
    tops = _top_creatives(db, [p.id for _, p in ordem if not p.image_path])
    return [
        HeatingProduct(
            id=p.id,
            name=p.title or p.domain,
            image_url=media_url(p.image_path),
            main_creative=(tops.get(p.id) or [None])[0],
            temperature=float(p.temperature),
            band=_band(p),
            delta_24h=delta,
            ads_active=p.active_ads,
        )
        for delta, p in ordem
    ]


# --------------------------------------------------------------------------- rota


@router.get("/today", response_model=TodayOut)
def get_today(
    country: list[str] | None = Query(None),
    adult_niche: list[str] | None = Query(None),
    health_niche: list[str] | None = Query(None),
    offer_type: Literal["dropshipping", "infoproduto", "outros"] | None = None,
    format: list[str] | None = Query(None),
    language: list[str] | None = Query(None),
    db: Session = Depends(get_db),
):
    paises = market_codes(country)
    filtros = _filter_conditions(
        [a for a in flatten(adult_niche) if a in ADULT_NICHES or a == ADULT_NICHE_ALL],
        offer_type,
        [f.lower() for f in flatten(format)],
        [v.lower() for v in flatten(language)],
        health_niches_valid(flatten(health_niche)),
    )
    agora = utcnow()
    hoje = local_day(agora)
    vazio = not db.execute(select(exists().where(Creative.id.is_not(None)))).scalar_one()
    collect = _collect_info(db, agora)
    return TodayOut(
        date=hoje,
        empty=vazio,
        collect=collect,
        new_champions=_new_champions(db, hoje, paises, filtros),
        rising=_rising(db, hoje, paises, filtros),
        trending=_trending(db, hoje, paises, filtros),
        countries=paises,
        competitor_news=_competitor_news(db, agora),
        heating_products=_heating_products(db, hoje, agora, paises, filtros),
        alerts=_alerts(db, collect, agora),
    )
