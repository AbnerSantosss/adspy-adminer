"""Escalando agora (plano v7): o que esquenta nos nichos sensíveis de um país e a nota de
"modelar e vender rápido" de cada oferta. Contrato: `adspy/schemas/sensitive_hot.py`.

Regra do usuário: país é filtro. Toda chamada olha um país só (`country`, duas letras); nada sai
misturado. Os números de cada oferta contam só os criativos que rodam no país pedido; só
`countries` da oferta olha todos os países.

- Base: criativo classificado `sensivel`, ativo, qualificado ou acompanhado (mesma base de
  `/sensitive/*`) e com o país em `creatives.countries`.
- Oferta: produto -> senão página de venda -> senão anunciante (`g:<page id interno>`).
- A nota (`adspy.scoring.hot`) é calculada no Python: o SQL agrega as `HOT_LIMIT` ofertas com
  mais anúncios ativos do país, o Python pontua, ordena e pagina. O resultado fica em memória
  por `HOT_TTL_S` segundos por país e filtro (`clear_hot_cache()` esquece tudo).

Ver [[plano-v7-escalando-e-digitais]].
"""

from __future__ import annotations

import re
import threading
import time as _time
from collections import Counter, defaultdict
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Text, and_, case, cast, distinct, func, literal, or_, select
from sqlalchemy.dialects.postgresql import aggregate_order_by, array_agg
from sqlalchemy.orm import Session

from adspy.api.routes._sensitive_query import sensitive_from, tz_now
from adspy.api.routes._shared import flatten, like_escape, today
from adspy.api.routes.sensitive import (
    _frequent,
    _offer_landing,
    _page_ref,
    _product_ref,
    _thumbs,
)
from adspy.db import get_db
from adspy.markets import GLOBAL, normalize_country
from adspy.models import Creative, CreativeSensitive, LandingPage, Page, Product
from adspy.schemas.sensitive_hot import (
    HotCountry,
    HotNiche,
    HotOffer,
    HotOfferList,
    HotOverview,
)
from adspy.scoring.hot import hot_score, niche_heat

router = APIRouter(prefix="/sensitive/hot", tags=["sensitive"])

HOT_LIMIT = 2000  # ofertas do país (as com mais anúncios ativos) que entram na nota
HOT_TTL_S = 300
HOT_CACHE_MAX = 64
NEW_DAYS = 7
COUNTRY_ERROR = "Escolha um país (código de duas letras, por exemplo US)."
UNKNOWN_FUNNEL = "desconhecido"

_cache_lock = threading.Lock()
_cache: dict[tuple, tuple[float, object]] = {}


def clear_hot_cache() -> None:
    """Esquece as listas guardadas (testes e correções manuais)."""
    with _cache_lock:
        _cache.clear()


