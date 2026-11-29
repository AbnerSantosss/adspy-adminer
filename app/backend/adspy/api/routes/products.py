"""Produtos: aba Quentes (`GET /products`), detalhe, edição e ações sobre a página de venda."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from adspy.api.routes._opportunity import live_pricing
from adspy.api.routes._shared import (
    country_condition,
    enqueue_manual,
    funnel_of,
    landing_info,
    market_codes,
    media_url,
)
from adspy.api.routes.creatives import _card, _card_select, _flatten, _like_escape, today
from adspy.db import get_db
from adspy.enrich.brazil_terms import brazil_terms
from adspy.lexicon.static import subject_terms
from adspy.models import (
    Creative,
    LandingPage,
    MediaAsset,
    MyProduct,
    Page,
    Product,
    ProductDailyStat,
)
from adspy.schemas.keywords import JobQueued
from adspy.schemas.modeling import clean_image_url
from adspy.schemas.products import (
    BrazilMatch,
    BrazilMatchIn,
    ProductCard,
    ProductDaily,
    ProductDetail,
    ProductList,
    ProductPageOut,
    ProductPatch,
    TopCreative,
)
from adspy.scoring.opportunity_tasks import score_product_ids
from adspy.scoring.product import band_of
from adspy.seeds.data import NICHES

router = APIRouter(tags=["produtos"])

MSG_NAO_ACHADO = "Produto não encontrado."
MSG_SEM_LANDING = "Este produto ainda não tem página de venda."
TOP_CREATIVES = 3
DAILY_DAYS = 90
DETAIL_CREATIVES = 100
SORTS = ("temperature", "active_ads", "active_creatives", "growth", "newest", "opportunity")


def _band(p: Product) -> str:
    banda = (p.temp_breakdown or {}).get("band")
    return banda if isinstance(banda, str) and banda else band_of(p.temperature)


def _top_creatives(db: Session, ids: list[int]) -> dict[int, list[TopCreative]]:
    """Até 3 criativos qualificados por produto, os ativos primeiro e por nota."""
    if not ids:
        return {}
    rn = func.row_number().over(
        partition_by=Creative.product_id,
        order_by=(Creative.is_active.desc(), Creative.score.desc(), Creative.id.desc()),
    )
    sub = (
        select(
            Creative.id.label("id"),
            Creative.product_id.label("product_id"),
            Creative.score.label("score"),
            Creative.badge.label("badge"),
            MediaAsset.path.label("thumb"),
            rn.label("rn"),
        )
        .outerjoin(
            MediaAsset,
            (MediaAsset.creative_id == Creative.id)
            & (MediaAsset.kind == "thumb")
            & (MediaAsset.position == 0)
            & (MediaAsset.status == "ok")
            & MediaAsset.path.is_not(None),
        )
        .where(Creative.product_id.in_(ids), Creative.qualified.is_(True))
        .subquery()
    )
    saida: dict[int, list[TopCreative]] = {}
    rows = db.execute(
        select(sub).where(sub.c.rn <= TOP_CREATIVES).order_by(sub.c.product_id, sub.c.rn)
    ).all()
    for r in rows:
        saida.setdefault(r.product_id, []).append(
            TopCreative(
                id=r.id, thumb_url=media_url(r.thumb), score=float(r.score), badge=r.badge
            )
        )
    return saida


def _card_of(
    p: Product, landing: LandingPage | None, tops: dict[int, list[TopCreative]]
) -> ProductCard:
    return ProductCard(
        id=p.id,
        title=p.title,
        domain=p.domain,
        price=float(p.price) if p.price is not None else None,
        currency=p.currency,
        image_url=media_url(p.image_path),
        temperature=float(p.temperature),
        temp_breakdown=p.temp_breakdown or {},
        confidence=p.confidence,
        band=_band(p),
        active_creatives=p.active_creatives,
        active_ads=p.active_ads,
        pages_count=p.pages_count,
        countries=list(p.countries or []),
        niche=p.niche,
        favorite=p.favorite,
        hidden=p.hidden,
        funnel=funnel_of(landing),
        landing_status=landing.status if landing is not None else None,
        top_creatives=tops.get(p.id, []),
        first_seen_at=p.first_seen_at,
        category=p.category,
        is_noise=p.is_noise,
        opportunity=p.opportunity,
        price_brl=float(p.price_brl) if p.price_brl is not None else None,
        evidence_level=p.evidence_level,
    )


def _one_card(db: Session, p: Product) -> ProductCard:
    landing = db.get(LandingPage, p.landing_page_id) if p.landing_page_id else None
    return _card_of(p, landing, _top_creatives(db, [p.id]))


def _growth_delta(hoje):
    """Variação de anúncios ativos em 7 dias: agora − snapshot mais próximo de hoje − 7."""
    alvo = hoje - timedelta(days=7)
    base = (
        select(ProductDailyStat.active_ads)
        .where(
            ProductDailyStat.product_id == Product.id,
            ProductDailyStat.day >= hoje - timedelta(days=9),
            ProductDailyStat.day <= hoje - timedelta(days=5),
        )
        .order_by(func.abs(ProductDailyStat.day - alvo), ProductDailyStat.day)
        .limit(1)
        .scalar_subquery()
    )
    return Product.active_ads - base


def _niche_condition(valores: list[str] | None):
    """Filtro de nicho da aba Quentes.

    Chave da taxonomia (`NICHES`): o produto entra se algum termo aparece no texto dele
    (título, título e trecho da página de venda, nicho gravado) ou no texto de um criativo
    qualificado dele. Qualquer outro valor é comparado com o nicho gravado à mão
    (`products.niche`), como antes. Vários valores se somam (OU).
    """
    chaves = [v.strip().lower() for v in _flatten(valores) if v and v.strip()]
    if not chaves:
        return None
    termos: list[str] = []
    for chave in chaves:
        termos.extend(subject_terms(NICHES.get(chave, {})))
    conds = [func.lower(Product.niche).in_(chaves)]
    if termos:
        padroes = [f"%{_like_escape(t.lower())}%" for t in dict.fromkeys(termos)]
        texto = func.lower(
            func.concat_ws(
                " ", Product.title, Product.niche, LandingPage.title, LandingPage.text_excerpt
            )
        )
        conds.append(or_(*(texto.like(p, escape="\\") for p in padroes)))
        conds.append(
            exists().where(
                Creative.product_id == Product.id,
                Creative.qualified.is_(True),
                or_(*(Creative.search_text.like(p, escape="\\") for p in padroes)),
            )
        )
    return or_(*conds)


def _order_by(sort: str, hoje):
    match sort:
        case "active_ads":
            return (Product.active_ads.desc(), Product.temperature.desc(), Product.id.desc())
        case "active_creatives":
            return (Product.active_creatives.desc(), Product.temperature.desc(), Product.id.desc())
        case "newest":
            return (Product.first_seen_at.desc(), Product.id.desc())
        case "opportunity":
            return (
                Product.opportunity.desc().nulls_last(),
                Product.temperature.desc(),
                Product.id.desc(),
            )
        case "growth":
            return (
                _growth_delta(hoje).desc().nulls_last(),
                Product.temperature.desc(),
                Product.id.desc(),
            )
        case _:
            return (Product.temperature.desc(), Product.active_ads.desc(), Product.id.desc())


@router.get("/products", response_model=ProductList)
def list_products(
    q: str | None = None,
    country: list[str] | None = Query(None),
    min_temp: float | None = Query(None, ge=0, le=100),
    checkout: list[str] | None = Query(None),
    info_platform: list[str] | None = Query(None),
    store_platform: list[str] | None = Query(None),
    vsl_player: list[str] | None = Query(None),
    niche: list[str] | None = Query(None),
    page_category: list[str] | None = Query(None),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    favorite: bool | None = None,
    hidden: bool = False,
    category: list[str] | None = Query(None),
    exclude_noise: bool = False,
    min_price_brl: float | None = Query(None, ge=0),
    max_price_brl: float | None = Query(None, ge=0),
    min_opportunity: float | None = Query(None, ge=0, le=100),
    sort: Literal[
        "temperature", "active_ads", "active_creatives", "growth", "newest", "opportunity"
    ] = "temperature",
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=100),
    db: Session = Depends(get_db),
):
    hoje = today()
    # só produtos com pelo menos um criativo qualificado
    conds = [
        Product.hidden.is_(hidden),
        exists().where(Creative.product_id == Product.id, Creative.qualified.is_(True)),
    ]
    if q and q.strip():
        for termo in q.split():
            padrao = f"%{_like_escape(termo)}%"
            conds.append(
                Product.title.ilike(padrao, escape="\\") | Product.domain.ilike(padrao, escape="\\")
            )
    paises = market_codes(country)
    if paises:
        conds.append(country_condition(Product.countries, paises))
    categorias = [c.strip() for c in page_category or [] if c and c.strip()]
    if categorias:  # produto anunciado por alguma página dessas categorias
        conds.append(
            exists().where(
                Creative.product_id == Product.id,
                Creative.qualified.is_(True),
                Creative.page_id == Page.id,
                Page.categories.overlap(categorias),
            )
        )
    if min_temp is not None:
        conds.append(Product.temperature >= min_temp)
    for coluna, valores in (
        (LandingPage.checkout, checkout),
        (LandingPage.info_platform, info_platform),
        (LandingPage.store_platform, store_platform),
        (LandingPage.vsl_player, vsl_player),
    ):
        nomes = [v.lower() for v in _flatten(valores)]
        if nomes:
            conds.append(func.lower(coluna).in_(nomes))
    cond_nicho = _niche_condition(niche)
    if cond_nicho is not None:
        conds.append(cond_nicho)
    if min_price is not None:
        conds.append(Product.price >= min_price)
    if max_price is not None:
        conds.append(Product.price <= max_price)
    if favorite is not None:
        conds.append(Product.favorite.is_(favorite))
    # plano v4: categoria da taxonomia, ruído, preço em reais e nota de oportunidade
    categorias = [c.strip().lower() for c in _flatten(category) if c and c.strip()]
    if categorias:
        conds.append(Product.category.in_(categorias))
    if exclude_noise:
        conds.append(Product.is_noise.is_(False))
    if min_price_brl is not None:
        conds.append(Product.price_brl >= min_price_brl)
    if max_price_brl is not None:
        conds.append(Product.price_brl <= max_price_brl)
    if min_opportunity is not None:
        conds.append(Product.opportunity >= min_opportunity)

    juncao = LandingPage.id == Product.landing_page_id
    total = db.execute(
        select(func.count(Product.id))
        .select_from(Product)
        .outerjoin(LandingPage, juncao)
        .where(*conds)
    ).scalar_one()
    rows = db.execute(
        select(Product, LandingPage)
        .outerjoin(LandingPage, juncao)
        .where(*conds)
        .order_by(*_order_by(sort, hoje))
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    tops = _top_creatives(db, [p.id for p, _ in rows])
    return ProductList(
        items=[_card_of(p, lp, tops) for p, lp in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


def _get_product(db: Session, product_id: int) -> Product:
    p = db.get(Product, product_id)
    if p is None:
        raise HTTPException(status_code=404, detail=MSG_NAO_ACHADO)
    return p


@router.get("/products/{product_id}", response_model=ProductDetail)
def get_product(product_id: int, db: Session = Depends(get_db)):
    p = _get_product(db, product_id)
    hoje = today()
    landing = db.get(LandingPage, p.landing_page_id) if p.landing_page_id else None
    daily = db.execute(
        select(ProductDailyStat)
        .where(ProductDailyStat.product_id == p.id)
        .order_by(ProductDailyStat.day.desc())
        .limit(DAILY_DAYS)
    ).scalars().all()
    rows = db.execute(
        _card_select()
        .where(Creative.product_id == p.id, Creative.qualified.is_(True))
        .order_by(Creative.score.desc(), Creative.id.desc())
        .limit(DETAIL_CREATIVES)
    ).all()
    paginas = db.execute(
        select(
            Page,
            func.count().filter(Creative.is_active.is_(True)).label("ativos"),
        )
        .join(Creative, Creative.page_id == Page.id)
        .where(Creative.product_id == p.id, Creative.qualified.is_(True))
        .group_by(Page.id)
        .order_by(func.count().filter(Creative.is_active.is_(True)).desc(), Page.name, Page.id)
    ).all()
    return ProductDetail(
        product=_card_of(p, landing, _top_creatives(db, [p.id])),
        landing_page=landing_info(landing),
        daily=[
            ProductDaily(
                day=d.day,
                active_creatives=d.active_creatives,
                active_ads=d.active_ads,
                new_creatives=d.new_creatives,
            )
            for d in reversed(daily)  # do mais antigo para o mais novo
        ],
        creatives=[_card(r, hoje) for r in rows],
        pages=[
            ProductPageOut(
                id=pg.id,
                page_id=pg.page_id,
                name=pg.name,
                like_count=pg.like_count,
                active_creatives=int(ativos),
                tracking=pg.tracking,
            )
            for pg, ativos in paginas
        ],
        brazil_terms=brazil_terms(
            p.title, landing.title if landing is not None else None, p.niche
        ),
        brazil_match=_brazil_match_of(p),
    )


def _brazil_match_of(p: Product) -> BrazilMatch | None:
    dados = p.brazil_match
    if not isinstance(dados, dict) or not dados.get("url"):
        return None
    return BrazilMatch(**dados)


def _brl(valor: float) -> str:
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _recalcular(db: Session, p: Product) -> None:
    """Conta de preço e nota de oportunidade com os dados de agora (produto oculto não tem nota)."""
    db.flush()
    if p.hidden:
        p.pricing = live_pricing(db, p)
    else:
        score_product_ids(db, [p.id])


def _meu_produto_da_ficha(db: Session, p: Product, ficha: dict, anterior_id: int | None) -> int:
    """Cria o "Meu produto" da ficha, ou atualiza o que já foi criado por ela."""
    venda = (p.pricing_input or {}).get("sale_price_brl")
    partes = [f"Fornecedor: {ficha['url']}"]
    if ficha.get("supplier_cost_brl") is not None:
        partes.append(f"Custo por unidade: {_brl(ficha['supplier_cost_brl'])}")
    dados = {
        "price": _brl(float(venda)) if venda else None,
        "image_url": ficha.get("image_url"),
        "notes": ". ".join(partes) + ".",
    }
    dados = {k: v for k, v in dados.items() if v is not None}
    nome = ficha.get("title") or " ".join((p.title or "").split()) or "Produto sem nome"
    row = db.get(MyProduct, anterior_id) if anterior_id else None
    if row is None:
        row = MyProduct(name=nome, data=dados)
        db.add(row)
    else:
        row.name = nome
        row.data = {**(row.data or {}), **dados}
    db.flush()
    return row.id


@router.put("/products/{product_id}/brazil-match", response_model=BrazilMatch)
def save_brazil_match(product_id: int, body: BrazilMatchIn, db: Session = Depends(get_db)):
    """Guarda a ficha do fornecedor: link, preço, vendidos, nota, foto e custo por unidade.

    Num salvar só: grava o semelhante no Brasil, leva o custo para a precificação, cria o
    "Meu produto" quando pedido e recalcula a conta e a nota. Os números são os que o usuário
    digitou; o app não confere na loja.
    """
    url = body.url.strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(
            status_code=422, detail="Cole o link completo do produto (começando com http)."
        )
    if body.price_brl is not None and body.price_brl < 0:
        raise HTTPException(status_code=422, detail="O preço em reais não pode ser negativo.")
    if body.supplier_cost_brl is not None and body.supplier_cost_brl < 0:
        raise HTTPException(status_code=422, detail="O custo por unidade não pode ser negativo.")
    if body.sold_count is not None and body.sold_count < 0:
        raise HTTPException(
            status_code=422, detail="A quantidade de vendidos não pode ser negativa."
        )
    if body.rating is not None and not 0 <= body.rating <= 5:
        raise HTTPException(status_code=422, detail="A nota da loja vai de 0 a 5.")
    try:
        foto = clean_image_url(body.image_url)
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail="O link da foto precisa começar com http:// ou https://."
        ) from exc
    p = _get_product(db, product_id)
    anterior = p.brazil_match if isinstance(p.brazil_match, dict) else {}
    ficha = {
        "url": url,
        "title": " ".join((body.title or "").split()) or None,
        "price_brl": body.price_brl,
        "note": (body.note or "").strip() or None,
        "sold_count": body.sold_count,
        "rating": body.rating,
        "image_url": foto,
        "supplier_cost_brl": body.supplier_cost_brl,
        "my_product_id": anterior.get("my_product_id"),
        "saved_at": datetime.now(UTC).isoformat(),
    }
    if body.supplier_cost_brl is not None:
        p.pricing_input = {**(p.pricing_input or {}), "supplier_cost_brl": body.supplier_cost_brl}
    if body.create_my_product:
        ficha["my_product_id"] = _meu_produto_da_ficha(db, p, ficha, ficha["my_product_id"])
    p.brazil_match = ficha
    p.updated_at = func.now()
    _recalcular(db, p)
    db.commit()
    db.refresh(p)
    return _brazil_match_of(p)


@router.delete("/products/{product_id}/brazil-match", status_code=204)
def clear_brazil_match(product_id: int, db: Session = Depends(get_db)):
    """Esquece a ficha do fornecedor. O custo já levado para a precificação e o "Meu produto"
    criado ficam como estão."""
    p = _get_product(db, product_id)
    p.brazil_match = None
    p.updated_at = func.now()
    _recalcular(db, p)
    db.commit()
    return None


@router.patch("/products/{product_id}", response_model=ProductCard)
def patch_product(product_id: int, body: ProductPatch, db: Session = Depends(get_db)):
    campos = body.model_dump(exclude_unset=True)
    if not campos:
        raise HTTPException(
            status_code=422, detail="Informe favorite, hidden, niche ou title."
        )
    for obrigatorio in ("favorite", "hidden"):
        if obrigatorio in campos and campos[obrigatorio] is None:
            raise HTTPException(status_code=422, detail=f"O campo {obrigatorio} não pode ser nulo.")
    p = _get_product(db, product_id)
    for campo in ("niche", "title"):
        if campo in campos:
            texto = " ".join((campos[campo] or "").split())
            campos[campo] = texto or None
    for campo, valor in campos.items():
        setattr(p, campo, valor)
    p.updated_at = func.now()
    db.commit()
    db.refresh(p)
    return _one_card(db, p)


def _landing_or_409(db: Session, product_id: int) -> int:
    p = _get_product(db, product_id)
    if p.landing_page_id is None:
        raise HTTPException(status_code=409, detail=MSG_SEM_LANDING)
    return p.landing_page_id


@router.post("/products/{product_id}/render", response_model=JobQueued)
def render_product_landing(product_id: int, db: Session = Depends(get_db)):
    """Tira a captura de tela da página de venda do produto."""
    lp = _landing_or_409(db, product_id)
    return enqueue_manual(
        db, "enrich", "render_landing", {"landing_page_id": lp},
        dedupe_key=f"render_landing:{lp}",
    )


@router.post("/products/{product_id}/enrich", response_model=JobQueued)
def enrich_product_landing(product_id: int, db: Session = Depends(get_db)):
    """Reanalisa a página de venda do produto (checkout, plataformas, preço)."""
    lp = _landing_or_409(db, product_id)
    return enqueue_manual(
        db, "enrich", "enrich_landing", {"landing_page_id": lp, "force": True},
        dedupe_key=f"enrich_landing:{lp}",
    )
