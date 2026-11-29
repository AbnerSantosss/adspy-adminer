"""Tarefas `classify_categories` e `score_opportunities` (fila `compute`, plano v4 T1).

`classify_categories` — categoria e ruído ([[taxonomia-de-nichos]]):
- payload `{"creative_ids": [...]}`, `{"page_id": id}` ou `{"all": true}`;
- criativo: `category`, `category_score`, `category_source='regra'`, `is_noise` e
  `noise_reason` por `adspy.taxonomy.classify` (texto do anúncio + título do produto e da página
  de venda; trecho da página de venda com peso menor; categorias da página do Facebook; link).
  Criativo com `category_source='manual'` mantém a categoria (o ruído passa a seguir ela);
- produto (dos criativos tocados): `category` pela maioria ponderada (soma de `category_score`)
  dos criativos que não são ruído, `niche_tags` com todas as categorias de produto que
  apareceram e `is_noise` quando a maioria dos criativos é ruído;
- depois enfileira `score_opportunities` dos produtos tocados (ou de todos, com `all`).

`score_opportunities` — Opportunity Score ([[auditoria-filtros-produtos]] §8):
- payload `{"product_ids": [...]}` ou `{"all": true}` (vazio também vale todos);
- por produto não oculto: junta os sinais dos criativos, converte o preço para reais
  (`price_brl`, com correção de moeda quando o valor não faz sentido), faz a conta de
  precificação (`pricing`; o preço de venda informado em `pricing_input.sale_price_brl` vence o
  da loja), calcula `br_fit`, `saturation`, `reg_risk`, `opportunity`,
  `opp_breakdown` (saída de `opportunity.compute` + `inputs` usados), `opp_confidence`,
  `evidence_level` e `opp_scored_at`. Em lotes de 500, um commit por lote.
"""

from __future__ import annotations

import hashlib
import logging
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import BigInteger, cast, func, select
from sqlalchemy.orm import Session

from adspy import taxonomy
from adspy.jobs import queue
from adspy.jobs.handlers import register
from adspy.jobs.scheduler import get_setting, local_day, utcnow
from adspy.models import (
    Ad,
    Creative,
    CreativeSnapshot,
    LandingPage,
    Page,
    Product,
    ProductDailyStat,
)
from adspy.pricing import calc
from adspy.pricing.fx import rate_for, to_brl, to_decimal
from adspy.scoring import opportunity
from adspy.scoring.creative import growth_baseline, growth_pct
from adspy.seeds.data import SETTINGS_DEFAULTS_STATIC

log = logging.getLogger(__name__)

QUEUE_COMPUTE = "compute"
CLASSIFY_KIND = "classify_categories"
OPPORTUNITY_KIND = "score_opportunities"
CLASSIFY_PRIORITY = 20  # logo depois da nota dos criativos (15)
OPPORTUNITY_PRIORITY = 30
BATCH_SIZE = 500
RECURRENCE_DAYS = 14
MAX_TEXTS = 20  # textos de anúncio por produto usados em br_fit e risco
MANUAL = "manual"
RULE = "regra"

