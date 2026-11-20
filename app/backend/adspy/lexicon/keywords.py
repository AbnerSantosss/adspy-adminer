"""Palavras de coleta dos nichos sensíveis (plano v5, N2): sincronização, rendimento e poda.

`sensitive_keywords_sync` (fila `ops`, diária) cria e atualiza a tabela `keywords` a partir do
léxico ([[dicionario-nichos-sensiveis]] §11):

- termos de nicho com `collect = true`, ativos e conferidos (as listas obrigatórias do §11),
  no limite de 25 por nicho prioritário e idioma e 6 por nicho comum e idioma;
- pegadas de pague na entrega e de funil (dimensões `oferta` e `funil`) só com
  `sensitive_collect.footprint_keywords` ligado (H7);
- produtos descobertos: termo `produto` conferido, com duas palavras ou mais ou seis letras ou
  mais, vira palavra nos países onde o conceito apareceu (`concept_markets`) e nos países do
  mesmo idioma, até `max_auto_keywords_day` palavras novas por dia, dentro do mesmo limite.

País de cada idioma (§11): pt → BR (Portugal só com a lista própria), es → MX, CO, CL, PE, AR e
ES (`contraentrega` só CO e PE), en → US, CA, GB e AU, it/fr/de → IT, FR e DE; sempre filtrado
por `sensitive_countries`. Termo com `exact_phrase` (o que o dicionário pôs entre aspas) busca
por frase exata; com `exact_phrase_multiword` ligado, todo termo de duas palavras ou mais.

Palavra cadastrada à mão nunca é tocada nem duplicada: só ganha `sens_niche` e `sens_key`
(para o rendimento aparecer) e continua na coleta geral. Palavra que a sincronização criou e
que deixou de valer é desligada; só ela é religada se voltar a valer.

`sensitive_keyword_tally` (fila `ops`) conta, depois de cada coleta de palavra sensível e
quando a classificação terminou, quantos anúncios lidos eram sensíveis. Mantém
`ads_sensitive_total`, `zero_runs` e `recent_yield` (sensíveis ÷ vistos nas últimas 3 coletas)
e, nas palavras que não são manuais:

- rodízio: intervalo de `yield_intervals_days` (alto ≥ 30%: 2 dias, médio 10–30%: 4 dias,
  baixo < 10%: 7 dias);
- poda: depois de `prune_after_runs` coletas com menos de `prune_min_sensitive` anúncios
  sensíveis no total, `auto_paused_at` e reteste em `prune_retry_days`; no reteste, achar
  algum sensível despausa.

Coleta vazia (0 anúncios lidos) de palavra que já trouxe anúncios não entra na conta: é o
bloqueio silencioso da Meta (lista vazia sem aviso, visto em 23/10/2026), não falta de oferta.

O histórico das últimas coletas fica em `settings.sensitive_keyword_history` (a coluna própria
em `collect_runs` fica para uma migração futura).
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from adspy.jobs import queue
from adspy.jobs.handlers import register
from adspy.jobs.scheduler import (
    QUEUE_OPS,
    _aware,
    get_sensitive_config,
    get_setting,
    local_day,
    sensitive_int,
    set_setting,
    utcnow,
)
from adspy.lexicon.normalize import normalize_term
from adspy.markets import MARKET_BY_CODE, normalize_country
from adspy.models import (
    CollectRun,
    ConceptMarket,
    Creative,
    CreativeSensitive,
    Job,
    Keyword,
    LexiconTerm,
    Setting,
)

log = logging.getLogger(__name__)

SYNC_KIND = "sensitive_keywords_sync"
TALLY_KIND = "sensitive_keyword_tally"
PRIORITY_SENSITIVE_TALLY = 90
CLASSIFY_KIND = "classify_sensitive"  # tarefa do N1 (adspy.lexicon.tasks)

STATE_KEY = "sensitive_keywords_sync_state"
HISTORY_KEY = "sensitive_keyword_history"

TALLY_DELAY = timedelta(minutes=10)  # espera a classificação dos criativos novos
TALLY_RETRY = timedelta(minutes=5)
TALLY_MAX_WAITS = 12  # no máximo mais 1 h esperando a classificação
HISTORY_MIN = 3  # rendimento: últimas 3 coletas

SOURCE_DICT = "dicionario"
SOURCE_PRODUCT = "produto"
MANAGED_SOURCES = (SOURCE_DICT, SOURCE_PRODUCT)
FOOTPRINT_NICHE = "pegadas"
FOOTPRINT_DIMENSIONS = ("oferta", "funil")

CAP_PRIORITY = 25  # palavras por nicho prioritário e idioma (§11)
CAP_COMMON = 6  # palavras por nicho comum e idioma
PRODUCT_MIN_LETTERS = 6

# nicho geral (`keywords.niche`) de cada nicho sensível: os de desempenho, próstata, calvície e
# produtos eróticos ficam em "adulto" (como no filtro `adult_niche`); os outros, em "saude"
ADULT_NICHES = frozenset({"desempenho_masculino", "prostata", "calvicie", "produtos_eroticos"})

# Portugal (§11): só estas; as da primeira lista valem também para o Brasil
PT_SHARED = frozenset(
    normalize_term(t)
    for t in (
        "ejaculação precoce", "queda de cabelo", "calvície", "emagrecer", "perder peso",
        "gordura abdominal", "ozempic natural", "próstata",
    )
)
PT_ONLY = frozenset(
    normalize_term(t)
    for t in (
        "disfunção eréctil", "impotência", "pagamento na entrega", "pagamento à cobrança",
    )
)
PT_ONLY_COUNTRY = "PT"
ES_RESTRICTED = {normalize_term("contraentrega"): ("CO", "PE")}

# tipos que não viram palavra de nicho manual (rótulo de palavra manual)
_TAG_SKIP_KINDS = frozenset({"negativo", "emoji"})


# --------------------------------------------------------------------------- regras puras


def keyword_niche(sens_niche: str | None) -> str | None:
    """`keywords.niche` (filtro geral) de uma palavra sensível."""
    if not sens_niche or sens_niche == FOOTPRINT_NICHE:
        return None
    return "adulto" if sens_niche in ADULT_NICHES else "saude"


def niche_cap(niche: str | None, priority: list[str]) -> int:
    """Limite de palavras por nicho e idioma: 25 nos prioritários, 6 nos comuns."""
    return CAP_PRIORITY if niche in priority else CAP_COMMON


def eligible_length(term: str) -> bool:
    """Regra do §11: duas palavras ou mais, ou seis letras ou mais."""
    norm = normalize_term(term)
    if len(norm.split()) >= 2:
        return True
    return sum(ch.isalpha() for ch in norm) >= PRODUCT_MIN_LETTERS


def language_of(country: str) -> str | None:
    m = MARKET_BY_CODE.get(normalize_country(country))
    return m.language if m else None


def countries_for(
    norm: str, lang: str, countries: list[str], *, product: bool = False
) -> list[str]:
    """Países onde um termo do idioma `lang` vira palavra (§11), dentro de `countries`.

    pt: Brasil com tudo menos a lista só de Portugal; Portugal só com a sua lista (produto vale
    nos dois). es: `contraentrega` só CO e PE. Os outros idiomas: os países daquele idioma.
    """
    alvo = [c for c in countries if language_of(c) == lang]
    if lang == "pt" and not product:
        saida = []
        for c in alvo:
            if c == PT_ONLY_COUNTRY:
                if norm in PT_SHARED or norm in PT_ONLY:
                    saida.append(c)
            elif norm not in PT_ONLY:
                saida.append(c)
        return saida
    restrito = ES_RESTRICTED.get(norm) if lang == "es" else None
    if restrito is not None:
        return [c for c in alvo if c in restrito]
    return alvo


def yield_band(recent_yield: float | None) -> str:
    """Faixa de rendimento: alto (≥ 30%), medio (10% a 30%) ou baixo (< 10%)."""
    y = recent_yield or 0.0
    if y >= 0.30:
        return "alto"
    if y >= 0.10:
        return "medio"
    return "baixo"


def interval_for(cfg: dict, band: str) -> int:
    """Intervalo em horas da faixa de rendimento (`yield_intervals_days`)."""
    padrao = {"alto": 2, "medio": 4, "baixo": 7}
    dias_cfg = cfg.get("yield_intervals_days")
    dias = dias_cfg.get(band) if isinstance(dias_cfg, dict) else None
    if not isinstance(dias, (int, float)) or isinstance(dias, bool) or dias <= 0:
        dias = padrao[band]
    return max(1, int(round(float(dias) * 24)))


# --------------------------------------------------------------------------- sincronização


@dataclass
class Wanted:
    """Uma palavra que a sincronização quer ter (termo normalizado + país)."""

    display: str
    norm: str
    country: str
    lang: str
    sens_niche: str
    sens_key: str | None
    source: str
    exact: bool
    hits: int = 0


@dataclass
class SyncReport:
    """Resumo de uma sincronização (vai para o log e para o relatório)."""

    skipped: str | None = None
    created: Counter = field(default_factory=Counter)  # (país, nicho) -> palavras criadas
    updated: int = 0
    reactivated: int = 0
    deactivated: int = 0
    manual_conflicts: int = 0
    manual_tagged: int = 0
    products_created: int = 0
    products_waiting: int = 0
    active: Counter = field(default_factory=Counter)  # (país, nicho) -> ativas depois

    @property
    def created_total(self) -> int:
        return sum(self.created.values())

    def as_dict(self) -> dict:
        return {
            "skipped": self.skipped,
            "created": self.created_total,
            "updated": self.updated,
            "reactivated": self.reactivated,
            "deactivated": self.deactivated,
            "manual_conflicts": self.manual_conflicts,
            "manual_tagged": self.manual_tagged,
            "products_created": self.products_created,
            "products_waiting": self.products_waiting,
            "active_total": sum(self.active.values()),
            "created_by": {f"{p}/{n}": q for (p, n), q in sorted(self.created.items())},
            "active_by": {f"{p}/{n}": q for (p, n), q in sorted(self.active.items())},
        }


def _exact(term: LexiconTerm, cfg: dict) -> bool:
    if term.exact_phrase:
        return True
    multi = len(normalize_term(term.display).split()) >= 2
    return bool(cfg.get("exact_phrase_multiword")) and multi


def _lexicon_wanted(session: Session, cfg: dict) -> dict[tuple[str, str], Wanted]:
    """Palavras das listas do §11 (`collect = true`), com o limite por nicho e idioma."""
    dims = ["nicho"]
    if cfg.get("footprint_keywords"):
        dims.extend(FOOTPRINT_DIMENSIONS)
    termos = session.execute(
        select(LexiconTerm)
        .where(
            LexiconTerm.collect.is_(True),
            LexiconTerm.active.is_(True),
            LexiconTerm.verified.is_(True),
            LexiconTerm.dimension.in_(dims),
            LexiconTerm.lang != "*",
        )
        .order_by(LexiconTerm.hits_7d.desc(), LexiconTerm.id)
    ).scalars().all()
    prio = cfg["priority"]
    paises = cfg["countries"]
    usados: dict[tuple[str, str], set[str]] = {}
    saida: dict[tuple[str, str], Wanted] = {}
    for t in termos:
        pegada = t.dimension in FOOTPRINT_DIMENSIONS
        nicho = FOOTPRINT_NICHE if pegada else t.niche
        if not nicho:
            continue
        norm = normalize_term(t.display) or t.term
        if not pegada:
            ja = usados.setdefault((nicho, t.lang), set())
            if norm not in ja and len(ja) >= niche_cap(nicho, prio):
                continue
            ja.add(norm)
        for pais in countries_for(norm, t.lang, paises):
            chave = (norm, pais)
            if chave in saida:
                continue  # o mesmo termo em dois nichos: fica o primeiro (mais acertos)
            saida[chave] = Wanted(
                display=t.display.strip(), norm=norm, country=pais, lang=t.lang,
                sens_niche=nicho, sens_key=t.key if not pegada else (t.key or t.dimension),
                source=SOURCE_DICT, exact=_exact(t, cfg), hits=t.hits_7d,
            )
    return saida


def _product_candidates(
    session: Session, cfg: dict, base: dict[tuple[str, str], Wanted]
) -> list[Wanted]:
    """Produtos conferidos (`kind = 'produto'`) que podem virar palavra, do mais visto ao menos.

    País: onde o conceito apareceu (`concept_markets`) mais os países do mesmo idioma, só os de
    `sensitive_countries`.
    """
    termos = session.execute(
        select(LexiconTerm)
        .where(
            LexiconTerm.kind == "produto",
            LexiconTerm.dimension == "nicho",
            LexiconTerm.active.is_(True),
            LexiconTerm.verified.is_(True),
            LexiconTerm.lang != "*",
        )
        .order_by(LexiconTerm.hits_7d.desc(), LexiconTerm.id)
    ).scalars().all()
    if not termos:
        return []
    paises = cfg["countries"]
    conceitos = {t.concept for t in termos if t.concept}
    onde: dict[str, set[str]] = {}
    if conceitos:
        for conceito, pais in session.execute(
            select(ConceptMarket.concept, ConceptMarket.country).where(
                ConceptMarket.concept.in_(conceitos),
                (ConceptMarket.ads_active > 0) | (ConceptMarket.creatives > 0),
            )
        ):
            onde.setdefault(conceito, set()).add(normalize_country(pais))
    saida: list[Wanted] = []
    vistos: set[tuple[str, str]] = set(base)
    for t in termos:
        if not t.niche or not eligible_length(t.display):
            continue
        norm = normalize_term(t.display) or t.term
        alvo = countries_for(norm, t.lang, paises, product=True)
        extra = sorted(c for c in onde.get(t.concept or "", set()) if c in paises)
        for pais in list(dict.fromkeys([*extra, *alvo])):
            if (norm, pais) in vistos:
                continue
            vistos.add((norm, pais))
            saida.append(
                Wanted(
                    display=t.display.strip(), norm=norm, country=pais,
                    lang=language_of(pais) or t.lang, sens_niche=t.niche, sens_key=t.key,
                    source=SOURCE_PRODUCT, exact=_exact(t, cfg), hits=t.hits_7d,
                )
            )
    return saida


def _load_state(session: Session, now: datetime) -> dict:
    estado = get_setting(session, STATE_KEY)
    estado = dict(estado) if isinstance(estado, dict) else {}
    hoje = local_day(now).isoformat()
    if estado.get("day") != hoje:
        estado["day"] = hoje
        estado["products_created"] = 0
    desligadas = estado.get("deactivated")
    if not isinstance(desligadas, list):
        desligadas = []
    estado["deactivated"] = sorted({int(i) for i in desligadas if isinstance(i, int)})
    return estado


def _apply(kw: Keyword, w: Wanted) -> bool:
    """Atualiza a palavra gerida com o que o léxico diz. Devolve True se mudou algo."""
    novo = {
        "language": w.lang,
        "niche": keyword_niche(w.sens_niche),
        "sens_niche": w.sens_niche,
        "sens_key": w.sens_key,
        "source": w.source,
        "exact_phrase": w.exact,
    }
    mudou = False
    for campo, valor in novo.items():
        if getattr(kw, campo) != valor:
            setattr(kw, campo, valor)
            mudou = True
    return mudou


def _new_keyword(w: Wanted, cfg: dict) -> Keyword:
    return Keyword(
        term=w.display,
        country=w.country,
        language=w.lang,
        niche=keyword_niche(w.sens_niche),
        active=True,
        interval_h=interval_for(cfg, "medio"),
        max_ads=sensitive_int(cfg, "default_max_ads", 1),
        next_run_at=None,
        source=w.source,
        sens_niche=w.sens_niche,
        sens_key=w.sens_key,
        exact_phrase=w.exact,
    )


def _tag_manuals(session: Session, manuais: list[Keyword]) -> int:
    """Palavras manuais de nicho adulto ou saúde sem `sens_niche` ganham o nicho do léxico."""
    alvo = [kw for kw in manuais if kw.sens_niche is None and kw.niche in ("adulto", "saude")]
    if not alvo:
        return 0
    from adspy.lexicon.match import match_text
    from adspy.lexicon.store import load_lexicon

    lexico = load_lexicon(session)
    conferidos = set(
        session.execute(
            select(LexiconTerm.id).where(
                LexiconTerm.verified.is_(True), LexiconTerm.dimension == "nicho"
            )
        ).scalars()
    )
    n = 0
    for kw in alvo:
        hits, _ = match_text(kw.term, lexico, lang=kw.language)
        bons = [
            h for h in hits
            if h.dimension == "nicho" and h.niche and h.kind not in _TAG_SKIP_KINDS
            and (h.term_id is None or h.term_id in conferidos)
        ]
        if not bons:
            continue
        melhor = max(bons, key=lambda h: (h.weight, len(h.term)))
        kw.sens_niche = melhor.niche
        kw.sens_key = melhor.key
        n += 1
    return n


def sync_keywords(session: Session, now: datetime | None = None) -> SyncReport:
    """Cria, atualiza, desliga e religa as palavras sensíveis. Não faz commit."""
    agora = _aware(now or utcnow())
    cfg = get_sensitive_config(session)
    rel = SyncReport()
    if not cfg["enabled"]:
        rel.skipped = "coleta sensível desligada"
        return rel
    paises = cfg["countries"]
    if not paises:
        rel.skipped = "nenhum país em sensitive_countries"
        return rel

    estado = _load_state(session, agora)
    desligadas = set(estado["deactivated"])
    base = _lexicon_wanted(session, cfg)
    produtos = _product_candidates(session, cfg, base)

    existentes: dict[tuple[str, str], Keyword] = {}
    manuais: list[Keyword] = []
    repetidas: list[Keyword] = []  # geridas com o mesmo termo e país de outra: saem
    for kw in session.execute(select(Keyword).order_by(Keyword.id)).scalars():
        chave = (normalize_term(kw.term), normalize_country(kw.country))
        atual = existentes.get(chave)
        # a manual (ou outra que não é nossa) ganha: com ela, a sincronização não cria nada
        if atual is None or (atual.source in MANAGED_SOURCES and kw.source not in MANAGED_SOURCES):
            if atual is not None:
                repetidas.append(atual)
            existentes[chave] = kw
        elif kw.source in MANAGED_SOURCES:
            repetidas.append(kw)
        if kw.source not in MANAGED_SOURCES:
            manuais.append(kw)

    vistas: set[int] = set()

    def _sincroniza(w: Wanted) -> Keyword | None:
        kw = existentes.get((w.norm, w.country))
        if kw is None:
            return None
        if kw.source not in MANAGED_SOURCES:
            rel.manual_conflicts += 1
            if kw.sens_niche is None:
                kw.sens_niche = w.sens_niche
                kw.sens_key = w.sens_key
                rel.manual_tagged += 1
            return kw
        vistas.add(kw.id)
        if _apply(kw, w):
            rel.updated += 1
        if not kw.active and kw.id in desligadas:
            kw.active = True
            desligadas.discard(kw.id)
            rel.reactivated += 1
        return kw

    novas: list[Keyword] = []
    for w in base.values():
        if _sincroniza(w) is None:
            kw = _new_keyword(w, cfg)
            session.add(kw)
            existentes[(w.norm, w.country)] = kw
            novas.append(kw)
            rel.created[(w.country, w.sens_niche)] += 1

    # produtos: os que já são palavra só atualizam; os novos entram no limite do dia e do nicho
    elegiveis_produto = {(w.norm, w.country) for w in produtos}
    limite_dia = sensitive_int(cfg, "max_auto_keywords_day", 0)
    criados_hoje = int(estado.get("products_created") or 0)
    ocupacao: dict[tuple[str, str], set[str]] = {}
    for w in base.values():
        if w.sens_niche != FOOTPRINT_NICHE:
            ocupacao.setdefault((w.sens_niche, w.lang), set()).add(w.norm)
    for kw in existentes.values():
        if kw.source == SOURCE_PRODUCT and kw.active and kw.sens_niche:
            ocupacao.setdefault((kw.sens_niche, kw.language), set()).add(normalize_term(kw.term))
    for w in produtos:
        if _sincroniza(w) is not None:
            continue
        ja = ocupacao.setdefault((w.sens_niche, w.lang), set())
        if w.norm not in ja and len(ja) >= niche_cap(w.sens_niche, cfg["priority"]):
            continue
        if criados_hoje >= limite_dia:
            rel.products_waiting += 1
            continue
        kw = _new_keyword(w, cfg)
        session.add(kw)
        existentes[(w.norm, w.country)] = kw
        novas.append(kw)
        ja.add(w.norm)
        criados_hoje += 1
        rel.products_created += 1
        rel.created[(w.country, w.sens_niche)] += 1

    # desliga as palavras geridas que deixaram de valer (só elas voltam a ser religadas)
    queridas = set(base) | elegiveis_produto
    for chave, kw in existentes.items():
        if kw.source not in MANAGED_SOURCES or kw.id is None or kw.id in vistas:
            continue
        if chave in queridas:
            continue
        if kw.active:
            kw.active = False
            desligadas.add(kw.id)
            rel.deactivated += 1
    for kw in repetidas:
        if kw.active:
            kw.active = False
            rel.deactivated += 1

    rel.manual_tagged += _tag_manuals(session, manuais)
    session.flush()

    for kw in existentes.values():
        if kw.source in MANAGED_SOURCES and kw.active and kw.auto_paused_at is None:
            rel.active[(normalize_country(kw.country), kw.sens_niche or "")] += 1

    estado["products_created"] = criados_hoje
    estado["deactivated"] = sorted(desligadas)
    estado["last_sync_at"] = agora.isoformat()
    estado["last_report"] = {
        k: v for k, v in rel.as_dict().items() if k not in ("created_by", "active_by")
    }
    set_setting(session, STATE_KEY, estado)
    log.info(
        "Palavras sensíveis: %s criada(s) (%s produto[s]), %s atualizada(s), %s religada(s), "
        "%s desligada(s), %s manual(is) com conflito, %s ativa(s)",
        rel.created_total, rel.products_created, rel.updated, rel.reactivated,
        rel.deactivated, rel.manual_conflicts, sum(rel.active.values()),
    )
    return rel


@register(SYNC_KIND)
def sensitive_keywords_sync(session: Session, payload: dict) -> None:
    sync_keywords(session)
    session.commit()


# --------------------------------------------------------------------------- rendimento e poda


def _creative_counts(session: Session, raws: list[dict]) -> dict[int, int]:
    """Anúncios lidos por criativo interno (mesmo filtro da ingestão: id e página)."""
    from adspy.collector.parse import parse_ad

    por_chave: dict[str, set[str]] = {}
    for raw in raws or []:
        try:
            r = parse_ad(raw)
        except Exception:
            continue
        if r.ad_archive_id and r.page_id:
            por_chave.setdefault(r.creative_key, set()).add(str(r.ad_archive_id))
    if not por_chave:
        return {}
    chaves = sorted(por_chave)
    saida: dict[int, int] = {}
    for i in range(0, len(chaves), 1000):
        for cid, chave in session.execute(
            select(Creative.id, Creative.creative_key).where(
                Creative.creative_key.in_(chaves[i : i + 1000])
            )
        ):
            saida[int(cid)] = len(por_chave[chave])
    return saida


def enqueue_keyword_tally(
    session: Session, kw: Keyword, run: CollectRun, raws: list[dict] | None
) -> None:
    """Pede a contagem de sensíveis da coleta `run` (chamada pelo `collect_keyword`).

    Sem anúncios, conta na hora (zero sensíveis). Com anúncios, enfileira a contagem para daqui
    a 10 min, depois da classificação dos criativos novos. Não faz commit.
    """
    criativos = _creative_counts(session, list(raws or []))
    vistos = int(run.ads_seen or 0) or sum(criativos.values())
    if not criativos:
        apply_tally(session, kw, run.id, vistos, 0, run.started_at)
        return
    from sqlalchemy import func

    agora = session.execute(select(func.now())).scalar_one()
    queue.enqueue(
        session, QUEUE_OPS, TALLY_KIND,
        {
            "keyword_id": kw.id,
            "run_id": run.id,
            "seen": vistos,
            "creatives": {str(cid): n for cid, n in sorted(criativos.items())},
            "enqueued_at": agora.isoformat(),
            "waits": 0,
        },
        dedupe_key=f"sens_tally:{run.id}:0",
        priority=PRIORITY_SENSITIVE_TALLY,
        run_after=agora + TALLY_DELAY,
    )


def _classification_pending(session: Session, desde: datetime) -> bool:
    """Ainda há `classify_sensitive` enfileirada até o momento da coleta?"""
    return bool(
        session.execute(
            select(Job.id)
            .where(
                Job.kind == CLASSIFY_KIND,
                Job.status.in_(("pending", "running")),
                Job.created_at <= desde,
            )
            .limit(1)
        ).first()
    )


def _history(session: Session) -> Setting:
    """Linha de `settings` do histórico, travada para atualizar (duas contagens ao mesmo tempo
    não se sobrescrevem)."""
    session.execute(
        pg_insert(Setting)
        .values(key=HISTORY_KEY, value={})
        .on_conflict_do_nothing(index_elements=["key"])
    )
    return session.execute(
        select(Setting).where(Setting.key == HISTORY_KEY).with_for_update()
    ).scalar_one()


def apply_tally(
    session: Session,
    kw: Keyword,
    run_id: int,
    seen: int,
    sensitive: int,
    started_at: datetime | None,
    now: datetime | None = None,
) -> None:
    """Grava o resultado de uma coleta da palavra: totais, rendimento, rodízio e poda."""
    agora = _aware(now or utcnow())
    cfg = get_sensitive_config(session)
    linha = _history(session)
    historico = dict(linha.value) if isinstance(linha.value, dict) else {}
    guardar = max(HISTORY_MIN, sensitive_int(cfg, "prune_after_runs", 1))
    lista = [e for e in historico.get(str(kw.id), []) if isinstance(e, list) and len(e) == 3]
    if any(e[0] == run_id for e in lista):
        return  # contagem repetida
    if seen <= 0 and any(e[1] > 0 for e in lista):
        # lista vazia numa palavra que já trouxe anúncios: provável bloqueio silencioso da Meta.
        # Fica fora do rendimento e da poda; o próximo horário é o que a coleta já marcou.
        log.info("Palavra sensível '%s' (%s): coleta vazia fora da conta", kw.term, kw.country)
        return
    retestando = kw.auto_paused_at is not None
    if retestando and sensitive > 0:
        lista = []  # o reteste achou sensível: recomeça a conta
    lista.append([int(run_id), int(seen), int(sensitive)])
    lista = lista[-guardar:]
    historico[str(kw.id)] = lista
    linha.value = historico

    ultimas = lista[-HISTORY_MIN:]
    vistos = sum(e[1] for e in ultimas)
    kw.recent_yield = round(sum(e[2] for e in ultimas) / vistos, 4) if vistos else 0.0
    kw.ads_sensitive_total = (kw.ads_sensitive_total or 0) + int(sensitive)
    kw.zero_runs = 0 if sensitive > 0 else (kw.zero_runs or 0) + 1

    if kw.source not in MANAGED_SOURCES:
        session.flush()
        return  # manual: só os números; intervalo e poda são do usuário

    retry = timedelta(days=sensitive_int(cfg, "prune_retry_days", 1))
    if retestando:
        if sensitive > 0:
            kw.auto_paused_at = None
            log.info("Palavra sensível '%s' (%s) voltou do reteste", kw.term, kw.country)
        else:
            kw.auto_paused_at = agora
            kw.next_run_at = agora + retry
            session.flush()
            return
    n_poda = sensitive_int(cfg, "prune_after_runs", 1)
    minimo = sensitive_int(cfg, "prune_min_sensitive", 0)
    if len(lista) >= n_poda and sum(e[2] for e in lista[-n_poda:]) < minimo:
        kw.auto_paused_at = agora
        kw.next_run_at = agora + retry
        log.info(
            "Palavra sensível '%s' (%s) podada: menos de %s sensíveis em %s coletas",
            kw.term, kw.country, minimo, n_poda,
        )
        session.flush()
        return

    kw.interval_h = interval_for(cfg, yield_band(kw.recent_yield))
    base = _aware(started_at) if started_at is not None else agora
    kw.next_run_at = base + timedelta(hours=kw.interval_h)
    session.flush()


@register(TALLY_KIND)
def sensitive_keyword_tally(session: Session, payload: dict) -> None:
    kw = session.get(Keyword, int(payload["keyword_id"]))
    if kw is None:
        return
    criativos = {
        int(k): int(v) for k, v in (payload.get("creatives") or {}).items() if str(k).isdigit()
    }
    esperas = int(payload.get("waits") or 0)
    try:
        desde = datetime.fromisoformat(str(payload.get("enqueued_at")))
    except ValueError:
        desde = None
    if desde is not None and esperas < TALLY_MAX_WAITS and _classification_pending(session, desde):
        novo = dict(payload, waits=esperas + 1)
        queue.enqueue(
            session, QUEUE_OPS, TALLY_KIND, novo,
            dedupe_key=f"sens_tally:{payload.get('run_id')}:{esperas + 1}",
            priority=PRIORITY_SENSITIVE_TALLY,
            run_after=utcnow() + TALLY_RETRY,
        )
        session.commit()
        return
    sens = 0
    if criativos:
        sensiveis = set(
            session.execute(
                select(CreativeSensitive.creative_id).where(
                    CreativeSensitive.creative_id.in_(list(criativos)),
                    CreativeSensitive.status == "sensivel",
                )
            ).scalars()
        )
        sens = sum(n for cid, n in criativos.items() if cid in sensiveis)
    run = session.get(CollectRun, int(payload["run_id"])) if payload.get("run_id") else None
    apply_tally(
        session, kw, int(payload.get("run_id") or 0), int(payload.get("seen") or 0), sens,
        run.started_at if run is not None else None,
    )
    session.commit()
