"""Filtros, bloco `sensitive` e facetas das rotas `/sensitive/*` (plano v5, N5a).

O prefixo `_` tira este módulo da descoberta de rotas. Ele não importa `creatives.py`: o dossiê
(`GET /creatives/{id}`) usa `sensitive_info` daqui sem ciclo de importação.

- `SensitiveFilters.groups()` separa as condições SQL por grupo de filtro. A faceta de um grupo
  ignora o próprio grupo e respeita os outros; facetas que ignoram o mesmo conjunto de grupos
  ativos saem da mesma consulta (um `unnest` + `GROUPING SETS`).
- As facetas ficam em memória por 5 minutos (`clear_facets_cache()` limpa quando o usuário corrige
  um criativo ou mexe no léxico).
"""

from __future__ import annotations

import json
import threading
import time as _time
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException, Query
from sqlalchemy import Text, and_, case, exists, func, literal_column, or_, select, true
from sqlalchemy.dialects.postgresql import ARRAY, array
from sqlalchemy.orm import Session, aliased

from adspy.api.routes._creative_filters import growing_condition
from adspy.api.routes._shared import country_condition, flatten, like_escape, market_codes
from adspy.config import settings
from adspy.db import get_db
from adspy.lexicon.risk import FLAG_FIELDS, FLAG_ORDER, GLP1_DRUG_CONCEPT, HIGH_FLAGS, MEDIUM_FLAGS
from adspy.lexicon.tasks import classify_config
from adspy.markets import GLOBAL
from adspy.modeling.compliance import GRAVE_FLAGS, block_reasons, flag_label
from adspy.models import Creative, CreativeSensitive, LandingPage, LexiconTerm, Page, Product
from adspy.schemas.sensitive import FacetValue, SensitiveFacets
from adspy.schemas.sensitive_block import MatchedTerm, RiskFlag, SensitiveInfo
from adspy.scoring.opportunity import RISK_LEVELS

HOME = "BR"
PRIORITY_NICHES: tuple[str, ...] = ("desempenho_masculino", "calvicie", "emagrecimento")
OTHER_GROUP = "Outros"

# árvore do dicionário (wiki `dicionario-nichos-sensiveis`): grupo -> nicho -> subnichos
NICHE_GROUPS: dict[str, dict[str, tuple[str, ...]]] = {
    "Masculino": {
        "desempenho_masculino": (
            "disfuncao_eretil", "ejaculacao_precoce", "libido_testosterona", "aumento_peniano",
            "fertilidade_masculina",
        ),
        "prostata": ("hpb_urinaria", "prostata_geral"),
        "calvicie": (
            "calvicie_masculina", "queda_feminina", "barba", "transplante_protese",
            "couro_cabeludo", "cabelos_brancos",
        ),
        "ginecomastia": (),
    },
    "Peso e metabolismo": {
        "emagrecimento": (
            "glp1_canetas", "truques_receitas", "queimador_termogenico", "apetite_compulsao",
            "inchaco_retencao", "gordura_localizada", "lipedema", "metabolismo_hormonal",
        ),
        "diabetes_glicemia": ("glicemia", "resistencia_insulina"),
        "cardio": ("pressao", "colesterol", "circulacao_arterias"),
        "figado": (),
    },
    "Íntimo e feminino": {
        "saude_intima_feminina": (
            "libido_feminina", "ressecamento", "candidiase_odor", "infeccao_urinaria",
            "rejuvenescimento_intimo",
        ),
        "menopausa": (),
        "fertilidade_sop": ("fertilidade", "sop", "endometriose"),
        "incontinencia": (),
        "produtos_eroticos": ("brinquedos", "geis_lubrificantes"),
    },
    "Dor e corpo": {
        "dor_articulacoes": ("joelho_artrose", "coluna_ciatica", "fibromialgia"),
        "neuropatia": (),
        "varizes_circulacao": (),
        "hemorroidas": (),
        "unhas_fungos": (),
        "pele": (
            "psoriase_dermatite", "vitiligo", "verrugas_acrocordons", "manchas_melasma", "acne",
            "rosacea",
        ),
        "intestino_digestao": (
            "intestino_preso", "gastrite_refluxo", "parasitas_limpeza", "inchaco_gases",
        ),
    },
    "Cabeça e sentidos": {
        "visao": (),
        "audicao_zumbido": (),
        "memoria_cognicao": (),
        "sono_ansiedade": ("insonia", "ansiedade_estresse"),
        "ronco_apneia": (),
        "dentes_halito": ("gengiva", "halito", "clareamento"),
        "vicios": ("cigarro", "alcool"),
    },
}
TREE_NICHES: dict[str, tuple[str, ...]] = {
    n: subs for nichos in NICHE_GROUPS.values() for n, subs in nichos.items()
}
NICHE_GROUP_OF: dict[str, str] = {
    n: grupo for grupo, nichos in NICHE_GROUPS.items() for n in nichos
}