# câmbio de reserva para moedas fora de `settings.fx_rates` (valor sempre marcado estimado)
FALLBACK_RATES: dict[str, float] = {
    "PYG": 0.00072, "UYU": 0.135, "BOB": 0.78, "CAD": 3.95, "AUD": 3.55, "NZD": 3.25,
    "SEK": 0.52, "NOK": 0.51, "DKK": 0.79, "CHF": 6.30, "PLN": 1.38, "CZK": 0.24,
    "GTQ": 0.70, "CRC": 0.0107, "DOP": 0.090, "HNL": 0.21, "NIO": 0.147, "VES": 0.15,
    "INR": 0.064, "ZAR": 0.30, "JPY": 0.036, "AED": 1.47, "SAR": 1.44, "TRY": 0.16,
    "HUF": 0.015, "RON": 1.18, "ILS": 1.47, "PHP": 0.094, "MYR": 1.20, "SGD": 4.15,
}
COUNTRY_CURRENCY: dict[str, str] = {
    "BR": "BRL", "US": "USD", "EC": "USD", "SV": "USD", "PA": "USD", "PR": "USD",
    "MX": "MXN", "CO": "COP", "CL": "CLP", "PE": "PEN", "AR": "ARS", "PY": "PYG",
    "UY": "UYU", "BO": "BOB", "GT": "GTQ", "CR": "CRC", "DO": "DOP", "HN": "HNL",
    "GB": "GBP", "CA": "CAD", "AU": "AUD", "NZ": "NZD", "SE": "SEK", "NO": "NOK",
    "DK": "DKK", "CH": "CHF", "PL": "PLN", "CZ": "CZK", "HU": "HUF", "RO": "RON",
    "DE": "EUR", "FR": "EUR", "IT": "EUR", "ES": "EUR", "PT": "EUR", "NL": "EUR",
    "BE": "EUR", "AT": "EUR", "IE": "EUR", "FI": "EUR", "GR": "EUR", "SK": "EUR",
    "IN": "INR", "ZA": "ZAR", "JP": "JPY", "AE": "AED", "SA": "SAR", "TR": "TRY",
}
PRICE_SANE = (5.0, 5000.0)  # fora disso o preço em R$ é suspeito
PRICE_FIXED = (10.0, 2000.0)  # a moeda corrigida só vale se cair aqui


def _setting(session: Session, key: str) -> Any:
    valor = get_setting(session, key)
    return valor if valor is not None else SETTINGS_DEFAULTS_STATIC.get(key)


# ------------------------------------------------------------------ enfileiramento


def enqueue_classify(
    session: Session, *, creative_ids: Iterable[int] | None = None, page_id: int | None = None,
    all_: bool = False,
):
    """Enfileira `classify_categories` com dedupe (mesmo pedido pendente não duplica)."""
    if all_:
        payload, dedupe = {"all": True}, "classify:all"
    elif page_id is not None:
        payload, dedupe = {"page_id": int(page_id)}, f"classify:page:{int(page_id)}"
    else:
        ids = sorted({int(i) for i in creative_ids or []})
        if not ids:
            return None
        digest = hashlib.sha1(",".join(map(str, ids)).encode()).hexdigest()[:16]
        payload, dedupe = {"creative_ids": ids}, f"classify:ids:{digest}"
    return queue.enqueue(
        session, QUEUE_COMPUTE, CLASSIFY_KIND, payload, dedupe_key=dedupe,
        priority=CLASSIFY_PRIORITY,
    )


def enqueue_opportunities(session: Session, product_ids: Iterable[int] | None = None):
    """Enfileira `score_opportunities` (todos os produtos quando `product_ids` é None)."""
    if product_ids is None:
        payload, dedupe = {"all": True}, "opportunity:all"
    else:
        ids = sorted({int(i) for i in product_ids})
        if not ids:
            return None
        digest = hashlib.sha1(",".join(map(str, ids)).encode()).hexdigest()[:16]
        payload, dedupe = {"product_ids": ids}, f"opportunity:ids:{digest}"
    return queue.enqueue(
        session, QUEUE_COMPUTE, OPPORTUNITY_KIND, payload, dedupe_key=dedupe,
        priority=OPPORTUNITY_PRIORITY,
    )


# ------------------------------------------------------------------ classificação


