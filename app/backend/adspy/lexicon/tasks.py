"""Tarefa `classify_sensitive` (fila `compute`, plano v5 N1).

Payload (contrato A do plano v5):
- `{"creative_ids": [...]}`: classifica esses criativos (a ingestão manda também
  `"count_hits": true`, para somar o uso dos termos só uma vez por criativo novo);
- `{"reclassify": true, "after_id": int}`: reclassifica tudo em lotes de 2.000 por id; cada lote
  enfileira o próximo. Leva `"version"` com a versão do léxico; se ela mudar no meio, a corrente
  velha para (a checagem de versão abre outra do zero).

Disparos: ingestão em lote (criativos novos), fim de `enrich_landing` (criativos da página de
venda), OCR e IA (N3) e mudança de `lexicon_version` (checada no começo de cada execução).

Por criativo:
- monta os campos (`ad` = texto + título, `link_description`, `page_name`, `page_category`,
  `ocr` = `creative_sensitive.ocr_text`, `landing` = título + trecho da página de venda,
  `domain` = domínio e caminho do link) e chama `classify_sensitive`, `detect_funnel` e
  `risk_flags`;
- grava `creative_sensitive` quando algum nicho tem nota ≥ `ocr_band[0]` (0,2). Abaixo disso a
  linha da regra é apagada (a que já tem OCR fica, com status `fora`, para o OCR não se repetir);
- precedência (contrato B): linha `manual` nunca tem nichos, status e notas mudados pela regra
  (só as outras dimensões); linha `ia` mantém o resultado da IA, salvo quando a regra sozinha dá
  `sensivel` (aí a regra assume e `method` volta a `regra`). Em todos os casos o item da IA em
  `matched` (`field="ia"`) e as bandeiras dele ficam;
- enfileira `ocr_thumb` (fila `media`) quando o OCR está ligado, a nota fica na faixa
  `ocr_band` ou o anúncio não tem texto, há miniatura e o OCR ainda não rodou; e
  `ai_classify_sensitive` (fila `analyze`) quando a IA está ligada e o status ficou `duvidoso`.

Depois de cada lote: `landing_pages.funnel_type/funnel_signals/sens_niches` (nicho só pelo texto
da página), `pages.sens_ads` (criativos `sensivel` e qualificados ou acompanhados) e
`pages.sens_niches`, `products.sens_niches/sens_primary` (maioria dos criativos sensíveis),
`lexicon_terms.hits_7d/last_hit_at` e a bola de neve sensível
(`adspy.enrich.snowball.promote_sensitive_pages`, do N2). Um commit por lote de 500.
"""

from __future__ import annotations

import hashlib
import logging
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import case, delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from adspy.jobs import queue
from adspy.jobs.handlers import register
from adspy.jobs.scheduler import get_setting, set_setting, utcnow
from adspy.lexicon.classify import (
    DUVIDOSO,
    FORA,
    SENSIVEL,
    SensitiveResult,
    classify_sensitive,
    merged_cfg,
    status_for,
    term_hit_counts,
)
from adspy.lexicon.funnel import detect_funnel
from adspy.lexicon.match import Lexicon
from adspy.lexicon.normalize import normalize_plain
from adspy.lexicon.risk import risk_flags
from adspy.lexicon.store import get_version, load_lexicon
from adspy.models import (
    Creative,
    CreativeSensitive,
    LandingPage,
    LexiconTerm,
    MediaAsset,
    Page,
    Product,
)
from adspy.seeds.data import SETTINGS_DEFAULTS_STATIC

log = logging.getLogger(__name__)