STATUSES = ("sensivel", "duvidoso")
DEFAULT_STATUS = ("sensivel",)
MEDIA_TYPES: dict[str, tuple[str, ...]] = {
    "video": ("VIDEO", "MULTI_VIDEOS"),
    "imagem": ("IMAGE",),
    "carrossel": ("CAROUSEL", "MULTI_IMAGES", "MULTI_MEDIAS", "DCO", "DPA"),
}
NEW_SINCE_DAYS = {"hoje": 0, "7d": 7, "30d": 30}
TOGGLES = ("do_not_model", "obfuscated", "cloaker", "has_vsl", "growing")
# grupos de faceta em `SensitiveFacets.groups` (na ordem do contrato)
FACET_GROUPS = (
    "country", "lang", "niche", "subniche", "status", "funnel", "format", "ingredient",
    "concept", "hook", "offer", "audience", "risk", "reg_risk", "media_type", "platform",
    "checkout", "badge", "new_since",
)
FACET_LIMIT = 200
FACETS_TTL_S = 300
FACETS_MAX = 256

Tab = Literal["desempenho_masculino", "calvicie", "emagrecimento", "outros", "todos"]
Market = Literal["br", "exterior", "tudo"]
Activity = Literal["active", "inactive", "all"]
RegRisk = Literal["baixo", "medio", "alto"]
NewSince = Literal["hoje", "7d", "30d"]


def niche_group(niche: str) -> str:
    """Grupo da árvore do dicionário (nicho fora da árvore cai em "Outros")."""
    return NICHE_GROUP_OF.get(niche, OTHER_GROUP)


def tz_now() -> datetime:
    """Agora no fuso do app (TZ do .env)."""
    try:
        return datetime.now(ZoneInfo(settings.tz))
    except Exception:  # fuso inválido ou sem tzdata
        return datetime.now().astimezone()


def _midnight(hoje: date, dias: int) -> datetime:
    """Meia-noite (fuso do app) de `dias` atrás."""
    dia = hoje - timedelta(days=dias)
    try:
        return datetime.combine(dia, time.min, tzinfo=ZoneInfo(settings.tz))
    except Exception:
        return datetime.combine(dia, time.min).astimezone()


def _txt(valor: str):
    """Constante de texto do código (nunca valor vindo do usuário) direto no SQL."""
    return literal_column("'" + valor.replace("'", "''") + "'", Text)


def _platform_variants(valores: list[str]) -> list[str]:
    saida: list[str] = []
    for v in valores:
        saida.extend((v.upper(), v.lower(), v.capitalize()))
    return list(dict.fromkeys(saida))


# ------------------------------------------------------------------ filtros