def classify_creative_ids(session: Session, ids: Sequence[int]) -> tuple[int, set[int]]:
    """Classifica um lote de criativos. Não faz commit. Devolve (quantos, produtos tocados)."""
    lista = sorted({int(i) for i in ids})
    if not lista:
        return 0, set()
    rows = session.execute(
        select(Creative, Page.categories, LandingPage, Product.title)
        .join(Page, Page.id == Creative.page_id)
        .outerjoin(LandingPage, LandingPage.id == Creative.landing_page_id)
        .outerjoin(Product, Product.id == Creative.product_id)
        .where(Creative.id.in_(lista))
    ).all()
    produtos: set[int] = set()
    for c, cats, lp, titulo_produto in rows:
        if c.product_id is not None:
            produtos.add(c.product_id)
        if c.category_source == MANUAL and c.category:
            c.is_noise = c.category in taxonomy.NOISE_CATEGORIES
            c.noise_reason = f"manual: {c.category}" if c.is_noise else None
            continue
        res = taxonomy.classify(
            [c.body_text, c.title, c.link_description, titulo_produto, lp.title if lp else None],
            cats,
            (lp.final_url if lp else None) or c.link_url,
            extra_text=[lp.text_excerpt if lp else None],
        )
        c.category = res["category"]
        c.category_score = float(res["score"])
        c.category_source = RULE
        c.is_noise = bool(res["is_noise"])
        c.noise_reason = res["noise_reason"]
    session.flush()
    return len(rows), produtos


def classify_products(session: Session, product_ids: Iterable[int]) -> int:
    """`category`, `niche_tags` e `is_noise` dos produtos pelos criativos. Não faz commit."""
    ids = sorted({int(i) for i in product_ids})
    n = 0
    for i in range(0, len(ids), BATCH_SIZE):
        lote = ids[i : i + BATCH_SIZE]
        por_produto: dict[int, list[tuple]] = defaultdict(list)
        for row in session.execute(
            select(
                Creative.product_id, Creative.category, Creative.category_score,
                Creative.category_source, Creative.is_noise, Creative.noise_reason,
            ).where(Creative.product_id.in_(lote))
        ):
            por_produto[row[0]].append(tuple(row[1:]))
        for prod in session.execute(select(Product).where(Product.id.in_(lote))).scalars():
            aggregate_product(prod, por_produto.get(prod.id, []))
            n += 1
    session.flush()
    return n


def aggregate_product(prod: Product, criativos: Sequence[tuple]) -> None:
    """Aplica a maioria ponderada. `criativos`: (category, score, source, is_noise, reason)."""
    if not criativos:
        prod.category, prod.niche_tags, prod.is_noise, prod.noise_reason = None, [], False, None
        return
    limpos = [c for c in criativos if not c[3]]
    ruido = [c for c in criativos if c[3]]
    pesos: Counter[str] = Counter()
    for cat, score, fonte, _noise, _ in limpos or criativos:
        if not cat:
            continue
        peso = 1.0 if fonte == MANUAL else max(float(score or 0), 0.05)
        pesos[cat] += peso
    especificas = {k: v for k, v in pesos.items() if k != taxonomy.OUTROS}
    if especificas:
        categoria = max(sorted(especificas), key=lambda k: especificas[k])
        # "outros" só ganha se for muito maior que a melhor categoria específica
        if pesos.get(taxonomy.OUTROS, 0) > 3 * especificas[categoria]:
            categoria = taxonomy.OUTROS
    else:
        categoria = taxonomy.OUTROS if pesos else None
    prod.category = categoria
    tags = {c[0] for c in limpos if c[0] in taxonomy.PRODUCT_CATEGORIES}
    prod.niche_tags = sorted(tags - {taxonomy.OUTROS})
    prod.is_noise = len(ruido) > len(limpos)
    if prod.is_noise:
        motivos = Counter((c[4] or "ruído").split(" (")[0] for c in ruido)
        prod.noise_reason = max(sorted(motivos), key=lambda k: motivos[k])
    else:
        prod.noise_reason = None


def classify_all(session: Session, *, batch_size: int = BATCH_SIZE, commit: bool = True) -> int:
    """Classifica todos os criativos em lotes e depois todos os produtos."""
    total = 0
    ultimo = 0
    produtos: set[int] = set()
    while True:
        ids = session.execute(
            select(Creative.id).where(Creative.id > ultimo).order_by(Creative.id).limit(batch_size)
        ).scalars().all()
        if not ids:
            break
        n, tocados = classify_creative_ids(session, ids)
        total += n
        produtos |= tocados
        ultimo = ids[-1]
        if commit:
            session.commit()
    todos = session.execute(select(Product.id)).scalars().all()
    classify_products(session, todos)
    if commit:
        session.commit()
    log.info("classify_categories: %s criativo(s) e %s produto(s)", total, len(todos))
    return total