QUEUE_COMPUTE = "compute"
CLASSIFY_KIND = "classify_sensitive"
CLASSIFY_PRIORITY = 25  # depois de classify_categories (20), antes de score_opportunities (30)
RECLASSIFY_PRIORITY = 80  # a reclassificação completa não atrasa o resto
RECLASSIFY_BATCH = 2000
BATCH_SIZE = 500
# contrato A com o N3
QUEUE_MEDIA = "media"
OCR_KIND = "ocr_thumb"
OCR_PRIORITY = 60
QUEUE_ANALYZE = "analyze"
AI_KIND = "ai_classify_sensitive"
AI_PRIORITY = 70
# versão do léxico com que a última reclassificação completa foi aberta (interno, sem tela)
VERSION_DONE_KEY = "sensitive_reclassified_version"

MANUAL = "manual"
IA = "ia"
RULE = "regra"
# bandeiras que só vêm da IA ou do usuário (a regra mantém)
KEEP_FLAGS = frozenset({"deepfake_suspeito"})
# colunas que a regra não mexe em linha manual (nem em linha da IA que ela não supera)
NICHE_COLUMNS = ("niches", "subniches", "primary_niche", "primary_subniche", "score", "scores",
                 "status")
# hosts de mensagem/formulário da Meta: link "social" que acompanha como WhatsApp
MESSAGE_HOSTS = ("m.me", "messenger.com", "fb.me")
LEAD_FORM_HOSTS = ("fb.me",)
TRACK_DESTINATIONS = frozenset({"whatsapp", "sem_link"})
_TLD_PARTS = frozenset({
    "com", "br", "net", "org", "shop", "store", "online", "site", "co", "io", "app", "info",
    "xyz", "us", "mx", "ar", "cl", "pe", "es", "pt", "it", "fr", "de", "uk", "ca", "au", "top",
    "life", "health", "club", "vip", "link", "website", "space", "fun", "pro", "biz", "page",
})


def _setting(session: Session, key: str) -> Any:
    valor = get_setting(session, key)
    return valor if valor is not None else SETTINGS_DEFAULTS_STATIC.get(key)


def classify_config(session: Session) -> dict[str, Any]:
    """`settings.sensitive_classify` com os padrões no que faltar."""
    return merged_cfg(_setting(session, "sensitive_classify"))


# ------------------------------------------------------------------ campos


def _host_path(url: str | None) -> tuple[str, str]:
    if not url:
        return "", ""
    texto = str(url).strip()
    if "://" not in texto:
        texto = "https://" + texto.lstrip("/")
    try:
        partes = urlsplit(texto)
    except ValueError:
        return "", ""
    host = (partes.hostname or "").lower()
    return (host[4:] if host.startswith("www.") else host), (partes.path or "")


def domain_text(host: str | None, path: str | None = None, caption: str | None = None) -> str:
    """Domínio sem a terminação + caminho, com `.-_/` virando espaço ("emagrecer-ja.com.br/kit"
    -> "emagrecer ja kit")."""
    partes = [p for p in (host or "").lower().split(".") if p and p not in _TLD_PARTS]
    if partes and partes[0] == "www":
        partes = partes[1:]
    texto = " ".join([*partes, path or "", caption or ""])
    for sep in ".-_/":
        texto = texto.replace(sep, " ")
    return " ".join(texto.split())


def _join(*partes: str | None) -> str | None:
    texto = "\n".join(p.strip() for p in partes if p and p.strip())
    return texto or None


def landing_dict(lp: LandingPage | None, link_url: str | None = None) -> dict[str, Any] | None:
    """As colunas da página de venda que o funil e as bandeiras leem (só o link sem página)."""
    if lp is None:
        return {"url": link_url} if link_url else None
    return {
        "url": link_url,
        "first_url": lp.first_url,
        "final_url": lp.final_url,
        "domain": lp.domain,
        "path_norm": lp.path_norm,
        "title": lp.title,
        "checkout": lp.checkout,
        "info_platform": lp.info_platform,
        "vsl_player": lp.vsl_player,
        "store_platform": lp.store_platform,
        "text_excerpt": lp.text_excerpt,
        "cloaker_suspect": lp.cloaker_suspect,
        "sens_niches": list(lp.sens_niches or []),
    }