def _cached(chave: tuple, calcular):
    agora = _time.monotonic()
    with _cache_lock:
        achado = _cache.get(chave)
        if achado is not None and agora - achado[0] < HOT_TTL_S:
            return achado[1]
    valor = calcular()
    with _cache_lock:
        if len(_cache) >= HOT_CACHE_MAX:
            for velha in sorted(_cache, key=lambda k: _cache[k][0])[: HOT_CACHE_MAX // 4]:
                _cache.pop(velha, None)
        _cache[chave] = (agora, valor)
    return valor


def hot_country(
    country: list[str] = Query(["US"], description="Um país só, duas letras"),
) -> str:
    """País pedido (UK vira GB). Vazio, dois países ou código inválido -> 422."""
    if len(country) != 1:
        raise HTTPException(status_code=422, detail=COUNTRY_ERROR)
    codigo = normalize_country(country[0])
    if not re.fullmatch(r"[A-Z]{2}", codigo):
        raise HTTPException(status_code=422, detail=COUNTRY_ERROR)
    return codigo


# ------------------------------------------------------------------ consultas comuns

# chave da oferta: produto -> senão página de venda -> senão anunciante
_LID = case((Creative.product_id.is_(None), Creative.landing_page_id))
_GID = case(
    (and_(Creative.product_id.is_(None), Creative.landing_page_id.is_(None)), Creative.page_id)
)
_KEY = func.coalesce(
    literal("p:", Text) + cast(Creative.product_id, Text),
    literal("l:", Text) + cast(Creative.landing_page_id, Text),
    literal("g:", Text) + cast(Creative.page_id, Text),
)


def _base() -> list:
    """Criativo sensível, ativo e qualificado ou acompanhado (sem país)."""
    return [
        CreativeSensitive.status == "sensivel",
        Creative.is_active.is_(True),
        or_(Creative.qualified.is_(True), Creative.sens_tracked.is_(True)),
    ]


def _in_country(pais: str):
    return Creative.countries.contains([pais])


def _new_since():
    return tz_now() - timedelta(days=NEW_DAYS)


def _weighted_growth():
    """Crescimento médio em 7 dias, ponderado pelos anúncios ativos (só quem tem dado)."""
    peso = case((Creative.growth_7d_pct.is_not(None), Creative.active_ads), else_=0)
    return func.sum(Creative.growth_7d_pct * Creative.active_ads) / func.nullif(
        func.sum(peso), 0
    )


def _float(valor) -> float | None:
    return round(float(valor), 1) if valor is not None else None


# ------------------------------------------------------------------ visão geral


def _countries(db: Session) -> list[HotCountry]:
    """Todos os países com sensível ativo, do maior para o menor (cada um contado à parte)."""
    sub = (
        sensitive_from(
            select(
                func.unnest(Creative.countries).label("country"),
                Creative.id.label("cid"),
                Creative.active_ads.label("ads"),
                _KEY.label("k"),
            )
        )
        .where(*_base())
        .subquery()
    )
    criativos = func.count(sub.c.cid)
    linhas = db.execute(
        select(
            sub.c.country,
            criativos.label("creatives"),
            func.count(distinct(sub.c.k)).label("offers"),
            func.coalesce(func.sum(sub.c.ads), 0).label("active_ads"),
        )
        .where(sub.c.country != GLOBAL, sub.c.country != "")
        .group_by(sub.c.country)
        .order_by(criativos.desc(), sub.c.country)
    ).all()
    return [
        HotCountry(
            country=r.country,
            creatives=int(r.creatives),
            offers=int(r.offers),
            active_ads=int(r.active_ads or 0),
        )
        for r in linhas
    ]


def _niches(db: Session, pais: str) -> list[HotNiche]:
    """Nichos (nicho principal) do país pedido, do mais quente para o menos."""
    nicho = CreativeSensitive.primary_niche
    linhas = db.execute(
        sensitive_from(
            select(
                nicho.label("niche"),
                func.count(distinct(_KEY)).label("offers"),
                func.count(Creative.id).label("creatives"),
                func.count(distinct(Creative.page_id)).label("advertisers"),
                func.coalesce(func.sum(Creative.active_ads), 0).label("active_ads"),
                func.count(Creative.id)
                .filter(Creative.first_seen_at >= _new_since())
                .label("new_7d"),
                _weighted_growth().label("growth"),
            )
        )
        .where(*_base(), _in_country(pais), nicho.is_not(None))
        .group_by(nicho)
    ).all()
    nichos = [
        HotNiche(
            niche=r.niche,
            offers=int(r.offers),
            creatives=int(r.creatives),
            advertisers=int(r.advertisers),
            active_ads=int(r.active_ads or 0),
            new_creatives_7d=int(r.new_7d),
            growth_7d_pct=_float(r.growth),
            heat=niche_heat(
                creatives=int(r.creatives),
                new_creatives_7d=int(r.new_7d),
                growth_7d_pct=_float(r.growth),
                active_ads=int(r.active_ads or 0),
                advertisers=int(r.advertisers),
            ),
        )
        for r in linhas
    ]
    nichos.sort(key=lambda n: (-n.heat, -n.active_ads, n.niche))
    return nichos


@router.get("/overview", response_model=HotOverview)
def hot_overview(pais: str = Depends(hot_country), db: Session = Depends(get_db)):
    """Seletor de países e nichos do país escolhido, ordenados pelo calor."""

    def calcular() -> HotOverview:
        return HotOverview(
            country=pais,
            countries=_countries(db),
            niches=_niches(db, pais),
            generated_at=tz_now(),
        )

    return _cached(("overview", pais), calcular)


# ------------------------------------------------------------------ ofertas: agregar e pontuar

SORT = Literal["nota", "crescimento", "novos", "ativos", "recentes"]
TOP_LIST = 6  # conceitos e ganchos mostrados por oferta


def _conditions(pais: str, nichos: list[str], funis: list[str], q: str | None) -> list:
    cs = CreativeSensitive
    conds = [*_base(), _in_country(pais)]
    if nichos:
        conds.append(cs.niches.overlap(nichos))
    if funis:
        conds.append(cs.funnel_type.in_(funis))
    for termo in (q or "").lower().split():
        conds.append(Creative.search_text.like(f"%{like_escape(termo)}%", escape="\\"))
    return conds


def _aggregate(db: Session, conds: list, min_active_ads: int | None, max_days: int | None,
               hide_dnm: bool) -> list:
    """As `HOT_LIMIT` ofertas do país com mais anúncios ativos, com os agregados da nota."""
    cs = CreativeSensitive
    ativos = func.coalesce(func.sum(Creative.active_ads), 0)
    inicio = func.min(Creative.start_date)
    funil = case((cs.funnel_type != UNKNOWN_FUNNEL, cs.funnel_type))
    stmt = (
        sensitive_from(
            select(
                Creative.product_id.label("pid"),
                _LID.label("lid"),
                _GID.label("gid"),
                func.count(Creative.id).label("creatives"),
                func.count(distinct(Creative.page_id)).label("advertisers"),
                ativos.label("active_ads"),
                func.count(Creative.id)
                .filter(Creative.first_seen_at >= _new_since())
                .label("new_7d"),
                _weighted_growth().label("growth"),
                func.coalesce(func.sum(Creative.growth_72h_delta), 0).label("delta"),
                func.min(Creative.first_seen_at).label("first_seen"),
                func.max(Creative.last_seen_at).label("last_seen"),
                inicio.label("start"),
                func.bool_or(cs.do_not_model).label("dnm"),
                func.bool_or(LandingPage.vsl_player.is_not(None)).label("has_vsl"),
                func.bool_or(
                    or_(Product.price_brl.is_not(None), LandingPage.price.is_not(None))
                ).label("has_price"),
                func.bool_or(
                    or_(LandingPage.checkout.is_not(None), LandingPage.store_platform.is_not(None))
                ).label("has_checkout"),
                func.count(Creative.id).filter(func.cardinality(cs.concepts) > 0).label("concepts"),
                func.count(Creative.id).filter(func.cardinality(cs.hooks) > 0).label("hooks"),
                func.mode().within_group(funil).label("funnel"),
                array_agg(
                    aggregate_order_by(
                        Creative.id,
                        Creative.active_ads.desc(),
                        Creative.score.desc(),
                        Creative.id.desc(),
                    )
                )[1].label("top_id"),
            )
        )
        .outerjoin(Product, Product.id == Creative.product_id)
        .where(*conds)
        .group_by(Creative.product_id, _LID, _GID)
    )
    if hide_dnm:
        stmt = stmt.having(~func.bool_or(cs.do_not_model))
    if min_active_ads is not None:
        stmt = stmt.having(ativos >= min_active_ads)
    if max_days is not None:
        stmt = stmt.having(inicio >= today() - timedelta(days=max_days))
    return db.execute(
        stmt.order_by(
            ativos.desc(), func.count(Creative.id).desc(), Creative.product_id, _LID, _GID
        ).limit(HOT_LIMIT)
    ).all()


def _key_of(pid, lid, gid) -> str:
    if pid is not None:
        return f"p:{pid}"
    if lid is not None:
        return f"l:{lid}"
    return f"g:{gid}"


def _scored(db: Session, conds: list, min_active_ads: int | None, max_days: int | None,
            hide_dnm: bool) -> list[tuple]:
    """(linha agregada, nota, dias no ar) de cada oferta do país."""
    hoje = today()
    saida = []
    for r in _aggregate(db, conds, min_active_ads, max_days, hide_dnm):
        dias = max(0, (hoje - r.start).days) if r.start is not None else (
            max(0, (hoje - r.first_seen.date()).days)
        )
        nota = hot_score(
            active_ads=int(r.active_ads or 0),
            new_creatives_7d=int(r.new_7d),
            growth_7d_pct=_float(r.growth),
            growth_72h_delta=int(r.delta or 0),
            days_active=dias,
            advertisers=int(r.advertisers),
            funnel_types=[r.funnel] if r.funnel else [],
            has_vsl=bool(r.has_vsl),
            has_price=bool(r.has_price),
            has_checkout=bool(r.has_checkout),
            concepts=int(r.concepts),
            hooks=int(r.hooks),
            do_not_model=bool(r.dnm),
        )
        saida.append((r, nota, dias))
    return saida


def _sort_key(sort: str):
    def chave(item):
        r, nota, _dias = item
        desempate = (-nota.score, -int(r.active_ads or 0), _key_of(r.pid, r.lid, r.gid))
        if sort == "crescimento":
            g = r.growth
            return (g is None, -float(g or 0), *desempate)
        if sort == "novos":
            return (-int(r.new_7d), *desempate)
        if sort == "ativos":
            return (-int(r.active_ads or 0), *desempate)
        if sort == "recentes":
            return (-r.first_seen.timestamp(), *desempate)
        return desempate

    return chave


# ------------------------------------------------------------------ ofertas: rota


def _group_condition(chaves: list[tuple]) -> object:
    pids = [pid for pid, _l, _g in chaves if pid is not None]
    lids = [lid for pid, lid, _g in chaves if pid is None and lid is not None]
    gids = [gid for pid, lid, gid in chaves if pid is None and lid is None]
    grupo = []
    if pids:
        grupo.append(Creative.product_id.in_(pids))
    if lids:
        grupo.append(and_(Creative.product_id.is_(None), Creative.landing_page_id.in_(lids)))
    if gids:
        grupo.append(
            and_(
                Creative.product_id.is_(None),
                Creative.landing_page_id.is_(None),
                Creative.page_id.in_(gids),
            )
        )
    return or_(*grupo)


@router.get("/offers", response_model=HotOfferList)
def hot_offers(
    pais: str = Depends(hot_country),
    niche: list[str] | None = Query(None),
    funnel: list[str] | None = Query(None),
    speed: Literal["rapido", "medio", "dificil"] | None = None,
    min_active_ads: int | None = Query(None, ge=0),
    max_days: int | None = Query(None, ge=0),
    hide_do_not_model: bool = True,
    q: str | None = None,
    sort: SORT = "nota",
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=60),
    db: Session = Depends(get_db),
):
    """Ofertas sensíveis escalando no país, pela nota de "modelar e vender rápido"."""
    nichos = sorted(set(flatten(niche)))
    funis = sorted(set(flatten(funnel)))
    busca = q.strip() if q and q.strip() else None
    conds = _conditions(pais, nichos, funis, busca)
    chave = ("offers", pais, tuple(nichos), tuple(funis), busca, min_active_ads, max_days,
             hide_do_not_model)
    todas = _cached(
        chave, lambda: _scored(db, conds, min_active_ads, max_days, hide_do_not_model)
    )
    if speed is not None:
        todas = [item for item in todas if item[1].speed == speed]
    ordenadas = sorted(todas, key=_sort_key(sort))
    total = len(ordenadas)
    pagina = ordenadas[(page - 1) * page_size : page * page_size]
    return HotOfferList(
        country=pais,
        items=_offers(db, pais, conds, pagina) if pagina else [],
        total=total,
        page=page,
        page_size=page_size,
    )