@register(CLASSIFY_KIND)
def classify_categories(session: Session, payload: dict) -> None:
    payload = payload or {}
    if payload.get("all"):
        classify_all(session)
        enqueue_opportunities(session)
        session.commit()
        return
    ids: set[int] = {int(i) for i in payload.get("creative_ids") or []}
    page_id = payload.get("page_id")
    if page_id is not None:
        ids.update(
            session.execute(select(Creative.id).where(Creative.page_id == int(page_id)))
            .scalars().all()
        )
    if not ids:
        log.info("classify_categories: nada para classificar (payload %s)", payload)
        return
    lista = sorted(ids)
    total = 0
    produtos: set[int] = set()
    for i in range(0, len(lista), BATCH_SIZE):
        n, tocados = classify_creative_ids(session, lista[i : i + BATCH_SIZE])
        total += n
        produtos |= tocados
    classify_products(session, produtos)
    enqueue_opportunities(session, produtos)
    session.commit()
    log.info("classify_categories: %s criativo(s), %s produto(s)", total, len(produtos))


# ------------------------------------------------------------------ preço em reais


def convert_price(
    amount: Any,
    currency: str | None,
    countries: Iterable[str] | None,
    rates: Mapping[str, Any] | None,
) -> tuple[float | None, bool, dict | None]:
    """(preço em R$, estimado, correção de moeda `{from, to}` ou None).

    Usa `settings.fx_rates`; moeda fora dela usa `FALLBACK_RATES` (estimado). Sem moeda, tenta
    a moeda do país do produto. Quando o valor em reais sai de R$ 5 a R$ 5.000, tenta a moeda
    local dos países do produto e aceita a primeira que cair entre R$ 10 e R$ 2.000 (a página
    mostrava pesos, a moeda veio como dólar etc.); a correção é sempre estimada.
    """
    valor = to_decimal(amount)
    if valor is None or valor <= 0:
        return None, True, None
    tabela = dict(FALLBACK_RATES)
    tabela.update({k: v for k, v in (rates or {}).items() if k != "updated_at"})
    oficiais = {k.upper() for k in (rates or {}) if rate_for(k, rates) is not None} | {"BRL"}

    def em_reais(moeda: str | None) -> float | None:
        brl, _ = to_brl(valor, moeda, tabela)
        return float(brl) if brl is not None else None

    codigo = (currency or "").strip().upper() or None
    locais: list[str] = []
    for pais in countries or []:
        moeda = COUNTRY_CURRENCY.get(str(pais).upper())
        if moeda and moeda not in locais:
            locais.append(moeda)

    if codigo is None:
        for moeda in locais:
            brl = em_reais(moeda)
            if brl is not None and PRICE_FIXED[0] <= brl <= PRICE_FIXED[1]:
                return round(brl, 2), True, {"from": None, "to": moeda}
        return None, True, None

    brl = em_reais(codigo)
    estimado = codigo not in oficiais
    if brl is not None and PRICE_SANE[0] <= brl <= PRICE_SANE[1]:
        return round(brl, 2), estimado, None
    for moeda in locais:
        if moeda == codigo:
            continue
        outro = em_reais(moeda)
        if outro is not None and PRICE_FIXED[0] <= outro <= PRICE_FIXED[1]:
            return round(outro, 2), True, {"from": codigo, "to": moeda}
    if brl is None:
        return None, True, None
    return round(brl, 2), True, None  # suspeito, mas sem moeda melhor


# ------------------------------------------------------------------ sinais e nota