def creative_fields(
    c: Any,
    page_name: str | None,
    page_categories: Sequence[str] | None,
    lp: LandingPage | None,
    ocr_text: str | None,
) -> dict[str, str | None]:
    """Os campos de `classify_sensitive` de um criativo."""
    if lp is not None:
        dominio = domain_text(lp.domain, lp.path_norm, c.caption)
    else:
        host, caminho = _host_path(c.link_url)
        dominio = domain_text(host, caminho, c.caption)
    return {
        "ad": _join(c.body_text, c.title),
        "link_description": c.link_description,
        "page_name": page_name,
        "page_category": ", ".join(page_categories) if page_categories else None,
        "ocr": ocr_text,
        "landing": _join(lp.title, lp.text_excerpt) if lp is not None else None,
        "domain": dominio or None,
    }


def funnel_destination(destination: str | None, link_url: str | None) -> str | None:
    """Destino para o funil: link social de formulário da Meta vira `lead_form`."""
    if destination == "social":
        host, _ = _host_path(link_url)
        if host in LEAD_FORM_HOSTS:
            return "lead_form"
    return destination


def _text_norm(fields: Mapping[str, str | None]) -> str:
    return normalize_plain(_join(fields.get("ad"), fields.get("link_description"),
                                 fields.get("ocr")) or "")


# ------------------------------------------------------------------ rastreio na ingestão


def ad_text_score(
    body_text: str | None,
    title: str | None,
    link_description: str | None,
    lexicon: Lexicon,
    cfg: Mapping[str, Any],
    *,
    lang: str | None = None,
) -> float:
    """Melhor nota de nicho só com o texto do anúncio (usada na ingestão)."""
    campos = {"ad": _join(body_text, title), "link_description": link_description}
    return classify_sensitive(campos, lexicon, cfg, lang=lang).score


def tracking_context(session: Session) -> tuple[Lexicon, dict[str, Any], dict[str, Any]]:
    """(léxico, `sensitive_classify`, `sensitive_collect`) para a ingestão: lido uma vez por
    coleta, não por anúncio."""
    coleta = _setting(session, "sensitive_collect")
    return load_lexicon(session), classify_config(session), dict(coleta or {})


def track_candidate(
    destination: str | None,
    link_url: str | None,
    display_format: str | None,
    qualified: bool,
    collect_cfg: Mapping[str, Any] | None,
) -> bool:
    """Pode virar `sens_tracked`? Anúncio que a regra geral não qualifica e que leva ao
    WhatsApp, a lugar nenhum ou ao Messenger, com `sensitive_collect.track_whatsapp` ligado.
    Só depois disso vale casar o texto (a ingestão passa por milhares de anúncios)."""
    if qualified or not (collect_cfg or {}).get("track_whatsapp", True):
        return False
    if (display_format or "").upper() == "DPA":
        return False
    if destination in TRACK_DESTINATIONS:
        return True
    if destination == "social":
        host, _ = _host_path(link_url)
        return host in MESSAGE_HOSTS
    return False


def tracks_sensitive(
    destination: str | None,
    link_url: str | None,
    display_format: str | None,
    qualified: bool,
    score: float,
    cfg: Mapping[str, Any],
    collect_cfg: Mapping[str, Any] | None,
) -> bool:
    """`creatives.sens_tracked`: candidato (`track_candidate`) com nota de nicho ≥ `min_score`
    só pelo texto do anúncio."""
    return score >= float(cfg["min_score"]) and track_candidate(
        destination, link_url, display_format, qualified, collect_cfg
    )


# ------------------------------------------------------------------ enfileiramento


def _digest(ids: Sequence[int]) -> str:
    return hashlib.sha1(",".join(map(str, ids)).encode()).hexdigest()[:16]