@dataclass
class SensitiveFilters:
    """Filtros comuns de `/sensitive/*` já normalizados (contrato: "Filtros comuns")."""

    tab: str = "todos"
    market: str = "tudo"
    countries: list[str] = field(default_factory=list)
    lang: list[str] = field(default_factory=list)
    niche: list[str] = field(default_factory=list)
    subniche: list[str] = field(default_factory=list)
    status: list[str] = field(default_factory=lambda: list(DEFAULT_STATUS))
    min_score: float | None = None
    funnel: list[str] = field(default_factory=list)
    format: list[str] = field(default_factory=list)
    ingredient: list[str] = field(default_factory=list)
    concept: list[str] = field(default_factory=list)
    hook: list[str] = field(default_factory=list)
    offer: list[str] = field(default_factory=list)
    audience: list[str] = field(default_factory=list)
    risk: list[str] = field(default_factory=list)
    max_reg_risk: str | None = None
    hide_do_not_model: bool = False
    obfuscated: bool | None = None
    cloaker: bool | None = None
    media_type: list[str] = field(default_factory=list)
    platform: list[str] = field(default_factory=list)
    checkout: list[str] = field(default_factory=list)
    has_vsl: bool | None = None
    activity: str = "active"
    min_days_active: int | None = None
    max_days_active: int | None = None
    min_replicas: int | None = None
    min_active_ads: int | None = None
    min_page_sens_ads: int | None = None
    growth_min: float | None = None
    growing: bool | None = None
    badge: list[str] = field(default_factory=list)
    min_price_brl: float | None = None
    max_price_brl: float | None = None
    new_since: str | None = None
    q: str | None = None
    page_id: int | None = None
    product_id: int | None = None
    landing_page_id: int | None = None

    def cache_key(self, hoje: date) -> str:
        return json.dumps({**asdict(self), "_hoje": hoje.isoformat()}, sort_keys=True)

    def groups(self, hoje: date) -> dict[str, list]:
        """Condições SQL por grupo (só os grupos ligados). `base` nunca é ignorado."""
        cs = CreativeSensitive
        base: list = [or_(Creative.qualified.is_(True), Creative.sens_tracked.is_(True))]
        if self.activity == "active":
            base.append(Creative.is_active.is_(True))
        elif self.activity == "inactive":
            base.append(Creative.is_active.is_(False))
        if self.min_score is not None:
            base.append(cs.score >= self.min_score)
        if self.q and self.q.strip():
            for termo in self.q.lower().split():
                base.append(Creative.search_text.like(f"%{like_escape(termo)}%", escape="\\"))
        if self.min_days_active is not None:
            base.append(Creative.start_date <= hoje - timedelta(days=self.min_days_active))
        if self.max_days_active is not None:
            base.append(Creative.start_date >= hoje - timedelta(days=self.max_days_active))
        if self.min_replicas is not None:
            base.append(Creative.replicas >= self.min_replicas)
        if self.min_active_ads is not None:
            base.append(Creative.active_ads >= self.min_active_ads)
        if self.growth_min is not None:
            base.append(Creative.growth_7d_pct >= self.growth_min)
        if self.min_price_brl is not None or self.max_price_brl is not None:
            prod = aliased(Product)
            preco = [prod.id == Creative.product_id, prod.price_brl.is_not(None)]
            if self.min_price_brl is not None:
                preco.append(prod.price_brl >= self.min_price_brl)
            if self.max_price_brl is not None:
                preco.append(prod.price_brl <= self.max_price_brl)
            base.append(exists().where(*preco))
        if self.page_id is not None:
            base.append(Creative.page_id == self.page_id)
        if self.product_id is not None:
            base.append(Creative.product_id == self.product_id)
        if self.landing_page_id is not None:
            base.append(Creative.landing_page_id == self.landing_page_id)
        if self.min_page_sens_ads is not None:
            base.append(Page.sens_ads >= self.min_page_sens_ads)

        g: dict[str, list] = {"base": base}
        if self.tab in PRIORITY_NICHES:
            g["tab"] = [cs.niches.contains([self.tab])]
        elif self.tab == "outros":
            g["tab"] = [~cs.niches.contained_by(list(PRIORITY_NICHES))]
        pais: list = []
        if self.market == "br":
            pais.append(country_condition(Creative.countries, [HOME]))
        elif self.market == "exterior":
            pais.append(~Creative.countries.contained_by([HOME]))
        if self.countries:
            pais.append(country_condition(Creative.countries, self.countries))
        if pais:
            g["country"] = pais
        if self.lang:
            g["lang"] = [func.lower(Creative.language).in_(self.lang)]
        for nome, coluna in (
            ("niche", cs.niches), ("subniche", cs.subniches), ("format", cs.formats),
            ("ingredient", cs.ingredients), ("concept", cs.concepts), ("hook", cs.hooks),
            ("offer", cs.offer_flags), ("audience", cs.audience), ("risk", cs.risk_flags),
        ):
            valores = getattr(self, nome)
            if valores:
                g[nome] = [coluna.overlap(list(valores))]
        g["status"] = [cs.status.in_(self.status or list(DEFAULT_STATUS))]
        if self.funnel:
            g["funnel"] = [cs.funnel_type.in_(self.funnel)]
        if self.max_reg_risk in RISK_LEVELS:
            niveis = list(RISK_LEVELS[: RISK_LEVELS.index(self.max_reg_risk) + 1])
            g["reg_risk"] = [func.coalesce(cs.reg_risk, "baixo").in_(niveis)]
        if self.media_type:
            formatos = [f for m in self.media_type for f in MEDIA_TYPES.get(m, ())]
            g["media_type"] = [func.upper(Creative.display_format).in_(formatos)]
        if self.platform:
            g["platform"] = [Creative.platforms.overlap(_platform_variants(self.platform))]
        if self.checkout:
            g["checkout"] = [
                or_(
                    func.lower(LandingPage.checkout).in_(self.checkout),
                    func.lower(LandingPage.store_platform).in_(self.checkout),
                )
            ]
        if self.badge:
            g["badge"] = [Creative.badge.in_(self.badge)]
        if self.new_since in NEW_SINCE_DAYS:
            g["new_since"] = [
                Creative.first_seen_at >= _midnight(hoje, NEW_SINCE_DAYS[self.new_since])
            ]
        if self.hide_do_not_model:
            g["do_not_model"] = [cs.do_not_model.is_(False)]
        if self.obfuscated is not None:
            g["obfuscated"] = [cs.obfuscated.is_(self.obfuscated)]
        if self.cloaker is not None:
            g["cloaker"] = [_toggle_condition("cloaker") == self.cloaker]
        if self.has_vsl is not None:
            vsl = _toggle_condition("has_vsl")
            g["has_vsl"] = [vsl if self.has_vsl else ~vsl]
        if self.growing is not None:
            g["growing"] = [
                growing_condition()
                if self.growing
                else and_(
                    func.coalesce(Creative.growth_7d_pct, 0) <= 0,
                    func.coalesce(Creative.growth_72h_delta, 0) <= 0,
                )
            ]
        return g

    def conditions(self, hoje: date) -> list:
        return [c for conds in self.groups(hoje).values() for c in conds]