def _days_active(start: date | None, ativo: bool, parado_em: date | None, hoje: date):
    if start is None:
        return None
    fim = hoje if ativo else (parado_em or hoje)
    return max(0, (fim - start).days)


def _load_batch(session: Session, ids: Sequence[int], hoje: date) -> dict[str, Any]:
    """Tudo o que o lote de produtos precisa, em poucas consultas."""
    criativos: dict[int, list] = defaultdict(list)
    for row in session.execute(
        select(
            Creative.id, Creative.product_id, Creative.page_id, Creative.start_date,
            Creative.is_active, Creative.inactive_since, Creative.replicas,
            Creative.media_phash.is_not(None).label("tem_phash"), Creative.countries,
            Creative.language, Creative.body_text, Creative.title, Creative.is_noise,
            Creative.qualified, Creative.landing_page_id,
        ).where(Creative.product_id.in_(list(ids)))
    ):
        criativos[row.product_id].append(row)

    recorrencia: dict[int, int] = {}
    for pid, n in session.execute(
        select(Creative.product_id, func.count(func.distinct(CreativeSnapshot.day)))
        .join(CreativeSnapshot, CreativeSnapshot.creative_id == Creative.id)
        .where(
            Creative.product_id.in_(list(ids)),
            CreativeSnapshot.is_active.is_(True),
            CreativeSnapshot.day > hoje - timedelta(days=RECURRENCE_DAYS),
            CreativeSnapshot.day <= hoje,
        )
        .group_by(Creative.product_id)
    ):
        recorrencia[pid] = int(n)

    series: dict[int, list[tuple[date, int]]] = defaultdict(list)
    for pid, dia, ads in session.execute(
        select(ProductDailyStat.product_id, ProductDailyStat.day, ProductDailyStat.active_ads)
        .where(
            ProductDailyStat.product_id.in_(list(ids)),
            ProductDailyStat.day >= hoje - timedelta(days=9),
            ProductDailyStat.day <= hoje - timedelta(days=5),
        )
    ):
        series[pid].append((dia, ads))

    alcance: dict[int, int] = defaultdict(int)
    por_criativo = (
        select(
            Creative.product_id.label("pid"),
            func.max(cast(Ad.eu_reach["total"].as_string(), BigInteger)).label("total"),
        )
        .join(Ad, Ad.creative_id == Creative.id)
        .where(Creative.product_id.in_(list(ids)), Ad.eu_reach.is_not(None))
        .group_by(Creative.product_id, Creative.id)
        .subquery()
    )
    for pid, total in session.execute(
        select(por_criativo.c.pid, func.sum(por_criativo.c.total)).group_by(por_criativo.c.pid)
    ):
        alcance[pid] = int(total or 0)

    landing_ids = {
        r.landing_page_id for rows in criativos.values() for r in rows if r.landing_page_id
    }
    return {"criativos": criativos, "recorrencia": recorrencia, "series": series,
            "alcance": alcance, "landing_ids": landing_ids}


