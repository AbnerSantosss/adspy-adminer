"""Léxico dos nichos sensíveis (plano v5, N5a): árvore, termos, sugestões da mineração, teste de
texto e reclassificação. Contrato: wiki `contrato-api.md`.

Toda mudança no léxico sobe `lexicon_version` e limpa os caches (léxico e facetas); a
reclassificação dos criativos fica para `POST /lexicon/reclassify` (ou para o agendador).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select, true
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from adspy.api.routes._sensitive_query import (
    NICHE_GROUPS,
    OTHER_GROUP,
    PRIORITY_NICHES,
    TREE_NICHES,
    clear_facets_cache,
    matched_term,
    niche_group,
    risk_flag,
)
from adspy.api.routes._shared import like_escape
from adspy.db import get_db
from adspy.lexicon import store
from adspy.lexicon.classify import classify_sensitive
from adspy.lexicon.funnel import detect_funnel
from adspy.lexicon.mine_tasks import (
    _SHORT,
    ACEITA,
    PENDENTE,
    RECUSADA,
    _concept_for,
    _find_term,
    accept_suggestion,
    reject_suggestion,
)
from adspy.lexicon.normalize import normalize_plain, normalize_term
from adspy.lexicon.risk import risk_flags
from adspy.lexicon.tasks import (
    CLASSIFY_KIND,
    _host_path,
    classify_config,
    domain_text,
    enqueue_reclassify,
    funnel_destination,
    landing_dict,
)
from adspy.models import CreativeSensitive, Job, LexiconSuggestion, LexiconTerm
from adspy.schemas.lexicon import (
    DimensionKey,
    DimensionNode,
    LexiconSuggestionOut,
    LexiconTermList,
    LexiconTermOut,
    LexiconTestBody,
    LexiconTestOut,
    LexiconTree,
    NicheNode,
    NicheScore,
    ReclassifyOut,
    SubnicheNode,
    SuggestionAccept,
    SuggestionAccepted,
    SuggestionList,
    SuggestionRejected,
    TermCreate,
    TermDeleted,
    TermPatch,
    TermSaved,
)
from adspy.seeds.lexicon_sensitive import DIMENSIONS, KIND_WEIGHT

router = APIRouter(tags=["léxico"])

LANGS = ("pt", "es", "en", "it", "fr", "de", "*")
SEED_SOURCE = "semente"
USER_SOURCE = "usuario"
SENSIVEL = "sensivel"
# dimensão do léxico -> coluna de `creative_sensitive` com as chaves dela
DIMENSION_COLUMNS = {
    "formato": "formats",
    "gancho": "hooks",
    "oferta": "offer_flags",
    "publico": "audience",
    "risco": "risk_flags",
    "funil": "funnel_type",
}
TERM_NOT_FOUND = "Termo não encontrado."
SUGGESTION_NOT_FOUND = "Sugestão não encontrada."
DUPLICATE = "Já existe um termo igual (mesma dimensão, nicho, idioma, termo e tipo)."


# ------------------------------------------------------------------ ajudantes


def _changed(db: Session) -> int:
    """Sobe a versão do léxico, confirma e limpa os caches. Devolve a versão nova."""
    versao = store.bump_lexicon_version(db)
    db.commit()
    store.clear_cache()
    clear_facets_cache()
    return versao


def _clean(valor: str | None) -> str | None:
    return valor.strip() if valor and valor.strip() else None


def _check(nome: str, valor: str, aceitos) -> str:
    if valor not in aceitos:
        raise HTTPException(
            status_code=422,
            detail=f"Valor inválido em {nome}: {valor}. Use: {', '.join(aceitos)}.",
        )
    return valor


def _check_weight(peso: float) -> float:
    if not 0 <= peso <= 2:
        raise HTTPException(status_code=422, detail="O peso vai de 0 a 2.")
    return float(peso)


def _term_or_404(db: Session, term_id: int) -> LexiconTerm:
    termo = db.get(LexiconTerm, term_id)
    if termo is None:
        raise HTTPException(status_code=404, detail=TERM_NOT_FOUND)
    return termo


def _save(db: Session, termo: LexiconTerm, outro_id: int | None = None) -> TermSaved:
    """Confere a chave única, grava e sobe a versão (409 quando vira duplicata)."""
    with db.no_autoflush:  # sem isso a busca já grava o termo e estoura a chave única
        igual = _find_term(db, termo.dimension, termo.niche, termo.lang, termo.term, termo.kind)
    if igual is not None and igual.id != outro_id and igual is not termo:
        db.rollback()
        raise HTTPException(status_code=409, detail=DUPLICATE)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=DUPLICATE) from None
    versao = _changed(db)
    db.refresh(termo)
    return TermSaved(term=LexiconTermOut.model_validate(termo), lexicon_version=versao)


# ------------------------------------------------------------------ árvore


@router.get("/lexicon/tree", response_model=LexiconTree)
def lexicon_tree(db: Session = Depends(get_db)):
    """Grupos, nichos e subnichos do léxico, com termos ligados/desligados e anúncios."""
    termos: dict[tuple[str, str | None], list[int]] = defaultdict(lambda: [0, 0])
    for niche, key, ativo, n in db.execute(
        select(LexiconTerm.niche, LexiconTerm.key, LexiconTerm.active, func.count())
        .where(LexiconTerm.dimension == "nicho", LexiconTerm.niche.is_not(None))
        .group_by(LexiconTerm.niche, LexiconTerm.key, LexiconTerm.active)
    ):
        termos[(niche, key)][0 if ativo else 1] += int(n)

    cs = CreativeSensitive
    sensivel = cs.status == SENSIVEL
    ads_nicho = dict(
        db.execute(
            select(func.unnest(cs.niches).label("n"), func.count())
            .where(sensivel)
            .group_by("n")
        ).all()
    )
    n_col = func.unnest(cs.niches).table_valued("value").render_derived(name="n")
    s_col = func.unnest(cs.subniches).table_valued("value").render_derived(name="s")
    ads_sub = {
        (n, s): int(c)
        for n, s, c in db.execute(
            select(n_col.c.value, s_col.c.value, func.count())
            .select_from(cs)
            .join(n_col, true())
            .join(s_col, true())
            .where(sensivel)
            .group_by(n_col.c.value, s_col.c.value)
        )
    }

    nichos = list(TREE_NICHES)
    nichos += sorted({n for n, _k in termos if n not in TREE_NICHES} | (
        set(ads_nicho) - set(TREE_NICHES)
    ))
    nos: list[NicheNode] = []
    for niche in nichos:
        chaves = list(TREE_NICHES.get(niche, ()))
        chaves += sorted(k for n, k in termos if n == niche and k and k not in chaves)
        subs = [
            SubnicheNode(
                key=k, terms=termos.get((niche, k), [0, 0])[0], ads=ads_sub.get((niche, k), 0)
            )
            for k in chaves
        ]
        if (niche, None) in termos:
            subs.append(SubnicheNode(key=None, terms=termos[(niche, None)][0], ads=0))
        nos.append(
            NicheNode(
                niche=niche,
                group=niche_group(niche),
                priority=niche in PRIORITY_NICHES,
                terms=sum(v[0] for (n, _k), v in termos.items() if n == niche),
                inactive=sum(v[1] for (n, _k), v in termos.items() if n == niche),
                ads=int(ads_nicho.get(niche, 0)),
                subniches=subs,
            )
        )
    grupos = list(NICHE_GROUPS)
    if any(no.group == OTHER_GROUP for no in nos) and OTHER_GROUP not in grupos:
        grupos.append(OTHER_GROUP)

    termos_dim: dict[str, dict[str | None, int]] = defaultdict(dict)
    for dimension, key, n in db.execute(
        select(LexiconTerm.dimension, LexiconTerm.key, func.count())
        .where(LexiconTerm.dimension != "nicho", LexiconTerm.active.is_(True))
        .group_by(LexiconTerm.dimension, LexiconTerm.key)
    ):
        termos_dim[dimension][key] = int(n)
    dimensoes: list[DimensionNode] = []
    for dimension in (d for d in DIMENSIONS if d != "nicho"):
        coluna = getattr(cs, DIMENSION_COLUMNS[dimension])
        valor = coluna if dimension == "funil" else func.unnest(coluna)
        ads = dict(
            db.execute(
                select(valor.label("k"), func.count()).where(sensivel).group_by("k")
            ).all()
        )
        chaves = termos_dim.get(dimension, {})
        dimensoes.append(
            DimensionNode(
                dimension=dimension,
                terms=sum(chaves.values()),
                keys=[
                    DimensionKey(key=k, terms=n, ads=int(ads.get(k, 0)) if k else 0)
                    for k, n in sorted(chaves.items(), key=lambda kv: (kv[0] is None, kv[0] or ""))
                ],
            )
        )
    return LexiconTree(
        version=store.get_version(db), groups=grupos, niches=nos, dimensions=dimensoes
    )


# ------------------------------------------------------------------ termos


@router.get("/lexicon/terms", response_model=LexiconTermList)
def list_terms(
    dimension: str | None = None,
    niche: str | None = None,
    key: str | None = None,
    lang: str | None = None,
    kind: str | None = None,
    source: str | None = None,
    verified: bool | None = None,
    active: bool | None = None,
    collect: bool | None = None,
    q: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    t = LexiconTerm
    conds: list[Any] = []
    for coluna, valor in (
        (t.dimension, dimension), (t.niche, niche), (t.key, key), (t.lang, lang),
        (t.kind, kind), (t.source, source),
    ):
        if _clean(valor) is not None:
            conds.append(coluna == valor.strip())
    for coluna, valor in ((t.verified, verified), (t.active, active), (t.collect, collect)):
        if valor is not None:
            conds.append(coluna.is_(valor))
    busca = _clean(q)
    if busca is not None:
        padrao = f"%{like_escape(busca)}%"
        normal = normalize_term(busca)
        alvo = [t.display.ilike(padrao, escape="\\"), t.term.ilike(padrao, escape="\\")]
        if normal:
            alvo.append(t.term.ilike(f"%{like_escape(normal)}%", escape="\\"))
        conds.append(or_(*alvo))
    total = db.scalar(select(func.count()).select_from(t).where(*conds)) or 0
    linhas = db.scalars(
        select(t)
        .where(*conds)
        .order_by(
            t.dimension, t.niche.nulls_first(), t.key.nulls_first(), t.kind, t.term, t.lang, t.id
        )
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return LexiconTermList(
        items=[LexiconTermOut.model_validate(r) for r in linhas],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post("/lexicon/terms", response_model=TermSaved, status_code=201)
def create_term(body: TermCreate, db: Session = Depends(get_db)):
    dimension = _check("dimension", (body.dimension or "nicho").strip(), DIMENSIONS)
    lang = _check("lang", body.lang.strip(), LANGS)
    kind = _check("kind", body.kind.strip(), tuple(KIND_WEIGHT))
    term = normalize_term(body.term)
    if not term:
        raise HTTPException(status_code=422, detail="O termo está vazio.")
    niche = _clean(body.niche) if dimension == "nicho" else None
    if dimension == "nicho" and niche is None:
        raise HTTPException(status_code=422, detail="Termo de nicho precisa do nicho.")
    key = _clean(body.key)
    peso = _check_weight(body.weight if body.weight is not None else KIND_WEIGHT[kind])
    termo = LexiconTerm(
        concept=_clean(body.concept) or _concept_for(db, term, niche, key, kind, dimension),
        dimension=dimension,
        niche=niche,
        key=key,
        lang=lang,
        term=term,
        display=_clean(body.display) or body.term.strip(),
        kind=kind,
        weight=peso,
        is_prefix=body.is_prefix,
        short_guard=bool(_SHORT.fullmatch(term)) and kind != "emoji",
        collect=body.collect,
        exact_phrase=body.exact_phrase,
        verified=body.verified,
        source=USER_SOURCE,
        active=True,
    )
    db.add(termo)
    return _save(db, termo)


@router.patch("/lexicon/terms/{term_id}", response_model=TermSaved)
def update_term(term_id: int, body: TermPatch, db: Session = Depends(get_db)):
    termo = _term_or_404(db, term_id)
    dados = body.model_dump(exclude_unset=True)
    if "term" in dados:
        novo = normalize_term(dados.pop("term"))
        if not novo:
            raise HTTPException(status_code=422, detail="O termo está vazio.")
        termo.term = novo
    if "kind" in dados:
        if dados["kind"] is None:
            raise HTTPException(status_code=422, detail="O tipo não pode ficar vazio.")
        termo.kind = _check("kind", dados.pop("kind").strip(), tuple(KIND_WEIGHT))
    if "weight" in dados:
        peso = dados.pop("weight")
        termo.weight = _check_weight(peso if peso is not None else KIND_WEIGHT[termo.kind])
    if "niche" in dados:
        niche = _clean(dados.pop("niche"))
        if termo.dimension == "nicho" and niche is None:
            raise HTTPException(status_code=422, detail="Termo de nicho precisa do nicho.")
        termo.niche = niche if termo.dimension == "nicho" else None
    if "display" in dados:
        termo.display = _clean(dados.pop("display")) or termo.term
    for campo in ("key", "concept"):
        if campo in dados:
            setattr(termo, campo, _clean(dados.pop(campo)))
    for campo, valor in dados.items():  # os booleanos
        if valor is None:
            raise HTTPException(status_code=422, detail=f"Dados inválidos: {campo}.")
        setattr(termo, campo, bool(valor))
    termo.updated_at = func.now()
    return _save(db, termo, outro_id=termo.id)


@router.delete("/lexicon/terms/{term_id}", response_model=TermDeleted)
def delete_term(term_id: int, db: Session = Depends(get_db)):
    """Termo da semente só é desligado (a carga da semente não o recria); os outros saem."""
    termo = _term_or_404(db, term_id)
    if termo.source == SEED_SOURCE:
        termo.active = False
        termo.updated_at = func.now()
        apagado = False
    else:
        db.delete(termo)
        apagado = True
    versao = _changed(db)
    return TermDeleted(
        id=term_id, deleted=apagado, deactivated=not apagado, lexicon_version=versao
    )


# ------------------------------------------------------------------ sugestões da mineração


@router.get("/lexicon/suggestions", response_model=SuggestionList)
def list_suggestions(
    status: Literal["pendente", "aceita", "recusada", "todas"] = "pendente",
    niche: str | None = None,
    lang: str | None = None,
    origin: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    s = LexiconSuggestion
    conds: list[Any] = []
    if status != "todas":
        conds.append(s.status == {"pendente": PENDENTE, "aceita": ACEITA,
                                  "recusada": RECUSADA}[status])
    for coluna, valor in ((s.niche_guess, niche), (s.lang, lang), (s.origin, origin)):
        if _clean(valor) is not None:
            conds.append(coluna == valor.strip())
    total = db.scalar(select(func.count()).select_from(s).where(*conds)) or 0
    linhas = db.scalars(
        select(s)
        .where(*conds)
        .order_by(s.support.desc(), s.pages.desc(), s.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return SuggestionList(
        items=[LexiconSuggestionOut.model_validate(r) for r in linhas],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.post("/lexicon/suggestions/{suggestion_id}/accept", response_model=SuggestionAccepted)
def accept(
    suggestion_id: int, body: SuggestionAccept | None = None, db: Session = Depends(get_db)
):
    """Grava o termo no léxico (com as correções do corpo) e marca a sugestão como aceita."""
    correcoes = {k: v for k, v in (body.model_dump() if body else {}).items() if v is not None}
    for campo in ("niche", "key", "display", "dimension", "lang", "kind"):
        if campo in correcoes:
            correcoes[campo] = str(correcoes[campo]).strip()
    if "dimension" in correcoes:
        _check("dimension", correcoes["dimension"], DIMENSIONS)
    if "lang" in correcoes:
        _check("lang", correcoes["lang"], LANGS)
    try:
        termo = accept_suggestion(db, suggestion_id, overrides=correcoes)
    except LookupError:
        db.rollback()
        raise HTTPException(status_code=404, detail=SUGGESTION_NOT_FOUND) from None
    except ValueError as e:
        db.rollback()
        conflito = "já foi aceita" in str(e)
        raise HTTPException(
            status_code=409 if conflito else 422,
            detail="Essa sugestão já foi aceita." if conflito else f"Dados inválidos: {e}.",
        ) from None
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=DUPLICATE) from None
    db.commit()
    store.clear_cache()
    clear_facets_cache()
    sugestao = db.get(LexiconSuggestion, suggestion_id)
    return SuggestionAccepted(
        suggestion=LexiconSuggestionOut.model_validate(sugestao),
        term=LexiconTermOut.model_validate(termo) if termo is not None else None,
        lexicon_version=store.get_version(db),
    )


@router.post("/lexicon/suggestions/{suggestion_id}/reject", response_model=SuggestionRejected)
def reject(suggestion_id: int, db: Session = Depends(get_db)):
    try:
        sugestao = reject_suggestion(db, suggestion_id)
    except LookupError:
        db.rollback()
        raise HTTPException(status_code=404, detail=SUGGESTION_NOT_FOUND) from None
    except ValueError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Essa sugestão já foi aceita.") from None
    db.commit()
    db.refresh(sugestao)
    return SuggestionRejected(suggestion=LexiconSuggestionOut.model_validate(sugestao))


# ------------------------------------------------------------------ teste de texto


@router.post("/lexicon/test", response_model=LexiconTestOut)
def test_text(body: LexiconTestBody, db: Session = Depends(get_db)):
    """Roda o classificador num texto solto, sem gravar nada."""
    texto = body.text.strip()
    if not texto:
        raise HTTPException(status_code=422, detail="O texto está vazio.")
    url = _clean(body.url)
    lang = _clean(body.lang)
    lexico = store.load_lexicon(db)
    cfg = classify_config(db)
    host, caminho = _host_path(url)
    campos = {
        "ad": texto,
        "link_description": _clean(body.link_description),
        "page_name": _clean(body.page_name),
        "page_category": None,
        "ocr": None,
        "landing": None,
        "domain": domain_text(host, caminho) or None,
    }
    res = classify_sensitive(campos, lexico, cfg, lang=lang)
    pagina = landing_dict(None, url)
    funil, sinais = detect_funnel(
        funnel_destination(None, url), pagina, None, lexico, hits=res.hits
    )
    plano = normalize_plain("\n".join(p for p in (texto, campos["link_description"]) if p))
    risco = risk_flags(res, funil, pagina, plano, lexico, min_score=float(cfg["min_score"]))

    achados = [matched_term(m) for m in res.matched]
    subs_por_nicho: dict[str, list[str]] = defaultdict(list)
    for h in res.hits:
        if (
            h.dimension == "nicho" and h.niche and h.key and h.kind != "negativo"
            and h.key in res.subniches and h.key not in subs_por_nicho[h.niche]
        ):
            subs_por_nicho[h.niche].append(h.key)
    nichos = [
        NicheScore(niche=n, score=round(float(s), 4), subniches=subs_por_nicho.get(n, []))
        for n, s in sorted(res.scores.items(), key=lambda kv: -kv[1])
    ]
    motivos_funil = sinais.get(funil) if funil in sinais else [
        m for lista in sinais.values() for m in lista
    ]
    return LexiconTestOut(
        status=res.status,
        score=round(float(res.score), 4),
        primary_niche=res.primary_niche,
        primary_subniche=res.primary_subniche,
        niches=nichos,
        matched=achados,
        funnel_type=funil,
        funnel_signals=list(motivos_funil or []),
        risk_flags=[risk_flag(f, achados) for f in risco["flags"]],
        reg_risk=risco["reg_risk"],
        do_not_model=bool(risco["do_not_model"]),
        reasons=list(risco.get("reasons") or []),
        formats=list(res.formats),
        ingredients=list(res.ingredients),
        concepts=list(res.concepts),
        hooks=list(res.hooks),
        offer_flags=list(res.offer_flags),
        audience=list(res.audience),
        obfuscated=bool(res.obfuscated),
        lexicon_version=lexico.version,
    )


# ------------------------------------------------------------------ reclassificação


@router.post("/lexicon/reclassify", response_model=ReclassifyOut)
def reclassify(db: Session = Depends(get_db)):
    """Enfileira a reclassificação de todos os criativos com a versão atual do léxico."""
    versao = store.get_version(db)
    job = enqueue_reclassify(db, 0, versao)
    if job is not None:
        db.commit()
        return ReclassifyOut(queued=True, job_id=job.id)
    db.rollback()
    existente = db.scalar(
        select(Job.id)
        .where(
            Job.dedupe_key == f"{CLASSIFY_KIND}:all:{versao}:0",
            Job.status.in_(("pending", "running")),
        )
        .order_by(Job.id.desc())
        .limit(1)
    )
    return ReclassifyOut(queued=False, job_id=existente)