def _toggle_condition(nome: str):
    """Condição "ligado" de cada chave da faceta `toggles`."""
    cs = CreativeSensitive
    match nome:
        case "do_not_model":
            return cs.do_not_model.is_(True)
        case "obfuscated":
            return cs.obfuscated.is_(True)
        case "cloaker":
            return func.coalesce(LandingPage.cloaker_suspect, False)
        case "has_vsl":
            return or_(
                LandingPage.vsl_player.is_not(None), func.coalesce(cs.funnel_type, "") == "vsl"
            )
        case _:  # growing
            return growing_condition()


def _check_values(nome: str, valores: list[str], aceitos) -> list[str]:
    ruins = [v for v in valores if v not in aceitos]
    if ruins:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Valor inválido em {nome}: {', '.join(ruins)}. "
                f"Use: {', '.join(aceitos)}."
            ),
        )
    return valores


def sensitive_filters(
    tab: Tab = "todos",
    market: Market = "tudo",
    countries: list[str] | None = Query(None),
    lang: list[str] | None = Query(None),
    niche: list[str] | None = Query(None),
    subniche: list[str] | None = Query(None),
    status: list[str] | None = Query(None),
    min_score: float | None = Query(None, ge=0, le=1),
    funnel: list[str] | None = Query(None),
    format: list[str] | None = Query(None),
    ingredient: list[str] | None = Query(None),
    concept: list[str] | None = Query(None),
    hook: list[str] | None = Query(None),
    offer: list[str] | None = Query(None),
    audience: list[str] | None = Query(None),
    risk: list[str] | None = Query(None),
    max_reg_risk: RegRisk | None = None,
    hide_do_not_model: bool | None = None,
    obfuscated: bool | None = None,
    cloaker: bool | None = None,
    media_type: list[str] | None = Query(None),
    platform: list[str] | None = Query(None),
    checkout: list[str] | None = Query(None),
    has_vsl: bool | None = None,
    activity: Activity = "active",
    min_days_active: int | None = Query(None, ge=0),
    max_days_active: int | None = Query(None, ge=0),
    min_replicas: int | None = Query(None, ge=0),
    min_active_ads: int | None = Query(None, ge=0),
    min_page_sens_ads: int | None = Query(None, ge=0),
    growth_min: float | None = None,
    growing: bool | None = None,
    badge: list[str] | None = Query(None),
    min_price_brl: float | None = Query(None, ge=0),
    max_price_brl: float | None = Query(None, ge=0),
    new_since: NewSince | None = None,
    q: str | None = None,
    page_id: int | None = None,
    product_id: int | None = None,
    landing_page_id: int | None = None,
    db: Session = Depends(get_db),
) -> SensitiveFilters:
    """Dependência do FastAPI: lê a query string e devolve os filtros normalizados."""
    situacoes = _check_values("status", [s.lower() for s in flatten(status)], STATUSES)
    tipos = _check_values(
        "media_type", [m.lower() for m in flatten(media_type)], tuple(MEDIA_TYPES)
    )
    if hide_do_not_model is None:
        hide_do_not_model = bool(classify_config(db).get("hide_do_not_model", False))
    return SensitiveFilters(
        tab=tab,
        market=market,
        countries=market_codes(countries),
        lang=list(dict.fromkeys(v.lower() for v in flatten(lang))),
        niche=list(dict.fromkeys(flatten(niche))),
        subniche=list(dict.fromkeys(flatten(subniche))),
        status=list(dict.fromkeys(situacoes)) or list(DEFAULT_STATUS),
        min_score=min_score,
        funnel=list(dict.fromkeys(flatten(funnel))),
        format=list(dict.fromkeys(flatten(format))),
        ingredient=list(dict.fromkeys(flatten(ingredient))),
        concept=list(dict.fromkeys(flatten(concept))),
        hook=list(dict.fromkeys(flatten(hook))),
        offer=list(dict.fromkeys(flatten(offer))),
        audience=list(dict.fromkeys(flatten(audience))),
        risk=list(dict.fromkeys(flatten(risk))),
        max_reg_risk=max_reg_risk,
        hide_do_not_model=hide_do_not_model,
        obfuscated=obfuscated,
        cloaker=cloaker,
        media_type=list(dict.fromkeys(tipos)),
        platform=list(dict.fromkeys(v.lower() for v in flatten(platform))),
        checkout=list(dict.fromkeys(v.lower() for v in flatten(checkout))),
        has_vsl=has_vsl,
        activity=activity,
        min_days_active=min_days_active,
        max_days_active=max_days_active,
        min_replicas=min_replicas,
        min_active_ads=min_active_ads,
        min_page_sens_ads=min_page_sens_ads,
        growth_min=growth_min,
        growing=growing,
        badge=list(dict.fromkeys(flatten(badge))),
        min_price_brl=min_price_brl,
        max_price_brl=max_price_brl,
        new_since=new_since,
        q=q.strip() if q and q.strip() else None,
        page_id=page_id,
        product_id=product_id,
        landing_page_id=landing_page_id,
    )