def product_signals(
    prod: Product,
    criativos: Sequence[Any],
    landing: LandingPage | None,
    *,
    hoje: date,
    has_history: bool,
    recurrence: int | None,
    series: Sequence[tuple[date, int]],
    eu_reach: int,
    rates: Mapping[str, Any] | None,
    pricing_defaults: Mapping[str, Any] | None,
    priority_categories: Iterable[str],
) -> tuple[dict, dict, dict]:
    """(sinais para `opportunity.compute`, pricing, inputs/derivados para o breakdown)."""
    usados = [c for c in criativos if not c.is_noise] or list(criativos)
    qualificados = [c for c in usados if c.qualified]
    usados = qualificados or usados

    dias = [
        d for c in usados
        if (d := _days_active(c.start_date, c.is_active, c.inactive_since, hoje)) is not None
    ]
    longevidade = max(dias) if dias else None
    paginas = {c.page_id for c in usados}
    com_phash = [c for c in usados if c.tem_phash]
    copias = max((c.replicas or 1) for c in com_phash) - 1 if com_phash else None
    paises = sorted(set(prod.countries or []) or {p for c in usados for p in c.countries or []})
    idiomas = sorted({c.language for c in usados if c.language})
    paginas_br = len({c.page_id for c in usados if "BR" in (c.countries or [])})
    pausa = sum(1 for c in usados if not c.is_active) / len(usados) if usados else None

    crescimento = None
    base = growth_baseline(list(series), hoje)
    if base is not None:
        crescimento = round(growth_pct(prod.active_ads, base[1]), 1)

    preco_bruto, moeda = prod.price, prod.currency
    if preco_bruto is None and landing is not None:
        preco_bruto, moeda = landing.price, landing.currency
    price_brl, preco_estimado, correcao = convert_price(preco_bruto, moeda, paises, rates)
    # preço que o usuário pretende cobrar (tela de precificação) vence o preço da loja na conta
    entrada = prod.pricing_input or {}
    venda = to_decimal(entrada.get("sale_price_brl"))
    preco_conta = float(venda) if venda is not None and venda > 0 else price_brl
    pricing = calc.compute(preco_conta, entrada, pricing_defaults)

    textos = [prod.title, landing.title if landing else None]
    textos += [c.body_text for c in usados[:MAX_TEXTS]]
    textos += [c.title for c in usados[:MAX_TEXTS]]
    plataforma = landing.store_platform if landing else None
    fit, fit_motivos = opportunity.br_fit(
        countries=paises, languages=idiomas, price_brl=price_brl, store_platform=plataforma,
        category=prod.category, priority_categories=priority_categories, text=textos,
    )
    risco, _ = opportunity.reg_risk(
        textos + [landing.text_excerpt if landing else None], prod.category
    )
    saturacao = opportunity.saturation(paginas_br, longevidade, pausa)
    # só títulos: o texto longo do anúncio dava falso alarme (ver `br_barriers`)
    barreiras = opportunity.br_barriers(
        [prod.title, landing.title if landing else None] + [c.title for c in usados[:MAX_TEXTS]],
        prod.category,
    )

    sinais = {
        "longevity_days": longevidade,
        "variations": len(usados) or None,
        "recurrence_days": recurrence if has_history else None,
        "growth_pct": crescimento,
        "similar": copias,
        "advertisers": len(paginas) or None,
        "markets": len(paises) or None,
        "br_fit": fit,
        "cpa_max": pricing.get("cpa_max") if pricing.get("sale_price") is not None else None,
        "saturation": saturacao if usados else None,
        "reg_risk": risco,  # só dado gravado: não entra na nota
        "brazil_match": prod.brazil_match,
        "eu_reach": eu_reach or None,
    }
    inputs = {
        "creatives": len(usados),
        "creatives_total": len(criativos),
        "pages": len(paginas),
        "pages_br": paginas_br,
        "countries": paises,
        "languages": idiomas,
        "pause_rate": round(pausa, 3) if pausa is not None else None,
        "price": float(preco_bruto) if preco_bruto is not None else None,
        "currency": moeda,
        "price_brl": price_brl,
        "price_estimated": preco_estimado if price_brl is not None else None,
        "currency_fixed": correcao,
        "store_platform": plataforma,
        "category": prod.category,
        "br_fit_reasons": fit_motivos,
        "br_barriers": barreiras,
        "eu_reach": eu_reach or None,
        # saiu da nota (mede a coleta, não o anúncio); fica guardado como dado
        "recurrence_days": sinais["recurrence_days"],
    }
    return sinais, pricing, inputs