def enqueue_classify_sensitive(
    session: Session, creative_ids: Iterable[int], *, count_hits: bool = False
) -> int:
    """Enfileira `classify_sensitive` em blocos de 2.000 (dedupe pelos ids). Devolve quantas
    tarefas novas. Não faz commit."""
    ids = sorted({int(i) for i in creative_ids or []})
    n = 0
    for i in range(0, len(ids), RECLASSIFY_BATCH):
        bloco = ids[i : i + RECLASSIFY_BATCH]
        payload: dict[str, Any] = {"creative_ids": bloco}
        if count_hits:
            payload["count_hits"] = True
        job = queue.enqueue(
            session, QUEUE_COMPUTE, CLASSIFY_KIND, payload,
            dedupe_key=f"{CLASSIFY_KIND}:ids:{_digest(bloco)}", priority=CLASSIFY_PRIORITY,
        )
        n += 1 if job is not None else 0
    return n


def enqueue_reclassify(session: Session, after_id: int = 0, version: int | None = None):
    """Enfileira um elo da reclassificação completa (próximos 2.000 ids depois de `after_id`)."""
    payload: dict[str, Any] = {"reclassify": True, "after_id": int(after_id)}
    if version is not None:
        payload["version"] = int(version)
    return queue.enqueue(
        session, QUEUE_COMPUTE, CLASSIFY_KIND, payload,
        dedupe_key=f"{CLASSIFY_KIND}:all:{version if version is not None else 'x'}:{after_id}",
        priority=RECLASSIFY_PRIORITY,
    )


def enqueue_for_landing(session: Session, landing_id: int) -> int:
    """Criativos de uma página de venda recém-lida (fim de `enrich_landing`)."""
    ids = session.execute(
        select(Creative.id).where(Creative.landing_page_id == int(landing_id))
    ).scalars().all()
    return enqueue_classify_sensitive(session, ids)


def check_version(session: Session, payload: Mapping[str, Any] | None = None) -> bool:
    """Abre a reclassificação completa quando o léxico mudou. Devolve se abriu."""
    versao = get_version(session)
    feito = get_setting(session, VERSION_DONE_KEY)
    if feito == versao:
        return False
    set_setting(session, VERSION_DONE_KEY, versao)
    payload = payload or {}
    if payload.get("reclassify") and int(payload.get("after_id") or 0) == 0:
        return False  # este pedido já é a reclassificação completa
    enqueue_reclassify(session, 0, versao)
    log.info("classify_sensitive: léxico na versão %s, reclassificação completa aberta", versao)
    return True


# ------------------------------------------------------------------ classificação


def _overlay(res: SensitiveResult, linha: CreativeSensitive) -> None:
    """Põe no resultado os nichos e notas da linha (manual ou IA que a regra não supera)."""
    res.niches = list(linha.niches or [])
    res.subniches = list(linha.subniches or [])
    res.primary_niche = linha.primary_niche
    res.primary_subniche = linha.primary_subniche
    res.score = float(linha.score or 0)
    res.scores = dict(linha.scores or {})
    res.status = linha.status


def _ia_items(linha: CreativeSensitive | None) -> list[dict[str, Any]]:
    """Itens que a IA pôs em `matched` (`field="ia"`, com `flags`)."""
    if linha is None:
        return []
    return [m for m in linha.matched or [] if isinstance(m, dict) and m.get("field") == "ia"]


def _valores(res: SensitiveResult, funil: str, risco: Mapping[str, Any]) -> dict[str, Any]:
    return {
        **res.row(),
        "funnel_type": funil,
        "risk_flags": list(risco["flags"]),
        "reg_risk": risco["reg_risk"],
        "do_not_model": bool(risco["do_not_model"]),
    }