def sensitive_from(stmt):
    """FROM comum: criativo + classificação + página (anunciante) + página de venda."""
    return (
        stmt.select_from(Creative)
        .join(CreativeSensitive, CreativeSensitive.creative_id == Creative.id)
        .join(Page, Page.id == Creative.page_id)
        .outerjoin(LandingPage, LandingPage.id == Creative.landing_page_id)
    )


def count_sensitive(db: Session, conds: list) -> int:
    return db.execute(sensitive_from(select(func.count(Creative.id))).where(*conds)).scalar_one()


# ------------------------------------------------------------------ bloco `sensitive`


def matched_term(item: dict[str, Any]) -> MatchedTerm:
    """Item de `creative_sensitive.matched` (regra ou IA) no formato da tela."""
    peso = item.get("weight")
    try:
        peso = float(peso or 0)
    except (TypeError, ValueError):
        peso = 0.0
    return MatchedTerm(
        term=str(item.get("term") or item.get("display") or ""),
        field=str(item.get("field") or ""),
        weight=peso,
        kind=item.get("kind"),
        dimension=item.get("dimension"),
        niche=item.get("niche"),
        key=item.get("key"),
        concept=item.get("concept"),
        via_deobfuscation=bool(item.get("via_deobfuscation")),
        flags=[str(f) for f in item.get("flags") or [] if f],
    )