def score_product_ids(
    session: Session, ids: Sequence[int], *, now: datetime | None = None,
    config: dict | None = None,
) -> int:
    """Calcula e grava a oportunidade de um lote de produtos não ocultos. Não faz commit."""
    lista = sorted({int(i) for i in ids})
    if not lista:
        return 0
    agora = now or utcnow()
    hoje = local_day(agora)
    cfg = config or load_config(session)
    dados = _load_batch(session, lista, hoje)
    landings = {
        lp.id: lp for lp in session.execute(
            select(LandingPage).where(
                LandingPage.id.in_(
                    dados["landing_ids"]
                    | set(session.execute(
                        select(Product.landing_page_id).where(
                            Product.id.in_(lista), Product.landing_page_id.is_not(None)
                        )
                    ).scalars())
                )
            )
        ).scalars()
    }
    n = 0
    for prod in session.execute(
        select(Product).where(Product.id.in_(lista), Product.hidden.is_(False))
    ).scalars():
        criativos = dados["criativos"].get(prod.id, [])
        landing = landings.get(prod.landing_page_id) if prod.landing_page_id else None
        if landing is None:
            for c in criativos:
                if c.landing_page_id in landings:
                    landing = landings[c.landing_page_id]
                    break
        sinais, pricing, inputs = product_signals(
            prod, criativos, landing,
            hoje=hoje,
            has_history=cfg["has_history"],
            recurrence=dados["recorrencia"].get(prod.id, 0),
            series=dados["series"].get(prod.id, []),
            eu_reach=dados["alcance"].get(prod.id, 0),
            rates=cfg["fx_rates"],
            pricing_defaults=cfg["pricing_defaults"],
            priority_categories=cfg["priority_categories"],
        )
        res = opportunity.compute(sinais, cfg["weights"])
        prod.price_brl = Decimal(str(inputs["price_brl"])) if inputs["price_brl"] else None
        prod.pricing = pricing
        prod.br_fit = sinais["br_fit"]
        prod.saturation = sinais["saturation"]
        prod.reg_risk = sinais["reg_risk"]
        prod.opportunity = res["score"]
        prod.opp_confidence = res["confidence"]
        prod.evidence_level = res["evidence_level"]
        prod.opp_breakdown = {**res, "inputs": inputs}
        prod.opp_scored_at = agora
        n += 1
    session.flush()
    return n


def load_config(session: Session) -> dict:
    """Pesos, câmbio, custos padrão e categorias prioritárias atuais (com os padrões)."""
    primeiro = session.execute(select(func.min(CreativeSnapshot.day))).scalar()
    return {
        "weights": _setting(session, "opportunity_weights") or {},
        "fx_rates": _setting(session, "fx_rates") or {},
        "pricing_defaults": _setting(session, "pricing_defaults") or {},
        "priority_categories": _setting(session, "priority_categories") or [],
        "has_history": primeiro is not None,
    }


def score_opportunities_all(
    session: Session, *, now: datetime | None = None, batch_size: int = BATCH_SIZE,
    commit: bool = True,
) -> int:
    """Calcula todos os produtos não ocultos, em lotes (um commit por lote)."""
    agora = now or utcnow()
    cfg = load_config(session)
    total = 0
    ultimo = 0
    while True:
        ids = session.execute(
            select(Product.id)
            .where(Product.id > ultimo, Product.hidden.is_(False))
            .order_by(Product.id)
            .limit(batch_size)
        ).scalars().all()
        if not ids:
            break
        total += score_product_ids(session, ids, now=agora, config=cfg)
        ultimo = ids[-1]
        if commit:
            session.commit()
    log.info("score_opportunities: %s produto(s)", total)
    return total


@register(OPPORTUNITY_KIND)
def score_opportunities(session: Session, payload: dict) -> None:
    payload = payload or {}
    if payload.get("all") or "product_ids" not in payload:
        score_opportunities_all(session)
        session.commit()
        return
    lista = sorted({int(i) for i in payload.get("product_ids") or []})
    if not lista:
        log.info("score_opportunities: nada para calcular (payload %s)", payload)
        return
    cfg = load_config(session)
    agora = utcnow()
    n = 0
    for i in range(0, len(lista), BATCH_SIZE):
        n += score_product_ids(session, lista[i : i + BATCH_SIZE], now=agora, config=cfg)
    session.commit()
    log.info("score_opportunities: %s produto(s)", n)
