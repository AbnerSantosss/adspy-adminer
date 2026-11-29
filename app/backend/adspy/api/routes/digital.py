"""Rotas `/digital/*`: seção Produtos digitais (plano v7).

Ofertas que já vendem produto digital (ebook, guia, receita, protocolo, desafio...) e anúncios
cujo ângulo é um truque ou receita caseira que cabe num ebook (`origin="angulo"`). A
classificação vem pronta de `creative_digital` (tarefa `digital_classify`).

Regra do usuário: país é filtro. Toda chamada olha um país só (`country`) e os números de cada
oferta contam só os criativos ativos naquele país. Ver [[plano-v7-escalando-e-digitais]].
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Float, and_, case, cast, distinct, func, literal, or_, select
from sqlalchemy.dialects.postgresql import aggregate_order_by, array_agg
from sqlalchemy.orm import Session

from adspy.api.routes._shared import like_escape, today
from adspy.api.routes.sensitive import _offer_landing, _page_ref, _product_ref, _thumbs
from adspy.db import get_db
from adspy.digital.tasks import digital_status, enqueue_digital_classify
from adspy.jobs.scheduler import get_setting
from adspy.markets import GLOBAL, normalize_country
from adspy.models import (
    Creative,
    CreativeDigital,
    CreativeSensitive,
    LandingPage,
    Page,
    Product,
)
from adspy.pricing.fx import rate_for
from adspy.schemas.digital import (
    DigitalBackfillOut,
    DigitalCountry,
    DigitalFacets,
    DigitalOffer,
    DigitalOfferList,
    DigitalStatus,
)
from adspy.schemas.sensitive import FacetValue

router = APIRouter(prefix="/digital", tags=["digital"])

_PAIS = re.compile(r"^[A-Z]{2}$")
Sort = Literal["modelar", "crescimento", "recentes", "anunciantes", "ativos"]

# peso do ebook_score no model_score; o resto é tração no país
PESO_EBOOK = 0.6
RAPIDO, MEDIO = 70, 45

FORMAT_IDEA = {
    "ebook": "Ebook",
    "receita": "Ebook de receitas",
    "guia": "Guia em PDF",
    "protocolo": "Protocolo em PDF",
    "desafio": "Desafio de 21 dias em PDF",
    "plano": "Plano em PDF",
    "planilha": "Planilha para imprimir",
    "curso": "Ebook com o resumo do curso",
    "app": "Guia em PDF (versão simples do app)",
    "comunidade": "Ebook com o passo a passo do grupo",
    "audio": "Ebook com o roteiro do áudio",
    "outro": "Ebook com o método",
}
# objetivo do nicho sensível, para a sugestão de ebook
NICHE_GOAL = {
    "emagrecimento": "para secar",
    "calvicie": "contra a queda de cabelo",
    "dor_articulacoes": "para dor nas articulações",
    "desempenho_masculino": "para o desempenho masculino",
    "pele": "para a pele",
    "diabetes_glicemia": "para controlar a glicose",
    "prostata": "para a próstata",
    "menopausa": "para a menopausa",
    "intestino_digestao": "para o intestino",
    "varizes_circulacao": "para a circulação",
    "sono_ansiedade": "para dormir melhor",
    "audicao_zumbido": "para o zumbido",
    "unhas_fungos": "contra fungo de unha",
    "visao": "para a visão",
    "neuropatia": "para a neuropatia",
    "cardio": "para o coração",
    "saude_intima_feminina": "para a saúde íntima",
    "memoria_cognicao": "para a memória",
    "ronco_apneia": "contra o ronco",
    "dentes_halito": "contra o mau hálito",
    "fertilidade_sop": "para a fertilidade",
    "figado": "para o fígado",
    "incontinencia": "contra a incontinência",
    "hemorroidas": "contra hemorroidas",
    "vicios": "para largar o vício",
}
# pedaços de conceito que viram tema do ebook (mesma ideia do classificador)
_ANGLE_PARTS = (
    "ritual", "desafio", "receita", "truque", "gelatina", "sal_rosa", "cha_de", "agua_com",
    "banana_com", "vinagre", "dieta_", "jejum", "okinawa", "tibetan", "purple_peel", "second",
)


def _country(country: str) -> str:
    """Um país só, ISO de duas letras. Vazio ou inválido vira 422."""
    c = normalize_country(country)
    if not _PAIS.match(c):
        raise HTTPException(422, "Escolha um país (código de duas letras, ex.: US, BR).")
    return c


def _rates(db: Session) -> dict[str, Any]:
    valor = get_setting(db, "fx_rates", {})
    return valor if isinstance(valor, dict) else {}


def _price_brl_expr(rates: dict[str, Any]):
    """Preço em reais no SQL: o do produto; senão o da classificação convertido pelo câmbio."""
    taxas = [("BRL", 1.0)]
    for moeda in sorted(rates):
        taxa = rate_for(moeda, rates)
        if taxa is not None and moeda.upper() != "BRL":
            taxas.append((moeda.upper(), float(taxa)))
    preco = cast(CreativeDigital.price, Float)
    convertido = case(*((CreativeDigital.currency == m, preco * t) for m, t in taxas), else_=None)
    return func.coalesce(cast(Product.price_brl, Float), convertido)


def _from(stmt):
    """criativo + classificação digital (obrigatória) + sensível e produto (opcionais)."""
    return (
        stmt.select_from(Creative)
        .join(CreativeDigital, CreativeDigital.creative_id == Creative.id)
        .outerjoin(CreativeSensitive, CreativeSensitive.creative_id == Creative.id)
        .outerjoin(Product, Product.id == Creative.product_id)
    )


def _base_conds(country: str, min_ebook_score: float) -> list[Any]:
    """Só criativo ativo, rodando no país pedido (país é filtro, nunca mistura)."""
    return [
        Creative.is_active.is_(True),
        Creative.countries.contains([country]),
        CreativeDigital.ebook_score >= min_ebook_score,
    ]


def _filter_conds(
    db: Session,
    *,
    origin: str | None,
    formats: list[str],
    niches: list[str],
    platforms: list[str],
    lang: str | None,
    max_price_brl: float | None,
    q: str | None,
) -> list[Any]:
    conds: list[Any] = []
    if origin:
        conds.append(CreativeDigital.origin == origin)
    if formats:
        conds.append(CreativeDigital.format.in_(formats))
    if niches:
        conds.append(CreativeSensitive.primary_niche.in_(niches))
    if platforms:
        conds.append(CreativeDigital.platform.in_(platforms))
    if lang:
        conds.append(CreativeDigital.lang == lang.lower())
    if max_price_brl is not None:
        preco = _price_brl_expr(_rates(db))
        conds.append(or_(preco.is_(None), preco <= max_price_brl))  # sem preço não some
    termo = (q or "").strip().lower()
    if termo:
        conds.append(Creative.search_text.ilike(f"%{like_escape(termo)}%", escape="\\"))
    return conds


# chave da oferta: produto -> senão página de venda -> senão anunciante
_PID = Creative.product_id
_LID = case((Creative.product_id.is_(None), Creative.landing_page_id))
_GID = case(
    (and_(Creative.product_id.is_(None), Creative.landing_page_id.is_(None)), Creative.page_id)
)
def _gkey_text():
    """Chave da oferta como texto (para contar ofertas nas facetas)."""
    return case(
        (Creative.product_id.is_not(None), func.concat("p:", Creative.product_id)),
        (Creative.landing_page_id.is_not(None), func.concat("l:", Creative.landing_page_id)),
        else_=func.concat("g:", Creative.page_id),
    )


def _aggregates(hoje: date) -> dict[str, Any]:
    """Colunas agregadas por oferta, todas no SQL."""
    corte = datetime.now(UTC) - timedelta(days=7)
    ativos = func.coalesce(func.sum(Creative.active_ads), 0)
    novos = func.count(Creative.id).filter(Creative.first_seen_at >= corte)
    anunciantes = func.count(distinct(Creative.page_id))
    crescimento = func.avg(cast(Creative.growth_7d_pct, Float))
    inicio = func.coalesce(
        func.min(Creative.start_date), func.min(func.date(Creative.first_seen_at))
    )
    dias = func.greatest(literal(hoje) - inicio, 0)
    ebook = func.max(CreativeDigital.ebook_score)
    tracao = (
        func.least(1.0, func.ln(1 + ativos) / func.ln(51.0)) * 30
        + func.least(1.0, cast(novos, Float) / 5.0) * 20
        + case((crescimento >= 50, 15), (crescimento >= 10, 10), (crescimento > 0, 5), else_=0)
        + case((dias.between(7, 90), 20), (dias.between(3, 180), 10), else_=0)
        + case(
            (anunciantes.between(2, 6), 15), (anunciantes.between(7, 15), 8),
            (anunciantes == 1, 5), else_=0,
        )
    )
    modelar = func.round(cast(ebook * PESO_EBOOK + tracao * (1 - PESO_EBOOK), Float))
    return {
        "creatives": func.count(Creative.id),
        "advertisers": anunciantes,
        "active_ads": ativos,
        "new_7d": novos,
        "growth": crescimento,
        "days": dias,
        "first_seen": func.min(Creative.first_seen_at),
        "last_seen": func.max(Creative.last_seen_at),
        "ebook": ebook,
        "tracao": tracao,
        "model": modelar,
        "is_digital": func.bool_or(CreativeDigital.origin == "digital"),
        "format": func.mode().within_group(CreativeDigital.format),
        "niche": func.mode().within_group(CreativeSensitive.primary_niche),
        "platform": func.mode().within_group(CreativeDigital.platform),
        "lang": func.mode().within_group(CreativeDigital.lang),
        "top_id": array_agg(
            aggregate_order_by(
                Creative.id, Creative.active_ads.desc(), CreativeDigital.ebook_score.desc(),
                Creative.id.desc(),
            )
        )[1],
    }


# ------------------------------------------------------------------ textos por regra (sem IA)

def speed_for(model_score: float) -> Literal["rapido", "medio", "dificil"]:
    if model_score >= RAPIDO:
        return "rapido"
    if model_score >= MEDIO:
        return "medio"
    return "dificil"


def _brl_txt(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").removesuffix(
        ",00"
    )


def _tema(concepts: list[str] | None) -> str | None:
    """Tema do ebook pelo conceito sensível de truque/receita (ex.: 'receita de gelatina')."""
    for c in concepts or []:
        if any(p in c for p in _ANGLE_PARTS) and not c.endswith("truques_receitas:protocolo"):
            return c.rsplit(":", 1)[-1].replace("_", " ").strip() or None
    return None


def ebook_idea(fmt: str, niche: str | None, concepts: list[str] | None) -> str:
    """Sugestão simples de ebook: formato + tema (conceito) + objetivo do nicho."""
    rotulo = FORMAT_IDEA.get(fmt, "Ebook")
    tema = _tema(concepts)
    objetivo = NICHE_GOAL.get(niche or "") or (
        f"de {niche.replace('_', ' ')}" if niche else None
    )
    if tema and fmt == "receita" and not tema.startswith(("receita", "recipe")):
        tema = f"receitas de {tema}"
    partes = [p for p in (tema, objetivo) if p]
    return f"{rotulo}: {' '.join(partes)}" if partes else rotulo


def _hook(creative: Creative | None) -> str | None:
    """Primeira frase do criativo com mais anúncios (até 140 caracteres)."""
    if creative is None:
        return None
    texto = (creative.body_text or creative.title or "").strip()
    if "{{" in texto:  # marcador de catálogo da Meta ("{{product.brand}}"): não é frase
        texto = (creative.title or "").strip()
    if not texto or "{{" in texto:
        return None
    frase = re.split(r"(?<=[.!?])\s+|\n", texto, maxsplit=1)[0].strip()
    return frase if len(frase) <= 140 else frase[:137].rstrip() + "..."


def reasons_warnings(
    r: Any, *, origin: str, fmt: str, price_brl: float | None, signals: list[str]
) -> tuple[list[str], list[str]]:
    """Por que modelar (reasons) e o que pesa contra (warnings), em frases curtas."""
    motivos: list[str] = []
    avisos: list[str] = []
    ebook = float(r.ebook or 0)
    dias = int(r.days or 0)
    novos = int(r.new_7d or 0)
    anunciantes = int(r.advertisers or 0)
    ativos = int(r.active_ads or 0)
    crescimento = float(r.growth) if r.growth is not None else None
    if origin == "angulo":
        motivos.append("Ângulo de truque ou receita que cabe num ebook")
    if ebook >= 70:
        motivos.append(f"Fácil de virar ebook ({FORMAT_IDEA.get(fmt, 'Ebook').lower()})")
    elif ebook < 50:
        avisos.append("Formato mais trabalhoso de copiar")
    if 7 <= dias <= 90:
        motivos.append(f"No ar há {dias} dias: já provou e ainda não saturou")
    elif dias > 180:
        avisos.append(f"No ar há {dias} dias: pode estar saturado")
    elif dias < 3:
        avisos.append("Muito novo: ainda não provou que vende")
    if novos:
        motivos.append(f"{novos} criativo{'s' if novos > 1 else ''} novo{'s' if novos > 1 else ''}"
                       " em 7 dias")
    if crescimento is not None and crescimento >= 10:
        motivos.append(f"Crescendo {crescimento:.0f}% na semana")
    if 2 <= anunciantes <= 6:
        motivos.append(f"{anunciantes} anunciantes disputando: mercado validado")
    elif anunciantes > 15:
        avisos.append(f"{anunciantes} anunciantes: mercado saturado")
    if ativos >= 10:
        motivos.append(f"{ativos} anúncios ativos no país")
    elif ativos <= 1 and not novos:
        avisos.append("Pouca tração no país")
    if price_brl is not None and price_brl <= 100:
        motivos.append(f"Preço baixo: {_brl_txt(price_brl)}")
    if "Tema pede cuidado médico" in signals:
        avisos.append("Tema pede cuidado médico: nada de promessa de cura")
    if any(s.startswith("Aviso: tema de renda extra") for s in signals):
        avisos.append("Renda extra ou marketing: fora do foco")
    if any(s.startswith("Cita produto físico") for s in signals):
        avisos.append("A oferta também fala de produto físico")
    return motivos, avisos


# ------------------------------------------------------------------ rotas

@router.get("/offers", response_model=DigitalOfferList)
def list_digital_offers(
    country: str = Query("US"),
    origin: Literal["digital", "angulo"] | None = None,
    formats: list[str] = Query(default=[], alias="format"),
    niches: list[str] = Query(default=[], alias="niche"),
    platforms: list[str] = Query(default=[], alias="platform"),
    lang: str | None = None,
    min_ebook_score: float = Query(40, ge=0, le=100),
    max_price_brl: float | None = Query(None, ge=0),
    q: str | None = None,
    sort: Sort = "modelar",
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=60),
    db: Session = Depends(get_db),
):
    """Ofertas digitais (e ângulos que viram ebook) rodando no país, agrupadas por oferta."""
    pais = _country(country)
    hoje = today()
    conds = [
        *_base_conds(pais, min_ebook_score),
        *_filter_conds(
            db, origin=origin, formats=formats, niches=niches, platforms=platforms, lang=lang,
            max_price_brl=max_price_brl, q=q,
        ),
    ]
    agg = _aggregates(hoje)
    agrupado = (
        _from(select(
            _PID.label("pid"), _LID.label("lid"), _GID.label("gid"),
            *(expr.label(nome) for nome, expr in agg.items()),
        ))
        .where(*conds)
        .group_by(_PID, _LID, _GID)
    )
    ordem = {
        "modelar": (agg["model"].desc(), agg["active_ads"].desc()),
        "crescimento": (agg["growth"].desc().nulls_last(), agg["new_7d"].desc()),
        "recentes": (agg["first_seen"].desc(),),
        "anunciantes": (agg["advertisers"].desc(), agg["active_ads"].desc()),
        "ativos": (agg["active_ads"].desc(), agg["creatives"].desc()),
    }[sort]
    total = db.execute(select(func.count()).select_from(agrupado.subquery())).scalar_one()
    linhas = db.execute(
        agrupado.order_by(*ordem, _PID, _LID, _GID).limit(page_size).offset((page - 1) * page_size)
    ).all()
    itens = _build_offers(db, linhas, pais, min_ebook_score)
    return DigitalOfferList(
        country=pais, items=itens, total=total, page=page, page_size=page_size
    )


def _other_countries(db: Session, linhas: list[Any], min_ebook_score: float) -> dict[str, list]:
    """Países onde cada oferta da página também roda (só informação; a lista segue um país)."""
    grupo = []
    pids = [r.pid for r in linhas if r.pid is not None]
    lids = [r.lid for r in linhas if r.lid is not None]
    gids = [r.gid for r in linhas if r.gid is not None]
    if pids:
        grupo.append(Creative.product_id.in_(pids))
    if lids:
        grupo.append(and_(Creative.product_id.is_(None), Creative.landing_page_id.in_(lids)))
    if gids:
        grupo.append(and_(
            Creative.product_id.is_(None), Creative.landing_page_id.is_(None),
            Creative.page_id.in_(gids),
        ))
    if not grupo:
        return {}
    pais = func.unnest(Creative.countries).label("c")
    sub = _from(select(_gkey_text().label("k"), pais)).where(
        Creative.is_active.is_(True), CreativeDigital.ebook_score >= min_ebook_score, or_(*grupo)
    ).subquery()
    saida: dict[str, list] = {}
    for chave, c, _n in db.execute(
        select(sub.c.k, sub.c.c, func.count()).group_by(sub.c.k, sub.c.c)
        .order_by(sub.c.k, func.count().desc(), sub.c.c)
    ):
        if c and c != GLOBAL:
            saida.setdefault(chave, []).append(c)
    return saida


def _build_offers(
    db: Session, linhas: list[Any], pais: str, min_ebook_score: float
) -> list[DigitalOffer]:
    if not linhas:
        return []
    pids = [r.pid for r in linhas if r.pid is not None]
    top_ids = [int(r.top_id) for r in linhas]
    produtos = {
        p.id: p for p in db.scalars(select(Product).where(Product.id.in_(pids)))
    } if pids else {}
    tops = {c.id: c for c in db.scalars(select(Creative).where(Creative.id.in_(top_ids)))}
    digitais = {
        d.creative_id: d
        for d in db.scalars(select(CreativeDigital).where(CreativeDigital.creative_id.in_(top_ids)))
    }
    sensiveis = {
        s.creative_id: s
        for s in db.scalars(
            select(CreativeSensitive).where(CreativeSensitive.creative_id.in_(top_ids))
        )
    }
    lp_ids = {r.lid for r in linhas if r.lid is not None}
    lp_ids.update(p.landing_page_id for p in produtos.values() if p.landing_page_id)
    lp_ids.update(c.landing_page_id for c in tops.values() if c.landing_page_id)
    paginas_venda = {
        lp.id: lp for lp in db.scalars(select(LandingPage).where(LandingPage.id.in_(lp_ids)))
    } if lp_ids else {}
    page_ids = {c.page_id for c in tops.values() if c.page_id is not None}
    page_ids.update(r.gid for r in linhas if r.gid is not None)
    anunciantes = {
        p.id: p for p in db.scalars(select(Page).where(Page.id.in_(page_ids)))
    } if page_ids else {}
    miniaturas = _thumbs(db, top_ids)
    paises = _other_countries(db, linhas, min_ebook_score)
    rates = _rates(db)

    itens: list[DigitalOffer] = []
    for r in linhas:
        produto = produtos.get(r.pid) if r.pid is not None else None
        top = tops.get(int(r.top_id))
        dig = digitais.get(int(r.top_id))
        sens = sensiveis.get(int(r.top_id))
        lp_id = r.lid if r.lid is not None else (
            (produto.landing_page_id if produto is not None else None)
            or (top.landing_page_id if top is not None else None)
        )
        lp = paginas_venda.get(lp_id) if lp_id is not None else None
        pagina = anunciantes.get(r.gid if r.gid is not None else (top.page_id if top else None))
        if r.pid is not None:
            chave = f"p:{r.pid}"
        elif r.lid is not None:
            chave = f"l:{r.lid}"
        else:
            chave = f"g:{r.gid}"
        origem = "digital" if r.is_digital else "angulo"
        fmt = r.format or (dig.format if dig is not None else "outro")
        if produto is not None and produto.price is not None:
            preco, moeda = float(produto.price), produto.currency
        elif dig is not None and dig.price is not None:
            preco, moeda = float(dig.price), dig.currency
        else:
            preco, moeda = None, None
        if produto is not None and produto.price_brl is not None:
            preco_brl = float(produto.price_brl)
        else:
            taxa = rate_for(moeda, rates) if preco is not None and moeda else None
            preco_brl = round(preco * float(taxa), 2) if taxa is not None else None
        sinais = list(dig.signals or []) if dig is not None else []
        motivos, avisos = reasons_warnings(
            r, origin=origem, fmt=fmt, price_brl=preco_brl, signals=sinais
        )
        modelo = float(r.model or 0)
        titulo = (
            (produto.title if produto is not None else None)
            or (lp.title if lp is not None else None)
            or (top.title if top is not None else None)
            or (pagina.name if pagina is not None else None)
            or "Sem título"
        )
        itens.append(DigitalOffer(
            key=chave,
            title=titulo,
            domain=(produto.domain if produto is not None else None)
            or (lp.domain if lp is not None else None),
            product=_product_ref(produto, lp) if produto is not None else None,
            landing=_offer_landing(lp) if lp is not None else None,
            page=_page_ref(pagina) if pagina is not None else None,
            origin=origem,
            format=fmt,
            niche=r.niche,
            lang=r.lang,
            platform=r.platform,
            checkout=(lp.checkout if lp is not None else None) or r.platform,
            has_vsl=bool(lp is not None and (lp.vsl_player or lp.funnel_type == "vsl")),
            price=preco,
            currency=moeda,
            price_brl=preco_brl,
            creatives=int(r.creatives),
            advertisers=int(r.advertisers),
            active_ads=int(r.active_ads or 0),
            new_creatives_7d=int(r.new_7d or 0),
            growth_7d_pct=round(float(r.growth), 1) if r.growth is not None else None,
            days_active=int(r.days or 0),
            first_seen=r.first_seen,
            last_seen=r.last_seen,
            countries=paises.get(chave, [pais]),
            ebook_score=round(float(r.ebook or 0), 1),
            model_score=modelo,
            speed=speed_for(modelo),
            ebook_idea=ebook_idea(fmt, r.niche, list(sens.concepts or []) if sens else None),
            reasons=motivos,
            warnings=avisos,
            signals=sinais,
            hook=_hook(top),
            top_creative_id=int(r.top_id),
            thumb_url=miniaturas.get(int(r.top_id)),
        ))
    return itens


def _facet(db: Session, coluna: Any, conds: list[Any]) -> list[FacetValue]:
    """Quantas ofertas há para cada valor da coluna (dentro do país)."""
    ofertas = func.count(distinct(_gkey_text()))
    linhas = db.execute(
        _from(select(coluna.label("v"), ofertas.label("n")))
        .where(*conds, coluna.is_not(None))
        .group_by(coluna)
        .order_by(ofertas.desc(), coluna)
    ).all()
    return [FacetValue(value=str(v), count=int(n)) for v, n in linhas]


@router.get("/facets", response_model=DigitalFacets)
def digital_facets(
    country: str = Query("US"),
    min_ebook_score: float = Query(40, ge=0, le=100),
    db: Session = Depends(get_db),
):
    """Contagens dos filtros dentro do país escolhido, e a lista de países que têm oferta."""
    pais = _country(country)
    conds = _base_conds(pais, min_ebook_score)
    total_criativos, total_ofertas = db.execute(
        _from(select(func.count(Creative.id), func.count(distinct(_gkey_text())))).where(*conds)
    ).one()

    # países: todos que têm produto digital ativo (para o seletor; cada um é uma lista própria)
    sub = _from(select(
        func.unnest(Creative.countries).label("c"), Creative.id.label("cid"),
        _gkey_text().label("k"),
    )).where(
        Creative.is_active.is_(True), CreativeDigital.ebook_score >= min_ebook_score
    ).subquery()
    paises = [
        DigitalCountry(country=c, creatives=int(n), offers=int(o))
        for c, n, o in db.execute(
            select(sub.c.c, func.count(distinct(sub.c.cid)), func.count(distinct(sub.c.k)))
            .where(sub.c.c != GLOBAL)
            .group_by(sub.c.c)
            .order_by(func.count(distinct(sub.c.cid)).desc(), sub.c.c)
        )
        if c and _PAIS.match(c)
    ]
    return DigitalFacets(
        country=pais,
        total_offers=int(total_ofertas or 0),
        total_creatives=int(total_criativos or 0),
        countries=paises,
        origins=_facet(db, CreativeDigital.origin, conds),
        formats=_facet(db, CreativeDigital.format, conds),
        niches=_facet(db, CreativeSensitive.primary_niche, conds),
        platforms=_facet(db, CreativeDigital.platform, conds),
        langs=_facet(db, CreativeDigital.lang, conds),
        generated_at=datetime.now(UTC),
    )


@router.get("/status", response_model=DigitalStatus)
def get_digital_status(db: Session = Depends(get_db)):
    """Quantos criativos já foram classificados e se a tarefa está rodando."""
    return DigitalStatus(**digital_status(db))


@router.post("/backfill", response_model=DigitalBackfillOut)
def digital_backfill(full: bool = False, db: Session = Depends(get_db)):
    """Enfileira a classificação (full=true refaz tudo). Não duplica se já houver uma na fila."""
    job = enqueue_digital_classify(db, full=full)
    if job is None:
        db.rollback()
        return DigitalBackfillOut(enqueued=False, job_id=None)
    db.commit()
    return DigitalBackfillOut(enqueued=True, job_id=job.id)