def _flag_terms(flag: str, matched: list[MatchedTerm]) -> list[str]:
    """Termos do léxico (e motivos da IA) que acenderam a bandeira (mesma régua de `risk.py`)."""
    texto = [m for m in matched if m.field in FLAG_FIELDS and m.kind != "negativo"]

    def por(dimension: str, key: str) -> list[MatchedTerm]:
        return [m for m in texto if m.dimension == dimension and m.key == key]

    match flag:
        case "remedio_controlado" | "prescricao_online":
            achados = [m for m in texto if m.dimension == "nicho" and m.kind == "remedio"]
            achados += [m for m in por("risco", "glp1") if m.concept == GLP1_DRUG_CONCEPT]
            achados += por("risco", "remedio_modificador")
        case "noticia_falsa":
            achados = por("gancho", "noticia") + por("risco", "noticia_falsa")
        case "autoridade_medica":
            achados = por("gancho", "autoridade_medica") + por("risco", "autoridade_medica")
        case "antes_depois":
            achados = por("gancho", "antes_depois")
        case "glp1" | "promessa_cura" | "celebridade" | "selo_orgao":
            achados = por("risco", flag)
        case _:
            achados = []
    achados += [m for m in matched if m.field == "ia" and flag in m.flags]
    return list(dict.fromkeys(m.term for m in achados if m.term))


def risk_flag(flag: str, matched: list[MatchedTerm]) -> RiskFlag:
    nivel = "alto" if flag in HIGH_FLAGS else "medio" if flag in MEDIUM_FLAGS else "baixo"
    return RiskFlag(
        flag=flag,
        label=flag_label(flag),
        level=nivel,
        blocks=flag in GRAVE_FLAGS,
        terms=_flag_terms(flag, matched),
    )


def _flag_order(flag: str) -> tuple[int, str]:
    return (FLAG_ORDER.index(flag) if flag in FLAG_ORDER else len(FLAG_ORDER), flag)


def sensitive_info(db: Session, cs: CreativeSensitive | None) -> SensitiveInfo | None:
    """Linha de `creative_sensitive` pronta para a tela (None = ainda não classificado)."""
    if cs is None:
        return None
    matched = [matched_term(m) for m in cs.matched or [] if isinstance(m, dict)]
    scores: dict[str, float] = {}
    for k, v in (cs.scores or {}).items():
        try:
            scores[str(k)] = float(v)
        except (TypeError, ValueError):
            continue
    return SensitiveInfo(
        status=cs.status,
        score=float(cs.score or 0),
        niches=list(cs.niches or []),
        subniches=list(cs.subniches or []),
        primary_niche=cs.primary_niche,
        primary_subniche=cs.primary_subniche,
        scores=scores,
        funnel_type=cs.funnel_type,
        formats=list(cs.formats or []),
        ingredients=list(cs.ingredients or []),
        concepts=list(cs.concepts or []),
        hooks=list(cs.hooks or []),
        offer_flags=list(cs.offer_flags or []),
        audience=list(cs.audience or []),
        risk_flags=[
            risk_flag(f, matched)
            for f in sorted(dict.fromkeys(cs.risk_flags or []), key=_flag_order)
        ],
        reg_risk=cs.reg_risk,
        do_not_model=bool(cs.do_not_model),
        do_not_model_reasons=(block_reasons(db, cs.creative_id) or []) if cs.do_not_model else [],
        obfuscated=bool(cs.obfuscated),
        matched=matched,
        method=cs.method or "regra",
        user_verdict=cs.user_verdict,
        lexicon_version=int(cs.lexicon_version or 0),
        classified_at=cs.classified_at,
        has_ocr=bool(cs.ocr_text and cs.ocr_text.strip()),
    )


# ------------------------------------------------------------------ nichos do léxico


def lexicon_niches(db: Session) -> dict[str, set[str]]:
    """Nichos e subnichos conhecidos: a árvore do dicionário + o que existe no léxico."""
    nichos: dict[str, set[str]] = {n: set(subs) for n, subs in TREE_NICHES.items()}
    for niche, key in db.execute(
        select(LexiconTerm.niche, LexiconTerm.key)
        .where(LexiconTerm.dimension == "nicho", LexiconTerm.niche.is_not(None))
        .distinct()
    ):
        alvo = nichos.setdefault(niche, set())
        if key:
            alvo.add(key)
    return nichos


