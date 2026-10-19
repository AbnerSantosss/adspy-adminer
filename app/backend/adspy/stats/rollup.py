"""Consolidação diária por página e por produto, contadores e temperatura dos produtos."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from adspy.jobs.scheduler import _day_bounds, get_setting, get_tz, local_day, utcnow
from adspy.models import (
    Creative,
    CreativeSnapshot,
    PageDailyStat,
    Product,
    ProductDailyStat,
)
from adspy.scoring.creative import growth_baseline, growth_pct
from adspy.scoring.opportunity_tasks import enqueue_opportunities
from adspy.scoring.product import TempInput, merge_weights, temperature

CAMPOS = ("active_creatives", "active_ads", "new_creatives", "paused_creatives")
PRODUCT_CAMPOS = ("active_creatives", "active_ads", "new_creatives")
VELOCITY_WINDOW = timedelta(hours=72)


def rollup_page_day(session: Session, day: date) -> int:
    """Preenche (ou atualiza) `page_daily_stats` do dia. Devolve quantas páginas ganharam linha.

    - active_creatives / active_ads: do `creative_snapshots` do dia (só criativos ativos);
    - new_creatives: criativos vistos pela primeira vez no dia (fuso do sistema);
    - paused_creatives: criativos com `inactive_since` igual ao dia.
    Idempotente: a chave é (page_id, day); rodar de novo recalcula as mesmas linhas.
    Páginas sem snapshot, novo nem pausado no dia não ganham linha.
    """
    stats: dict[int, dict[str, int]] = {}

    def linha(page_id: int) -> dict[str, int]:
        return stats.setdefault(page_id, dict.fromkeys(CAMPOS, 0))

    # toda página com snapshot no dia entra (com zeros se só tiver criativos inativos)
    for page_id in session.execute(
        select(Creative.page_id)
        .join(CreativeSnapshot, CreativeSnapshot.creative_id == Creative.id)
        .where(CreativeSnapshot.day == day)
        .distinct()
    ).scalars():
        linha(page_id)

    ativos = session.execute(
        select(
            Creative.page_id,
            func.count(),
            func.coalesce(func.sum(CreativeSnapshot.active_ads), 0),
        )
        .join(Creative, Creative.id == CreativeSnapshot.creative_id)
        .where(CreativeSnapshot.day == day, CreativeSnapshot.is_active.is_(True))
        .group_by(Creative.page_id)
    ).all()
    for page_id, n, ads in ativos:
        linha(page_id).update(active_creatives=int(n), active_ads=int(ads))

    ini, fim = _day_bounds(day, get_tz())
    novos = session.execute(
        select(Creative.page_id, func.count())
        .where(Creative.first_seen_at >= ini, Creative.first_seen_at < fim)
        .group_by(Creative.page_id)
    ).all()
    for page_id, n in novos:
        linha(page_id)["new_creatives"] = int(n)

    pausados = session.execute(
        select(Creative.page_id, func.count())
        .where(Creative.inactive_since == day)
        .group_by(Creative.page_id)
    ).all()
    for page_id, n in pausados:
        linha(page_id)["paused_creatives"] = int(n)

    if not stats:
        return 0
    valores = [{"page_id": pid, "day": day, **v} for pid, v in stats.items()]
    stmt = pg_insert(PageDailyStat).values(valores)
    stmt = stmt.on_conflict_do_update(
        index_elements=[PageDailyStat.page_id, PageDailyStat.day],
        set_={c: getattr(stmt.excluded, c) for c in CAMPOS},
    )
    session.execute(stmt)
    session.flush()
    return len(stats)


# --------------------------------------------------------------------------- produtos


def rollup_product_day(session: Session, day: date) -> int:
    """Preenche (ou atualiza) `product_daily_stats` do dia. Devolve quantos produtos ganharam linha.

    Só conta criativos qualificados que têm produto:
    - active_creatives / active_ads: do `creative_snapshots` do dia (só criativos ativos;
      `active_ads` é a soma dos anúncios ativos desses criativos);
    - new_creatives: criativos vistos pela primeira vez no dia (fuso do sistema).
    Idempotente: a chave é (product_id, day). Produto sem snapshot nem criativo novo no dia
    não ganha linha.
    """
    stats: dict[int, dict[str, int]] = {}

    def linha(product_id: int) -> dict[str, int]:
        return stats.setdefault(product_id, dict.fromkeys(PRODUCT_CAMPOS, 0))

    base = (Creative.product_id.is_not(None), Creative.qualified.is_(True))
    # todo produto com snapshot no dia entra (com zeros se só tiver criativos inativos)
    for product_id in session.execute(
        select(Creative.product_id)
        .join(CreativeSnapshot, CreativeSnapshot.creative_id == Creative.id)
        .where(CreativeSnapshot.day == day, *base)
        .distinct()
    ).scalars():
        linha(product_id)

    ativos = session.execute(
        select(
            Creative.product_id,
            func.count(),
            func.coalesce(func.sum(CreativeSnapshot.active_ads), 0),
        )
        .join(Creative, Creative.id == CreativeSnapshot.creative_id)
        .where(CreativeSnapshot.day == day, CreativeSnapshot.is_active.is_(True), *base)
        .group_by(Creative.product_id)
    ).all()
    for product_id, n, ads in ativos:
        linha(product_id).update(active_creatives=int(n), active_ads=int(ads))

    ini, fim = _day_bounds(day, get_tz())
    novos = session.execute(
        select(Creative.product_id, func.count())
        .where(Creative.first_seen_at >= ini, Creative.first_seen_at < fim, *base)
        .group_by(Creative.product_id)
    ).all()
    for product_id, n in novos:
        linha(product_id)["new_creatives"] = int(n)

    if not stats:
        return 0
    valores = [{"product_id": pid, "day": day, **v} for pid, v in stats.items()]
    stmt = pg_insert(ProductDailyStat).values(valores)
    stmt = stmt.on_conflict_do_update(
        index_elements=[ProductDailyStat.product_id, ProductDailyStat.day],
        set_={c: getattr(stmt.excluded, c) for c in PRODUCT_CAMPOS},
    )
    session.execute(stmt)
    session.flush()
    return len(stats)


def refresh_product_counters(session: Session) -> int:
    """Recalcula `active_creatives`, `active_ads`, `pages_count` e `countries` dos produtos.

    Considera só criativos qualificados. Os contadores vêm dos criativos ATIVOS; `countries` é
    a união dos países dos criativos ativos (se não houver ativo, dos qualificados). Devolve
    quantos produtos tiveram algum valor alterado (rodar de novo em seguida devolve 0).
    """
    cond = (Creative.product_id.is_not(None), Creative.qualified.is_(True))
    ativos = {
        pid: (int(n), int(ads), int(paginas))
        for pid, n, ads, paginas in session.execute(
            select(
                Creative.product_id,
                func.count(),
                func.coalesce(func.sum(Creative.active_ads), 0),
                func.count(func.distinct(Creative.page_id)),
            )
            .where(Creative.is_active.is_(True), *cond)
            .group_by(Creative.product_id)
        )
    }

    def paises(*extra) -> dict[int, set[str]]:
        saida: dict[int, set[str]] = defaultdict(set)
        rows = session.execute(
            select(Creative.product_id, func.unnest(Creative.countries).label("c"))
            .where(*cond, *extra)
            .distinct()
        )
        for pid, c in rows:
            if c:
                saida[pid].add(c)
        return saida

    paises_ativos = paises(Creative.is_active.is_(True))
    paises_todos = paises()

    alterados = 0
    for prod in session.execute(select(Product)).scalars():
        n, ads, paginas = ativos.get(prod.id, (0, 0, 0))
        lista = sorted(paises_ativos.get(prod.id) or paises_todos.get(prod.id) or set())
        atual = (
            prod.active_creatives, prod.active_ads, prod.pages_count, sorted(prod.countries or [])
        )
        if (n, ads, paginas, lista) == atual:
            continue
        prod.active_creatives, prod.active_ads, prod.pages_count = n, ads, paginas
        prod.countries = lista
        prod.updated_at = func.now()
        alterados += 1
    session.flush()
    return alterados


def load_temperature_weights(session: Session) -> dict[str, float]:
    """Pesos da temperatura em `settings`, completos com os padrões."""
    return merge_weights(get_setting(session, "temperature_weights"))


def score_products(session: Session, now: datetime | None = None) -> int:
    """Calcula temperatura, decomposição e confiança de todo produto com criativo qualificado.

    - `system_days`: hoje − menor `creative_snapshots.day` (0 se ainda não há snapshot);
    - histórico do produto (define a confiança): hoje − menor snapshot dos criativos dele,
      limitado a `system_days`;
    - crescimento: `product_daily_stats` mais próximo de hoje − 7 (de hoje − 9 a hoje − 5)
      comparado com `products.active_ads`; sem isso, o sinal sai da conta;
    - velocidade: criativos qualificados do produto vistos pela primeira vez nas últimas 72 h.
    Rode `refresh_product_counters` antes. No fim enfileira `score_opportunities` de todos os
    produtos (dedupe: um pedido pendente só). Devolve quantos produtos foram calculados.
    """
    agora = now or utcnow()
    hoje = local_day(agora)
    pesos = load_temperature_weights(session)

    primeiro = session.execute(select(func.min(CreativeSnapshot.day))).scalar()
    system_days = max(0, (hoje - primeiro).days) if primeiro else 0

    cond = (Creative.product_id.is_not(None), Creative.qualified.is_(True))
    com_criativo = set(
        session.execute(select(Creative.product_id).where(*cond).distinct()).scalars()
    )
    if not com_criativo:
        return 0

    historico = dict(
        session.execute(
            select(Creative.product_id, func.min(CreativeSnapshot.day))
            .join(CreativeSnapshot, CreativeSnapshot.creative_id == Creative.id)
            .where(*cond)
            .group_by(Creative.product_id)
        ).all()
    )
    novos_72h = {
        pid: int(n)
        for pid, n in session.execute(
            select(Creative.product_id, func.count())
            .where(*cond, Creative.first_seen_at >= agora - VELOCITY_WINDOW)
            .group_by(Creative.product_id)
        )
    }
    series: dict[int, list[tuple[date, int]]] = defaultdict(list)
    for pid, dia, ads in session.execute(
        select(ProductDailyStat.product_id, ProductDailyStat.day, ProductDailyStat.active_ads)
        .where(
            ProductDailyStat.day >= hoje - timedelta(days=9),
            ProductDailyStat.day <= hoje - timedelta(days=5),
        )
    ):
        series[pid].append((dia, ads))

    n = 0
    for prod in session.execute(
        select(Product).where(Product.id.in_(com_criativo)).order_by(Product.id)
    ).scalars():
        base = growth_baseline(series.get(prod.id, []), hoje)
        pct = delta = None
        if base is not None:
            delta = prod.active_ads - base[1]
            pct = growth_pct(prod.active_ads, base[1])
        primeiro_dia = historico.get(prod.id)
        res = temperature(
            TempInput(
                active_ads=prod.active_ads,
                active_creatives=prod.active_creatives,
                growth_pct=pct,
                new_creatives_72h=novos_72h.get(prod.id, 0),
                system_days=system_days,
                today=hoje,
                growth_delta=delta,
                history_days=(
                    min(system_days, max(0, (hoje - primeiro_dia).days)) if primeiro_dia else 0
                ),
            ),
            pesos,
            now=agora,
        )
        prod.temperature = res.temperature
        prod.temp_breakdown = res.breakdown
        prod.confidence = res.confidence
        n += 1
    # a oportunidade usa os contadores e o crescimento recém-calculados (plano v4)
    enqueue_opportunities(session)
    session.flush()
    return n
