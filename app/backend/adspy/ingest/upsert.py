"""Ingestão: do JSON bruto da coleta para o banco (plano-backend §7).

Tudo é idempotente (RF-108, aceite M1): rodar a mesma coleta duas vezes não duplica nada, porque
cada tabela tem chave única e a gravação usa `INSERT ... ON CONFLICT`.

Ordem de gravação por lote (um commit por lote de ~200 anúncios; os anúncios de um mesmo
criativo ficam no mesmo lote):
páginas -> páginas de destino e produtos (só criativo qualificado) -> criativos -> anúncios ->
foto do dia -> miniatura (`media_assets`) + tarefa `fetch_thumb` -> tarefa `classify_sensitive`
dos criativos novos (plano v5).

Nichos sensíveis (plano v5): criativo não qualificado que leva ao WhatsApp, a lugar nenhum ou ao
Messenger e cujo texto já dá nota de nicho ≥ `min_score` ganha `sens_tracked` (é acompanhado e
tem miniatura como os qualificados). `qualified` não muda.

Prova de pausa (`apply_pause_proof`) é chamada por `ingest/tasks.py`, só em coleta COMPLETA de
página. Fora daqui, de propósito: nota/selo (`scoring/`) e `enrich_landing`.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields
from datetime import date, datetime

from sqlalchemy import case, func, literal_column, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from adspy.collector.base import CollectResult
from adspy.collector.parse import AdRecord, group_active_ads, parse_ad
from adspy.ingest.destination import (
    DEFAULT_DOMAIN_RULES,
    classify_destination,
    is_qualified,
    registrable_domain,
)
from adspy.ingest.language import detect_language
from adspy.ingest.urlnorm import normalize_url, product_key
from adspy.jobs import queue
from adspy.jobs.scheduler import local_day, utcnow
from adspy.lexicon import tasks as sensitive
from adspy.markets import GLOBAL, normalize_country
from adspy.models import (
    Ad,
    CollectRun,
    Creative,
    CreativeSnapshot,
    DomainRule,
    LandingPage,
    MediaAsset,
    Page,
    Product,
)

log = logging.getLogger(__name__)

BATCH_SIZE = 200

# contrato combinado com o módulo de miniaturas (F1-08): não mudar
THUMB_QUEUE = "media"
THUMB_KIND = "fetch_thumb"
THUMB_PRIORITY = 20

# contrato com o enriquecimento (F3-01): uma `enrich_landing` por página de destino pendente
ENRICH_QUEUE = "enrich"
ENRICH_KIND = "enrich_landing"
ENRICH_PRIORITY = 50

_INSERIDO = literal_column("(xmax = 0)").label("inserted")  # True quando a linha acabou de nascer


@dataclass
class IngestStats:
    """Contadores de uma ingestão (`ads_*` alimentam `collect_runs` e a palavra-chave)."""

    ads_seen: int = 0  # anúncios recebidos do coletor
    ads_new: int = 0  # anúncios que ainda não existiam
    ads_qualified: int = 0  # anúncios cujo criativo é qualificado (site próprio, não DPA)
    ads_skipped: int = 0  # anúncios ilegíveis (sem id ou sem página)
    creatives_seen: int = 0
    creatives_new: int = 0
    creatives_qualified: int = 0
    pages_seen: int = 0
    pages_new: int = 0
    thumbs_enqueued: int = 0  # tarefas fetch_thumb criadas
    enrich_enqueued: int = 0  # tarefas enrich_landing criadas
    sens_tracked: int = 0  # criativos acompanhados por nicho sensível (não qualificados)
    sens_enqueued: int = 0  # tarefas classify_sensitive criadas

    def add(self, other: IngestStats) -> None:
        for f in fields(self):
            setattr(self, f.name, getattr(self, f.name) + getattr(other, f.name))


# --------------------------------------------------------------------------- auxiliares


def load_domain_rules(session: Session) -> dict[str, str]:
    """Regras de destino cadastradas (`domain_rules`); sem nenhuma, usa as regras iniciais."""
    regras = {d.domain: d.destination for d in session.execute(select(DomainRule)).scalars()}
    return regras or dict(DEFAULT_DOMAIN_RULES)


def _first(group: Sequence[AdRecord], attr: str):
    """Primeiro valor preenchido do campo entre os anúncios do grupo."""
    for r in group:
        v = getattr(r, attr)
        if v:
            return v
    return None


def _union_sql(table: str, col: str):
    """União sem repetição de duas listas de texto (valor atual + valor novo), em ordem."""
    return literal_column(
        f"ARRAY(SELECT DISTINCT u FROM unnest({table}.{col} || excluded.{col}) AS u ORDER BY u)"
    )


def _group_batches(
    groups: dict[str, list[AdRecord]], batch_size: int
) -> Iterable[dict[str, list[AdRecord]]]:
    """Divide os grupos em lotes de ~batch_size anúncios, sem separar os anúncios de um criativo."""
    lote: dict[str, list[AdRecord]] = {}
    n = 0
    for key, recs in groups.items():
        lote[key] = recs
        n += len(recs)
        if n >= batch_size:
            yield lote
            lote, n = {}, 0
    if lote:
        yield lote


# --------------------------------------------------------------------------- páginas


def _upsert_pages(
    session: Session, groups: dict[str, list[AdRecord]], country: str, now: datetime
) -> tuple[dict[str, int], int, dict[str, str | None]]:
    """Insere ou atualiza as páginas do lote.

    Devolve ({page_id da Meta: id interno}, novas, {page_id da Meta: país da página}).
    """
    por_pagina: dict[str, list[AdRecord]] = {}
    for recs in groups.values():
        for r in recs:
            por_pagina.setdefault(r.page_id, []).append(r)

    linhas = []
    for meta_id, recs in por_pagina.items():
        linhas.append(
            {
                "page_id": meta_id,
                "name": _first(recs, "page_name") or meta_id,
                "profile_uri": _first(recs, "page_profile_uri"),
                "like_count": next(
                    (r.page_like_count for r in recs if r.page_like_count is not None), None
                ),
                "categories": _first(recs, "page_categories") or None,
                "home_country": country or None,
                "first_seen_at": now,
                "updated_at": now,
            }
        )
    stmt = pg_insert(Page).values(linhas)
    exc = stmt.excluded
    stmt = stmt.on_conflict_do_update(
        index_elements=[Page.page_id],
        set_={
            # sem nome na coleta, o nome provisório (= page_id) não apaga o nome conhecido
            "name": case((exc.name == exc.page_id, Page.name), else_=exc.name),
            "profile_uri": func.coalesce(exc.profile_uri, Page.profile_uri),
            "like_count": func.coalesce(exc.like_count, Page.like_count),
            "categories": func.coalesce(exc.categories, Page.categories),
            "home_country": func.coalesce(Page.home_country, exc.home_country),
            "updated_at": now,
        },
    ).returning(Page.id, Page.page_id, _INSERIDO, Page.home_country)
    mapa: dict[str, int] = {}
    paises: dict[str, str | None] = {}
    novas = 0
    for pid, meta_id, inserido, pais in session.execute(stmt):
        mapa[meta_id] = pid
        paises[meta_id] = pais
        novas += 1 if inserido else 0
    return mapa, novas, paises


def _creative_countries(
    recs: Sequence[AdRecord], country: str, home_country: str | None
) -> list[str]:
    """Países do criativo: o país da coleta, mais os países de entrega que a Meta publica.

    Coleta sem país (`country=ALL`, página acompanhada): vale o país da página; sem ele, o
    marcador `GLOBAL`, que o filtro de país trata como "todos os mercados". Assim nenhum
    criativo fica com a lista vazia e some dos filtros.
    """
    paises = {normalize_country(p) for r in recs for p in (r.target_countries or [])}
    if country:
        paises.add(country)
    elif not paises:
        paises.add(normalize_country(home_country) or GLOBAL)
    return sorted(p for p in paises if p)


# --------------------------------------------------------------------------- destino e produto


def _upsert_landing_and_products(
    session: Session,
    qualificados: dict[str, AdRecord],
    country: str,
    now: datetime,
    countries_by_key: dict[str, list[str]] | None = None,
) -> tuple[dict[str, tuple[int, int]], int]:
    """Cria `landing_pages` e `products` dos criativos qualificados e enfileira `enrich_landing`
    para as páginas de destino ainda `pending`.

    `qualificados`: creative_key -> anúncio representante. Devolve
    ({creative_key: (landing_page_id, product_id)} (só quem tem URL utilizável), tarefas novas).

    Página de destino já lida (`final_url` preenchida) usa a chave do produto da URL final, para
    que uma nova coleta não desfaça o reapontamento feito por `enrich_landing`.
    """
    lps: dict[str, dict] = {}
    prods: dict[str, dict] = {}
    chaves: dict[str, tuple[str, str]] = {}  # creative_key -> (url_key, product_key provisória)
    for ckey, rec in qualificados.items():
        n = normalize_url(rec.link_url)
        if not n.host:
            continue
        pkey = product_key(rec.link_url)
        dominio = registrable_domain(n.host) or n.host
        lps.setdefault(
            n.url_key,
            {
                "url_key": n.url_key, "first_url": rec.link_url,
                "domain": dominio, "path_norm": n.path,
            },
        )
        chaves[ckey] = (n.url_key, pkey)
    if not lps:
        return {}, 0

    session.execute(
        pg_insert(LandingPage).values(list(lps.values())).on_conflict_do_nothing(
            index_elements=[LandingPage.url_key]
        )
    )
    lp_info = {
        uk: (lid, final_url, status)
        for uk, lid, final_url, status in session.execute(
            select(
                LandingPage.url_key, LandingPage.id, LandingPage.final_url, LandingPage.status
            ).where(LandingPage.url_key.in_(list(lps)))
        ).all()
    }
    lp_ids = {uk: info[0] for uk, info in lp_info.items()}

    # chave definitiva (URL final) quando a página de destino já foi lida
    por_criativo: dict[str, tuple[str, str]] = {}
    for ckey, (uk, pkey) in chaves.items():
        final_url = lp_info[uk][1]
        if final_url:
            pkey = product_key(final_url)
            host = normalize_url(final_url).host
            dominio = registrable_domain(host) or host or lps[uk]["domain"]
        else:
            dominio = lps[uk]["domain"]
        por_criativo[ckey] = (uk, pkey)
        paises = (countries_by_key or {}).get(ckey) or ([country] if country else [])
        linha = prods.setdefault(
            pkey, {"product_key": pkey, "domain": dominio, "countries": []}
        )
        linha["countries"] = sorted(set(linha["countries"]) | set(paises))

    linhas = []
    for pkey, dados in prods.items():
        # a página de destino do produto é a de mesma chave, ou a primeira vista com essa chave
        url_key = pkey if pkey in lp_ids else next(
            uk for (uk, pk) in por_criativo.values() if pk == pkey
        )
        linhas.append(
            {**dados, "landing_page_id": lp_ids[url_key], "first_seen_at": now, "updated_at": now}
        )
    stmt = pg_insert(Product).values(linhas)
    exc = stmt.excluded
    stmt = stmt.on_conflict_do_update(
        index_elements=[Product.product_key],
        set_={
            "countries": _union_sql("products", "countries"),
            "landing_page_id": func.coalesce(Product.landing_page_id, exc.landing_page_id),
            "updated_at": now,
        },
    ).returning(Product.product_key, Product.id)
    prod_ids = dict(session.execute(stmt).all())

    # leitura da página de venda: só das que ainda não foram lidas (pending)
    novas = 0
    for lid, _final, status in lp_info.values():
        if status != "pending":
            continue
        job = queue.enqueue(
            session, ENRICH_QUEUE, ENRICH_KIND, {"landing_page_id": lid},
            dedupe_key=f"{ENRICH_KIND}:{lid}", priority=ENRICH_PRIORITY,
        )
        novas += 1 if job is not None else 0

    return {
        ckey: (lp_ids[uk], prod_ids[pk]) for ckey, (uk, pk) in por_criativo.items()
    }, novas


# --------------------------------------------------------------------------- lote


def _ingest_batch(
    session: Session,
    groups: dict[str, list[AdRecord]],
    active_map: dict[str, int],
    *,
    country: str,
    now: datetime,
    day: date,
    rules: dict[str, str],
    sens: tuple | None = None,
) -> IngestStats:
    stats = IngestStats()
    lexico, cfg_sens, cfg_coleta = sens or sensitive.tracking_context(session)

    # 1. páginas
    page_ids, stats.pages_new, page_homes = _upsert_pages(session, groups, country, now)
    stats.pages_seen = len(page_ids)

    # classificação por criativo
    info: dict[str, dict] = {}
    for ckey, recs in groups.items():
        rep = next((r for r in recs if r.link_url), recs[0])
        destino = classify_destination(rep.link_url, rules)
        qualificado = is_qualified(destino, rep.display_format)
        textos = (
            _first(recs, "body_text"), _first(recs, "title"), _first(recs, "link_description")
        )
        idioma = detect_language(*textos)
        # nicho sensível fora da regra geral (WhatsApp, sem link, Messenger): só o texto do anúncio
        acompanha = sensitive.track_candidate(
            destino, rep.link_url, rep.display_format, qualificado, cfg_coleta
        ) and sensitive.ad_text_score(*textos, lexico, cfg_sens, lang=idioma) >= float(
            cfg_sens["min_score"]
        )
        info[ckey] = {
            "rep": rep,
            "destination": destino,
            "qualified": qualificado,
            "sens_tracked": acompanha,
            "language": idioma,
            "countries": _creative_countries(recs, country, page_homes.get(rep.page_id)),
        }

    # 2. páginas de destino e produtos (só criativos qualificados)
    qualificados = {k: v["rep"] for k, v in info.items() if v["qualified"]}
    funil, stats.enrich_enqueued = _upsert_landing_and_products(
        session, qualificados, country, now,
        countries_by_key={k: v["countries"] for k, v in info.items()},
    )

    # 3. criativos
    linhas = []
    for ckey, recs in groups.items():
        rep, dados = info[ckey]["rep"], info[ckey]
        lp_id, prod_id = funil.get(ckey, (None, None))
        plataformas = sorted({p for r in recs for p in r.publisher_platform})
        inicio = min((r.start_date for r in recs if r.start_date), default=None)
        ativos = active_map[ckey]
        linhas.append(
            {
                "creative_key": ckey,
                "page_id": page_ids[rep.page_id],
                "product_id": prod_id,
                "landing_page_id": lp_id,
                "display_format": rep.display_format,
                "body_text": _first(recs, "body_text"),
                "title": _first(recs, "title"),
                "link_description": _first(recs, "link_description"),
                "caption": _first(recs, "caption"),
                "cta_text": _first(recs, "cta_text"),
                "link_url": rep.link_url,
                "destination": dados["destination"],
                "qualified": dados["qualified"],
                "sens_tracked": dados["sens_tracked"],
                "countries": dados["countries"],
                "language": dados["language"],
                "platforms": plataformas,
                "start_date": inicio,
                "is_active": True,
                "inactive_since": None,
                "first_seen_at": now,
                "last_seen_at": now,
                "active_ads": ativos,
                "peak_active_ads": ativos,
            }
        )
    stmt = pg_insert(Creative).values(linhas)
    exc = stmt.excluded
    stmt = stmt.on_conflict_do_update(
        index_elements=[Creative.creative_key],
        set_={
            "display_format": exc.display_format,
            "body_text": func.coalesce(exc.body_text, Creative.body_text),
            "title": func.coalesce(exc.title, Creative.title),
            "link_description": func.coalesce(exc.link_description, Creative.link_description),
            "caption": func.coalesce(exc.caption, Creative.caption),
            "cta_text": func.coalesce(exc.cta_text, Creative.cta_text),
            "link_url": exc.link_url,
            "destination": exc.destination,
            "qualified": exc.qualified,
            # acompanhado uma vez, acompanhado sempre (a nota pode cair com outro texto)
            "sens_tracked": or_(Creative.sens_tracked, exc.sens_tracked),
            "product_id": exc.product_id,
            "landing_page_id": exc.landing_page_id,
            "countries": _union_sql("creatives", "countries"),
            "language": func.coalesce(exc.language, Creative.language),
            "platforms": _union_sql("creatives", "platforms"),
            "start_date": func.least(Creative.start_date, exc.start_date),  # LEAST ignora NULL
            "is_active": True,
            "inactive_since": None,
            "last_seen_at": exc.last_seen_at,
            "active_ads": exc.active_ads,
            "peak_active_ads": func.greatest(Creative.peak_active_ads, exc.active_ads),
        },
    ).returning(Creative.creative_key, Creative.id, _INSERIDO)
    criativo_ids: dict[str, int] = {}
    novos: list[int] = []
    for ckey, cid, inserido in session.execute(stmt):
        criativo_ids[ckey] = cid
        if inserido:
            novos.append(cid)
    stats.creatives_new = len(novos)
    stats.creatives_seen = len(criativo_ids)
    stats.creatives_qualified = sum(1 for k in criativo_ids if info[k]["qualified"])
    stats.sens_tracked = sum(1 for k in criativo_ids if info[k]["sens_tracked"])

    # 4. anúncios (dedupe por ad_archive_id: o último vence)
    ads: dict[str, dict] = {}
    for ckey, recs in groups.items():
        for r in recs:
            ads[r.ad_archive_id] = {
                "ad_archive_id": r.ad_archive_id,
                "creative_id": criativo_ids[ckey],
                "page_id": page_ids[r.page_id],
                "start_date": r.start_date,
                "end_date": r.end_date,
                "is_active": r.is_active,
                "first_seen_at": now,
                "last_seen_at": now,
                "raw": r.raw,
                "impressions_text": r.impressions_text,
                "impressions_index": r.impressions_index,
                "total_active_time_s": r.total_active_time_s,
                "reach_estimate_text": r.reach_estimate_text,
                "target_countries": r.target_countries,
                "eu_reach": r.eu_reach,
            }
        if info[ckey]["qualified"]:
            stats.ads_qualified += len(recs)
    stmt = pg_insert(Ad).values(list(ads.values()))
    exc = stmt.excluded
    stmt = stmt.on_conflict_do_update(
        index_elements=[Ad.ad_archive_id],
        set_={
            "creative_id": exc.creative_id,
            "page_id": exc.page_id,
            "start_date": exc.start_date,
            "end_date": exc.end_date,
            "is_active": exc.is_active,
            "last_seen_at": exc.last_seen_at,
            "raw": exc.raw,
            # a Meta nem sempre repete estes dados: o que já foi lido não é apagado
            "impressions_text": func.coalesce(exc.impressions_text, Ad.impressions_text),
            "impressions_index": func.coalesce(exc.impressions_index, Ad.impressions_index),
            "total_active_time_s": func.coalesce(
                exc.total_active_time_s, Ad.total_active_time_s
            ),
            "reach_estimate_text": func.coalesce(
                exc.reach_estimate_text, Ad.reach_estimate_text
            ),
            "target_countries": func.coalesce(exc.target_countries, Ad.target_countries),
            "eu_reach": func.coalesce(exc.eu_reach, Ad.eu_reach),
        },
    ).returning(Ad.ad_archive_id, _INSERIDO)
    stats.ads_new = sum(1 for _, inserido in session.execute(stmt) if inserido)
    _refresh_impressions(session, list(criativo_ids.values()))

    # 5. foto do dia (uma linha por criativo e dia; a última observação do dia vence)
    stmt = pg_insert(CreativeSnapshot).values(
        [
            {"creative_id": cid, "day": day, "is_active": True, "active_ads": active_map[ckey]}
            for ckey, cid in criativo_ids.items()
        ]
    )
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=[CreativeSnapshot.creative_id, CreativeSnapshot.day],
            set_={"is_active": True, "active_ads": stmt.excluded.active_ads},
        )
    )

    # 6. miniatura dos qualificados e dos acompanhados por nicho sensível + tarefa fetch_thumb
    stats.thumbs_enqueued = _upsert_thumbs(session, groups, info, criativo_ids)

    # 7. nicho sensível dos criativos novos (a mesma tarefa soma o uso dos termos)
    stats.sens_enqueued = sensitive.enqueue_classify_sensitive(session, novos, count_hits=True)
    return stats


def _refresh_impressions(session: Session, creative_ids: list[int]) -> None:
    """Copia para o criativo a maior faixa de impressões entre os anúncios dele.

    Só mexe em criativo que tem pelo menos um anúncio com a faixa publicada; os demais ficam
    com None ("sem dado").
    """
    if not creative_ids:
        return
    melhor = (
        select(Ad.creative_id, Ad.impressions_index, Ad.impressions_text)
        .where(Ad.creative_id.in_(creative_ids), Ad.impressions_index.is_not(None))
        .distinct(Ad.creative_id)
        .order_by(Ad.creative_id, Ad.impressions_index.desc(), Ad.id)
        .subquery()
    )
    session.execute(
        update(Creative)
        .where(Creative.id == melhor.c.creative_id)
        .values(
            impressions_index=melhor.c.impressions_index,
            impressions_text=melhor.c.impressions_text,
        )
    )


def _upsert_thumbs(
    session: Session,
    groups: dict[str, list[AdRecord]],
    info: dict[str, dict],
    criativo_ids: dict[str, int],
) -> int:
    linhas = []
    for ckey, recs in groups.items():
        if not (info[ckey]["qualified"] or info[ckey]["sens_tracked"]):
            continue
        url = _first(recs, "thumb_url")
        if url:
            linhas.append(
                {
                    "creative_id": criativo_ids[ckey],
                    "kind": "thumb",
                    "position": 0,
                    "source_url": url,
                    "status": "pending",
                }
            )
    if not linhas:
        return 0
    stmt = pg_insert(MediaAsset).values(linhas)
    stmt = stmt.on_conflict_do_update(
        index_elements=[MediaAsset.creative_id, MediaAsset.kind, MediaAsset.position],
        set_={
            # o link da Meta muda a cada coleta; link expirado ganha nova chance
            "source_url": stmt.excluded.source_url,
            "status": case((MediaAsset.status == "expired", "pending"), else_=MediaAsset.status),
        },
    ).returning(MediaAsset.id, MediaAsset.status)
    n = 0
    for asset_id, status in session.execute(stmt).all():
        if status != "pending":
            continue  # já baixada (ok) ou falha definitiva (failed): não repete
        job = queue.enqueue(
            session, THUMB_QUEUE, THUMB_KIND, {"media_asset_id": asset_id},
            dedupe_key=f"fetch_thumb:{asset_id}", priority=THUMB_PRIORITY,
        )
        n += 1 if job is not None else 0
    return n


# --------------------------------------------------------------------------- interface pública


def ingest_records(
    session: Session,
    records: Sequence[AdRecord],
    *,
    country: str,
    now: datetime | None = None,
    batch_size: int = BATCH_SIZE,
    commit: bool = True,
) -> IngestStats:
    """Grava anúncios já lidos (`AdRecord`). Um commit por lote (desligue com `commit=False`)."""
    agora = now or utcnow()
    dia = local_day(agora)
    country = normalize_country(country)
    if country == "ALL":  # página acompanhada em todos os países: o país vem da página
        country = ""
    stats = IngestStats(ads_seen=len(records))

    validos = [r for r in records if r.ad_archive_id and r.page_id]
    stats.ads_skipped = len(records) - len(validos)
    if stats.ads_skipped:
        log.warning("%s anúncio(s) ignorado(s) por falta de id ou de página", stats.ads_skipped)
    if not validos:
        return stats

    active_map = group_active_ads(validos)
    groups: dict[str, list[AdRecord]] = {}
    for r in validos:
        groups.setdefault(r.creative_key, []).append(r)
    rules = load_domain_rules(session)
    sens = sensitive.tracking_context(session)

    for lote in _group_batches(groups, batch_size):
        parcial = _ingest_batch(
            session, lote, active_map, country=country, now=agora, day=dia, rules=rules,
            sens=sens,
        )
        # contadores de anúncios já foram contados por lote; os de "visto" vêm de `records`
        parcial.ads_seen = 0
        stats.add(parcial)
        if commit:
            session.commit()
        else:
            session.flush()
    return stats


def ingest_ads(
    session: Session,
    raws: Iterable[dict],
    *,
    country: str,
    now: datetime | None = None,
    batch_size: int = BATCH_SIZE,
    commit: bool = True,
) -> IngestStats:
    """Lê o JSON bruto (`parse_ad`) e grava. Anúncio que não puder ser lido é pulado."""
    records: list[AdRecord] = []
    ilegiveis = 0
    for raw in raws:
        try:
            records.append(parse_ad(raw))
        except Exception as exc:  # um anúncio ruim não derruba a coleta
            ilegiveis += 1
            log.warning("Anúncio ilegível ignorado: %s", exc)
    stats = ingest_records(
        session, records, country=country, now=now, batch_size=batch_size, commit=commit
    )
    stats.ads_seen += ilegiveis
    stats.ads_skipped += ilegiveis
    return stats


def ingest_run(
    session: Session,
    run: CollectRun,
    result: CollectResult,
    *,
    now: datetime | None = None,
    batch_size: int = BATCH_SIZE,
) -> IngestStats:
    """Grava os anúncios de uma execução e preenche os contadores de `collect_runs`.

    Não define `status`, `complete`, `error` nem `finished_at`: isso é do chamador.
    """
    stats = ingest_ads(session, result.ads, country=run.country, now=now, batch_size=batch_size)
    run.ads_seen = stats.ads_seen
    run.ads_new = stats.ads_new
    run.ads_qualified = stats.ads_qualified
    session.flush()
    return stats


# --------------------------------------------------------------------------- prova de pausa

PAUSE_MIN_KNOWN_ACTIVE = 4  # abaixo disso a trava dos 50% não vale (amostra pequena demais)
PAUSE_MIN_SEEN_RATIO = 0.5
_KEY_CHUNK = 1000


def seen_creative_keys(raws: Iterable[dict]) -> set[str]:
    """`creative_key` dos anúncios lidos (mesmo filtro da ingestão: precisa de id e de página)."""
    chaves: set[str] = set()
    for raw in raws:
        try:
            r = parse_ad(raw)
        except Exception:
            continue
        if r.ad_archive_id and r.page_id:
            chaves.add(r.creative_key)
    return chaves


def creative_ids_for_keys(session: Session, keys: Iterable[str]) -> list[int]:
    """Ids internos dos criativos com essas chaves (os que a coleta tocou)."""
    lista = sorted(set(keys))
    ids: list[int] = []
    for i in range(0, len(lista), _KEY_CHUNK):
        ids.extend(
            session.execute(
                select(Creative.id).where(Creative.creative_key.in_(lista[i : i + _KEY_CHUNK]))
            ).scalars()
        )
    return sorted(ids)


def apply_pause_proof(
    session: Session,
    page: Page,
    seen_creative_keys: set[str],
    run: CollectRun,
    now: datetime | None = None,
) -> int:
    """Pausa os criativos ativos da página que não apareceram numa coleta COMPLETA (§7.5).

    Chamar só quando `run.kind == "page"` e a coleta foi completa, sem bloqueio nem erro; coleta
    por palavra-chave e coleta incompleta nunca pausam (RF-205). Devolve quantos foram pausados.

    O que a pausa faz: `creatives.is_active = false`, `inactive_since = hoje`, `ads.is_active =
    false`, selo `campeao` vira `ex_campeao` e o snapshot do dia vira (`is_active = false`,
    `active_ads = 0`). `creatives.active_ads` guarda a última contagem conhecida.

    Trava de segurança (evita apagão falso por falha de carregamento): não pausa nada, e marca a
    execução como `partial` (`complete = false`, aviso em `run.error`), quando
    - a coleta completa não trouxe nenhum criativo da página (há ativos conhecidos), ou
    - a página tinha 4 ou mais criativos ativos e menos de 50% deles apareceu.
    Nesses casos `pages.last_complete_collect_at` não muda e a página volta na próxima coleta.
    Coleta completa e válida atualiza `pages.last_complete_collect_at`.
    """
    agora = now or utcnow()
    hoje = local_day(agora)
    ativos = dict(
        session.execute(
            select(Creative.creative_key, Creative.id).where(
                Creative.page_id == page.id, Creative.is_active.is_(True)
            )
        ).all()
    )
    conhecidos = len(ativos)
    vistos = sum(1 for k in ativos if k in seen_creative_keys)
    sumiram = {k: cid for k, cid in ativos.items() if k not in seen_creative_keys}

    motivo: str | None = None
    if conhecidos and vistos == 0:
        motivo = (
            f"A coleta completa não trouxe nenhum dos {conhecidos} criativo(s) ativo(s) "
            "conhecidos da página. Nada foi pausado; confira na próxima coleta."
        )
    elif conhecidos >= PAUSE_MIN_KNOWN_ACTIVE and vistos / conhecidos < PAUSE_MIN_SEEN_RATIO:
        motivo = (
            f"A coleta completa trouxe só {vistos} dos {conhecidos} criativos ativos "
            "conhecidos da página (menos de 50%). Nada foi pausado; confira na próxima coleta."
        )
    if motivo is not None:
        run.status = "partial"
        run.complete = False
        run.error = f"{run.error} {motivo}" if run.error else motivo
        log.warning("Prova de pausa travada na página %s: %s", page.page_id, motivo)
        return 0

    page.last_complete_collect_at = agora
    if not sumiram:
        return 0
    ids = list(sumiram.values())
    session.execute(
        update(Creative)
        .where(Creative.id.in_(ids))
        .values(
            is_active=False,
            inactive_since=hoje,
            badge=case((Creative.badge == "campeao", "ex_campeao"), else_=Creative.badge),
            peak_badge=case((Creative.badge == "campeao", "campeao"), else_=Creative.peak_badge),
        )
    )
    session.execute(
        update(Ad).where(Ad.creative_id.in_(ids), Ad.is_active.is_(True)).values(is_active=False)
    )
    stmt = pg_insert(CreativeSnapshot).values(
        [{"creative_id": cid, "day": hoje, "is_active": False, "active_ads": 0} for cid in ids]
    )
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=[CreativeSnapshot.creative_id, CreativeSnapshot.day],
            set_={"is_active": False, "active_ads": 0},
        )
    )
    session.flush()
    log.info("Prova de pausa: %s criativo(s) da página %s pausado(s)", len(ids), page.page_id)
    return len(ids)