def _landing_results(
    session: Session, landings: Mapping[int, LandingPage], lexicon: Lexicon, cfg: Mapping[str, Any]
) -> int:
    """Nicho (só pelo texto da página) e funil de cada página de venda. Devolve quantas mudaram."""
    n = 0
    for lp in landings.values():
        campos = {
            "landing": _join(lp.title, lp.text_excerpt),
            "domain": domain_text(lp.domain, lp.path_norm) or None,
        }
        res = classify_sensitive(campos, lexicon, cfg)
        nichos = list(res.niches) if res.status == SENSIVEL else []
        funil, sinais = detect_funnel(None, landing_dict(lp), None, lexicon, hits=res.hits)
        if (
            lp.funnel_type != funil
            or (lp.funnel_signals or {}) != sinais
            or list(lp.sens_niches or []) != nichos
        ):
            lp.funnel_type, lp.funnel_signals, lp.sens_niches = funil, sinais, nichos
            n += 1
    return n


def _has_thumbs(session: Session, ids: Sequence[int]) -> set[int]:
    if not ids:
        return set()
    return set(
        session.execute(
            select(MediaAsset.creative_id).where(
                MediaAsset.creative_id.in_(list(ids)),
                MediaAsset.kind == "thumb",
                MediaAsset.status.in_(("ok", "pending")),
            )
        ).scalars().all()
    )