# ------------------------------------------------------------------ facetas

# grupos de filtro que cada faceta ignora (a contagem de um grupo não se filtra por ele mesmo)
FACET_IGNORES: dict[str, frozenset[str]] = {
    "_total": frozenset(),
    "market": frozenset({"country"}),
    "tabs": frozenset({"tab", "niche"}),
    **{g: frozenset({g}) for g in FACET_GROUPS},
    **{f"toggle:{t}": frozenset({t}) for t in TOGGLES},
}

_cache_lock = threading.Lock()
_facets_cache: dict[str, tuple[float, SensitiveFacets]] = {}


def clear_facets_cache() -> None:
    """Esquece as facetas guardadas (correção de criativo ou mudança no léxico)."""
    with _cache_lock:
        _facets_cache.clear()


def _arr(*exprs):
    return array(list(exprs), type_=ARRAY(Text))


def _facet_expr(nome: str, hoje: date, toggles: list[str]):
    cs = CreativeSensitive
    match nome:
        case "_total":
            return _arr(_txt("~all"))
        case "market":
            return _arr(
                case((country_condition(Creative.countries, [HOME]), _txt("br"))),
                case((~Creative.countries.contained_by([HOME]), _txt("exterior"))),
                _txt("tudo"),
            )
        case "tabs":
            return func.array_cat(
                cs.niches,
                _arr(
                    case((~cs.niches.contained_by(list(PRIORITY_NICHES)), _txt("outros"))),
                    _txt("todos"),
                ),
                type_=ARRAY(Text),
            )
        case "toggles":
            return _arr(*(case((_toggle_condition(t), _txt(t))) for t in toggles))
        case "country":
            return Creative.countries
        case "lang":
            return _arr(func.lower(Creative.language))
        case "niche":
            return cs.niches
        case "subniche":
            return cs.subniches
        case "status":
            return _arr(cs.status)
        case "funnel":
            return _arr(cs.funnel_type)
        case "format":
            return cs.formats
        case "ingredient":
            return cs.ingredients
        case "concept":
            return cs.concepts
        case "hook":
            return cs.hooks
        case "offer":
            return cs.offer_flags
        case "audience":
            return cs.audience
        case "risk":
            return cs.risk_flags
        case "reg_risk":
            return _arr(func.coalesce(cs.reg_risk, _txt("baixo")))
        case "media_type":
            formato = func.upper(Creative.display_format)
            return _arr(
                case(
                    *((formato.in_(valores), _txt(tipo)) for tipo, valores in MEDIA_TYPES.items())
                )
            )
        case "platform":
            return Creative.platforms
        case "checkout":
            loja, ck = func.lower(LandingPage.store_platform), func.lower(LandingPage.checkout)
            return _arr(ck, case((loja.is_distinct_from(ck), loja)))
        case "badge":
            return _arr(Creative.badge)
        case _:  # new_since
            return _arr(
                *(
                    case((Creative.first_seen_at >= _midnight(hoje, dias), _txt(rotulo)))
                    for rotulo, dias in NEW_SINCE_DAYS.items()
                )
            )


def _bucket_counts(
    db: Session, conds: list, nomes: list[str], hoje: date, toggles: list[str]
) -> dict[str, Counter[str]]:
    """Uma consulta: cada faceta vira um array por criativo; `unnest` + `GROUPING SETS`."""
    exprs = [_facet_expr(n, hoje, toggles).label(n) for n in nomes]
    f = sensitive_from(select(*exprs)).where(*conds).subquery("f")
    u = func.unnest(*(f.c[n] for n in nomes)).table_valued(*nomes).render_derived(name="u")
    colunas = [u.c[n] for n in nomes]
    stmt = (
        select(*colunas, func.count())
        .select_from(f)
        .join(u, true())
        .group_by(func.grouping_sets(*colunas))
    )
    out: dict[str, Counter[str]] = {n: Counter() for n in nomes}
    for row in db.execute(stmt):
        *valores, n = row
        for nome, valor in zip(nomes, valores, strict=True):
            if valor is not None:
                out[nome][str(valor)] += int(n)
                break
    return out