def _offers(db: Session, pais: str, conds: list, pagina: list[tuple]) -> list[HotOffer]:
    """Monta os cartões da página: produto, página de venda, anunciante, listas e miniatura."""
    chaves = [(r.pid, r.lid, r.gid) for r, _n, _d in pagina]
    grupo = _group_condition(chaves)
    extras: dict[str, dict[str, Counter]] = defaultdict(
        lambda: {k: Counter() for k in ("niche", "niches", "funnels", "concepts", "hooks", "ads")}
    )
    cs = CreativeSensitive
    for pid, lid, pgid, primario, nichos, funil, conceitos, ganchos, ads in db.execute(
        sensitive_from(
            select(
                Creative.product_id, Creative.landing_page_id, Creative.page_id,
                cs.primary_niche, cs.niches, cs.funnel_type, cs.concepts, cs.hooks,
                Creative.active_ads,
            )
        ).where(*conds, grupo)
    ):
        e = extras[_key_of(pid, lid, pgid)]
        if primario:
            e["niche"][primario] += 1
        e["niches"].update(nichos or [])
        if funil:
            e["funnels"][funil] += 1
        e["concepts"].update(conceitos or [])
        e["hooks"].update(ganchos or [])
        e["ads"][pgid] += int(ads or 0)

    paises: dict[str, Counter] = defaultdict(Counter)
    for pid, lid, pgid, lista in db.execute(
        sensitive_from(
            select(
                Creative.product_id, Creative.landing_page_id, Creative.page_id,
                Creative.countries,
            )
        ).where(*_base(), grupo)
    ):
        paises[_key_of(pid, lid, pgid)].update(p for p in lista or [] if p and p != GLOBAL)

    pids = [pid for pid, _l, _g in chaves if pid is not None]
    produtos = {
        p.id: p for p in db.scalars(select(Product).where(Product.id.in_(pids)))
    } if pids else {}
    tops = {
        c.id: c
        for c in db.scalars(
            select(Creative).where(Creative.id.in_([r.top_id for r, _n, _d in pagina]))
        )
    }
    lp_ids = {lid for pid, lid, _g in chaves if pid is None and lid is not None}
    lp_ids.update(p.landing_page_id for p in produtos.values() if p.landing_page_id)
    lp_ids.update(c.landing_page_id for c in tops.values() if c.landing_page_id)
    paginas_venda = {
        lp.id: lp for lp in db.scalars(select(LandingPage).where(LandingPage.id.in_(lp_ids)))
    } if lp_ids else {}
    anunciante_de = {
        k: max(e["ads"].items(), key=lambda kv: (kv[1], -kv[0]))[0]
        for k, e in extras.items()
        if e["ads"]
    }
    anunciantes = {
        p.id: p
        for p in db.scalars(select(Page).where(Page.id.in_(set(anunciante_de.values()))))
    } if anunciante_de else {}
    miniaturas = _thumbs(db, list(tops))

    itens: list[HotOffer] = []
    for r, nota, dias in pagina:
        chave = _key_of(r.pid, r.lid, r.gid)
        e = extras[chave]
        produto = produtos.get(r.pid) if r.pid is not None else None
        top = tops.get(r.top_id)
        lp_id = r.lid if r.pid is None else (
            (produto.landing_page_id if produto is not None else None)
            or (top.landing_page_id if top is not None else None)
        )
        lp = paginas_venda.get(lp_id) if lp_id is not None else None
        anunciante = anunciantes.get(anunciante_de.get(chave, r.gid))
        dominio = (produto.domain if produto is not None else None) or (
            lp.domain if lp is not None else None
        )
        titulo = (
            (produto.title if produto is not None else None)
            or (lp.title if lp is not None else None)
            or dominio
            or (anunciante.name if anunciante is not None else None)
            or chave
        )
        nichos = _frequent(e["niches"])
        principal = _frequent(e["niche"])
        itens.append(
            HotOffer(
                key=chave,
                title=titulo,
                domain=dominio,
                product=_product_ref(produto, lp) if produto is not None else None,
                landing=_offer_landing(lp) if lp is not None else None,
                page=_page_ref(anunciante) if anunciante is not None else None,
                niche=principal[0] if principal else (nichos[0] if nichos else None),
                niches=nichos,
                creatives=int(r.creatives),
                advertisers=int(r.advertisers),
                active_ads=int(r.active_ads or 0),
                new_creatives_7d=int(r.new_7d),
                growth_7d_pct=_float(r.growth),
                growth_72h_delta=int(r.delta or 0),
                days_active=dias,
                first_seen=r.first_seen,
                last_seen=r.last_seen,
                countries=_frequent(paises[chave]) or [pais],
                funnel_types=_frequent(e["funnels"]),
                checkout=(lp.checkout or lp.store_platform) if lp is not None else None,
                has_vsl=bool(r.has_vsl),
                price_brl=(
                    float(produto.price_brl)
                    if produto is not None and produto.price_brl is not None
                    else None
                ),
                concepts=_frequent(e["concepts"])[:TOP_LIST],
                hooks=_frequent(e["hooks"])[:TOP_LIST],
                model_score=nota.score,
                speed=nota.speed,
                reasons=list(nota.reasons),
                warnings=list(nota.warnings),
                do_not_model=bool(r.dnm),
                top_creative_id=int(r.top_id),
                thumb_url=miniaturas.get(r.top_id),
            )
        )
    return itens