def classify_creative_ids(
    session: Session,
    ids: Sequence[int],
    *,
    lexicon: Lexicon | None = None,
    cfg: Mapping[str, Any] | None = None,
    count_hits: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Classifica um lote de criativos e atualiza páginas, produtos e páginas de venda.

    Não faz commit. Devolve contadores (`classified`, `written`, `deleted`, `sensivel`,
    `duvidoso`, `ocr_enqueued`, `ai_enqueued`, `pages`, `products`, `landings`, `promoted`)."""
    lista = sorted({int(i) for i in ids})
    stats: dict[str, Any] = Counter()
    if not lista:
        return dict(stats)
    lexicon = lexicon or load_lexicon(session)
    cfg = merged_cfg(cfg) if cfg is not None else classify_config(session)
    now = now or utcnow()
    banda = cfg.get("ocr_band") or [0.2, 0.7]
    banda_min, banda_max = float(banda[0]), float(banda[1])
    min_score = float(cfg["min_score"])

    rows = session.execute(
        select(
            Creative.id, Creative.page_id, Creative.product_id, Creative.landing_page_id,
            Creative.body_text, Creative.title, Creative.link_description, Creative.caption,
            Creative.link_url, Creative.destination, Creative.language, Creative.category,
            Page.name, Page.categories,
        )
        .join(Page, Page.id == Creative.page_id)
        .where(Creative.id.in_(lista))
    ).all()
    if not rows:
        return dict(stats)
    landing_ids = {r.landing_page_id for r in rows if r.landing_page_id is not None}
    landings: dict[int, LandingPage] = {}
    if landing_ids:
        landings = {
            lp.id: lp
            for lp in session.execute(
                select(LandingPage).where(LandingPage.id.in_(landing_ids))
            ).scalars()
        }
    stats["landings"] = _landing_results(session, landings, lexicon, cfg)
    existentes: dict[int, CreativeSensitive] = {
        cs.creative_id: cs
        for cs in session.execute(
            select(CreativeSensitive).where(CreativeSensitive.creative_id.in_(lista))
        ).scalars()
    }
    ocr_ligado = bool(cfg.get("ocr_enabled"))
    ia_ligada = bool(cfg.get("ai_enabled"))
    com_thumb = _has_thumbs(session, lista) if ocr_ligado else set()

    novos: list[dict[str, Any]] = []
    apagar: list[int] = []
    resultados: list[SensitiveResult] = []
    paginas: set[int] = set()
    produtos: set[int] = set()
    for r in rows:
        linha = existentes.get(r.id)
        lp = landings.get(r.landing_page_id) if r.landing_page_id is not None else None
        campos = creative_fields(r, r.name, r.categories, lp, linha.ocr_text if linha else None)
        res = classify_sensitive(campos, lexicon, cfg, lang=r.language)
        resultados.append(res)
        stats["classified"] += 1
        regra_status = res.status
        regra_score = res.score
        metodo = RULE
        if linha is not None and linha.method == MANUAL:
            _overlay(res, linha)
            metodo = MANUAL
        elif linha is not None and linha.method == IA and regra_status != SENSIVEL:
            _overlay(res, linha)
            metodo = IA
        dados_lp = landing_dict(lp, r.link_url)
        funil, _sinais = detect_funnel(
            funnel_destination(r.destination, r.link_url), dados_lp, None, lexicon, hits=res.hits
        )
        # o que a IA viu (N3) sobrevive à reclassificação: o item `field="ia"` do "por que caiu
        # aqui" e as bandeiras dele (celebridade, notícia falsa... que o texto não mostra)
        ia_itens = _ia_items(linha)
        keep = [f for f in (linha.risk_flags if linha else []) or [] if f in KEEP_FLAGS]
        keep += [f for m in ia_itens for f in (m.get("flags") or []) if f not in keep]
        risco = risk_flags(
            res, funil, dados_lp, _text_norm(campos), lexicon,
            category=r.category, keep=keep, min_score=min_score,
        )
        valores = _valores(res, funil, risco)
        valores["matched"] = [*valores["matched"], *ia_itens]
        valores["method"] = metodo
        valores["lexicon_version"] = lexicon.version
        if metodo != RULE:
            for coluna in NICHE_COLUMNS:  # a regra não mexe no que a IA ou o usuário decidiram
                valores.pop(coluna, None)
        paginas.add(r.page_id)
        if r.product_id is not None:
            produtos.add(r.product_id)

        if metodo == RULE and regra_score < banda_min:
            if linha is not None and linha.ocr_at is None:
                apagar.append(r.id)
                stats["deleted"] += 1
            elif linha is not None:  # já tem OCR: fica como `fora` para o OCR não se repetir
                valores.update(niches=[], subniches=[], status=FORA)
                _apply(linha, valores, now)
            status_final = None
        elif linha is None:
            novos.append({"creative_id": r.id, **valores, "classified_at": now})
            stats["written"] += 1
            status_final = res.status
        else:
            if _apply(linha, valores, now):
                stats["written"] += 1
            status_final = linha.status
        if status_final == SENSIVEL:
            stats["sensivel"] += 1
        elif status_final == DUVIDOSO:
            stats["duvidoso"] += 1

        # OCR (N3): nota na faixa ou anúncio sem texto, com miniatura e sem OCR feito
        sem_texto = not (campos["ad"] or campos["link_description"])
        if (
            ocr_ligado
            and r.id in com_thumb
            and (linha is None or linha.ocr_at is None)
            and (banda_min <= regra_score < banda_max or sem_texto)
        ):
            job = queue.enqueue(
                session, QUEUE_MEDIA, OCR_KIND, {"creative_id": r.id},
                dedupe_key=f"{OCR_KIND}:{r.id}", priority=OCR_PRIORITY,
            )
            stats["ocr_enqueued"] += 1 if job is not None else 0
        # IA (N3): duvidoso pela regra, sem decisão da IA ou do usuário
        if ia_ligada and metodo == RULE and status_final == DUVIDOSO:
            job = queue.enqueue(
                session, QUEUE_ANALYZE, AI_KIND, {"creative_id": r.id},
                dedupe_key=f"{AI_KIND}:{r.id}", priority=AI_PRIORITY,
            )
            stats["ai_enqueued"] += 1 if job is not None else 0

    if apagar:
        session.execute(
            delete(CreativeSensitive).where(
                CreativeSensitive.creative_id.in_(apagar),
                CreativeSensitive.method == RULE,
                CreativeSensitive.ocr_at.is_(None),
            )
        )
    if novos:
        stmt = pg_insert(CreativeSensitive).values(novos)
        exc = stmt.excluded
        # corrida com o OCR (N3) criando a linha: a regra assume, o texto lido fica
        stmt = stmt.on_conflict_do_update(
            index_elements=[CreativeSensitive.creative_id],
            set_={
                c: getattr(exc, c)
                for c in novos[0]
                if c not in ("creative_id", "ocr_text", "ocr_at", "user_verdict")
            },
            where=CreativeSensitive.method == RULE,
        )
        session.execute(stmt)
    session.flush()

    if count_hits:
        _count_hits(session, term_hit_counts(resultados), now)
    stats["pages"] = refresh_pages(session, paginas)
    stats["products"] = refresh_products(session, produtos)
    promover = sorted(
        session.execute(
            select(Page.id).where(Page.id.in_(paginas), Page.sens_ads > 0)
        ).scalars().all()
    ) if paginas else []
    stats["promoted"] = _promote(session, promover, now) if promover else 0
    session.flush()
    return dict(stats)


def _igual(atual: Any, novo: Any) -> bool:
    # `score` é REAL (float4): 0.8571 volta como 0.85710001; sem a folga toda linha "mudaria"
    if isinstance(atual, float) and isinstance(novo, (int, float)):
        return abs(atual - float(novo)) < 1e-4
    return atual == novo


def _promote(session: Session, page_ids: list[int], now: datetime) -> int:
    # importado aqui: a bola de neve (N2) importa a coleta, e a ingestão importa este módulo
    from adspy.enrich import snowball

    return snowball.promote_sensitive_pages(session, page_ids, now)


def _apply(linha: CreativeSensitive, valores: Mapping[str, Any], now: datetime) -> bool:
    """Grava os valores na linha só se algo mudou. Devolve se mudou."""
    mudou = False
    for coluna, valor in valores.items():
        if not _igual(getattr(linha, coluna), valor):
            setattr(linha, coluna, valor)
            mudou = True
    if mudou:
        linha.classified_at = now
    return mudou


def _count_hits(session: Session, contagem: Counter[int], now: datetime) -> None:
    """Soma o uso dos termos; quem passou 7 dias sem acerto recomeça do zero."""
    if not contagem:
        return
    corte = now - timedelta(days=7)
    por_n: dict[int, list[int]] = defaultdict(list)
    for term_id, n in contagem.items():
        por_n[n].append(term_id)
    for n, term_ids in por_n.items():
        session.execute(
            update(LexiconTerm)
            .where(LexiconTerm.id.in_(term_ids))
            .values(
                hits_7d=case(
                    (LexiconTerm.last_hit_at.is_(None), n),
                    (LexiconTerm.last_hit_at < corte, n),
                    else_=LexiconTerm.hits_7d + n,
                ),
                last_hit_at=now,
            )
            .execution_options(synchronize_session=False)
        )


def refresh_pages(session: Session, page_ids: Iterable[int]) -> int:
    """`pages.sens_ads` (sensíveis qualificados ou acompanhados) e `pages.sens_niches` (nichos
    dos criativos sensíveis, do mais frequente ao menos). Devolve quantas mudaram."""
    ids = sorted({int(i) for i in page_ids})
    if not ids:
        return 0
    contagem: dict[int, int] = defaultdict(int)
    nichos: dict[int, Counter[str]] = defaultdict(Counter)
    for page_id, ns, contavel in session.execute(
        select(
            Creative.page_id, CreativeSensitive.niches,
            Creative.qualified | Creative.sens_tracked,
        )
        .join(CreativeSensitive, CreativeSensitive.creative_id == Creative.id)
        .where(Creative.page_id.in_(ids), CreativeSensitive.status == SENSIVEL)
    ):
        if contavel:
            contagem[page_id] += 1
        nichos[page_id].update(ns or [])
    n = 0
    for page in session.execute(select(Page).where(Page.id.in_(ids))).scalars():
        novos = [k for k, _v in sorted(nichos[page.id].items(), key=lambda kv: (-kv[1], kv[0]))]
        if page.sens_ads != contagem[page.id] or list(page.sens_niches or []) != novos:
            page.sens_ads, page.sens_niches = contagem[page.id], novos
            n += 1
    session.flush()
    return n


def refresh_products(session: Session, product_ids: Iterable[int]) -> int:
    """`products.sens_niches` e `sens_primary` pela maioria dos criativos sensíveis."""
    ids = sorted({int(i) for i in product_ids})
    if not ids:
        return 0
    nichos: dict[int, Counter[str]] = defaultdict(Counter)
    principal: dict[int, Counter[str]] = defaultdict(Counter)
    for product_id, ns, prim in session.execute(
        select(Creative.product_id, CreativeSensitive.niches, CreativeSensitive.primary_niche)
        .join(CreativeSensitive, CreativeSensitive.creative_id == Creative.id)
        .where(Creative.product_id.in_(ids), CreativeSensitive.status == SENSIVEL)
    ):
        nichos[product_id].update(ns or [])
        if prim:
            principal[product_id][prim] += 1
    n = 0
    for prod in session.execute(select(Product).where(Product.id.in_(ids))).scalars():
        novos = [k for k, _v in sorted(nichos[prod.id].items(), key=lambda kv: (-kv[1], kv[0]))]
        prim = (
            min(principal[prod.id], key=lambda k: (-principal[prod.id][k], k))
            if principal[prod.id] else None
        )
        if list(prod.sens_niches or []) != novos or prod.sens_primary != prim:
            prod.sens_niches, prod.sens_primary = novos, prim
            n += 1
    session.flush()
    return n


def reclassify_chain(
    session: Session, after_id: int, version: int | None, *, commit: bool = True
) -> dict[str, Any]:
    """Um elo da reclassificação completa: até 2.000 ids depois de `after_id`; enfileira o
    próximo elo quando sobra."""
    total: Counter[str] = Counter()
    if version is not None and get_version(session) != version:
        log.info("classify_sensitive: corrente da versão %s parada (léxico mudou)", version)
        return dict(total)
    ids = session.execute(
        select(Creative.id).where(Creative.id > int(after_id)).order_by(Creative.id)
        .limit(RECLASSIFY_BATCH)
    ).scalars().all()
    lexicon = load_lexicon(session)
    cfg = classify_config(session)
    for i in range(0, len(ids), BATCH_SIZE):
        total.update(
            classify_creative_ids(session, ids[i : i + BATCH_SIZE], lexicon=lexicon, cfg=cfg)
        )
        if commit:
            session.commit()
    if len(ids) == RECLASSIFY_BATCH:
        enqueue_reclassify(session, ids[-1], version if version is not None else lexicon.version)
    else:
        log.info("classify_sensitive: reclassificação completa terminou (versão %s)", version)
    if commit:
        session.commit()
    return dict(total)


@register(CLASSIFY_KIND)
def classify_sensitive_task(session: Session, payload: dict) -> None:
    payload = payload or {}
    check_version(session, payload)
    session.commit()
    if payload.get("reclassify"):
        stats = reclassify_chain(
            session, int(payload.get("after_id") or 0), payload.get("version")
        )
        log.info("classify_sensitive (reclassificação depois de %s): %s",
                 payload.get("after_id"), stats)
        return
    ids = sorted({int(i) for i in payload.get("creative_ids") or []})
    if not ids:
        log.info("classify_sensitive: nada para classificar (payload %s)", payload)
        return
    lexicon = load_lexicon(session)
    cfg = classify_config(session)
    total: Counter[str] = Counter()
    for i in range(0, len(ids), BATCH_SIZE):
        total.update(
            classify_creative_ids(
                session, ids[i : i + BATCH_SIZE], lexicon=lexicon, cfg=cfg,
                count_hits=bool(payload.get("count_hits")),
            )
        )
        session.commit()
    log.info("classify_sensitive: %s", dict(total))


__all__ = [
    "CLASSIFY_KIND",
    "ad_text_score",
    "check_version",
    "classify_creative_ids",
    "enqueue_classify_sensitive",
    "enqueue_for_landing",
    "enqueue_reclassify",
    "reclassify_chain",
    "status_for",
    "track_candidate",
    "tracking_context",
    "tracks_sensitive",
]