def _top(contagem: Counter[str]) -> list[FacetValue]:
    itens = sorted(contagem.items(), key=lambda kv: (-kv[1], kv[0]))[:FACET_LIMIT]
    return [FacetValue(value=v, count=c) for v, c in itens]


def compute_facets(db: Session, filtros: SensitiveFilters, hoje: date) -> SensitiveFacets:
    grupos = filtros.groups(hoje)
    ativos = set(grupos) - {"base"}
    baldes: dict[frozenset[str], list[str]] = {}
    for faceta, ignora in FACET_IGNORES.items():
        baldes.setdefault(frozenset(ignora & ativos), []).append(faceta)
    baldes.setdefault(frozenset(), [])
    if "_total" not in baldes[frozenset()]:
        baldes[frozenset()].append("_total")

    contagens: dict[str, Counter[str]] = {}
    for excluir, facetas in baldes.items():
        conds = [c for g, cs in grupos.items() if g not in excluir for c in cs]
        if "status" in excluir:  # a faceta de status só conta sensivel e duvidoso
            conds.append(CreativeSensitive.status.in_(STATUSES))
        toggles = [f.split(":", 1)[1] for f in facetas if f.startswith("toggle:")]
        nomes = [f for f in facetas if not f.startswith("toggle:")]
        if toggles:
            nomes.append("toggles")
        res = _bucket_counts(db, conds, nomes, hoje, toggles)
        for nome, cont in res.items():
            if nome == "toggles":
                for t in toggles:
                    contagens[f"toggle:{t}"] = Counter({t: cont.get(t, 0)})
            else:
                contagens[nome] = cont

    paises = Counter(contagens.get("country", Counter()))
    global_n = paises.pop(GLOBAL, 0)
    if global_n:
        for p in list(paises):
            paises[p] += global_n
    plataformas: Counter[str] = Counter()
    for p, n in contagens.get("platform", Counter()).items():
        plataformas[p.lower()] += n
    grupos_out: dict[str, list[FacetValue]] = {}
    for g in FACET_GROUPS:
        cont = contagens.get(g, Counter())
        if g == "country":
            cont = paises
        elif g == "platform":
            cont = plataformas
        elif g == "status":
            cont = Counter({k: v for k, v in cont.items() if k in STATUSES})
        elif g == "new_since":
            grupos_out[g] = [
                FacetValue(value=k, count=cont.get(k, 0)) for k in NEW_SINCE_DAYS
            ]
            continue
        grupos_out[g] = _top(cont)

    mercado = contagens.get("market", Counter())
    abas = contagens.get("tabs", Counter())
    return SensitiveFacets(
        total=contagens.get("_total", Counter()).get("~all", 0),
        market={k: mercado.get(k, 0) for k in ("br", "exterior", "tudo")},
        tabs={
            **{n: abas.get(n, 0) for n in PRIORITY_NICHES},
            "outros": abas.get("outros", 0),
            "todos": abas.get("todos", 0),
        },
        groups=grupos_out,
        toggles={t: contagens.get(f"toggle:{t}", Counter()).get(t, 0) for t in TOGGLES},
        cached=False,
        generated_at=tz_now(),
    )


def cached_facets(db: Session, filtros: SensitiveFilters, hoje: date) -> SensitiveFacets:
    """Facetas com cache em memória de 5 minutos por conjunto de filtros."""
    chave = filtros.cache_key(hoje)
    agora = _time.monotonic()
    with _cache_lock:
        achado = _facets_cache.get(chave)
        if achado is not None and agora - achado[0] < FACETS_TTL_S:
            return achado[1].model_copy(update={"cached": True})
    facetas = compute_facets(db, filtros, hoje)
    with _cache_lock:
        vencidos = [k for k, (t, _f) in _facets_cache.items() if agora - t >= FACETS_TTL_S]
        for k in vencidos:
            _facets_cache.pop(k, None)
        while len(_facets_cache) >= FACETS_MAX:
            mais_velho = min(_facets_cache, key=lambda k: _facets_cache[k][0])
            _facets_cache.pop(mais_velho, None)
        _facets_cache[chave] = (agora, facetas)
    return facetas
