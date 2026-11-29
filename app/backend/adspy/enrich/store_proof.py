"""Prova de loja (plano v6, E5): catálogo Shopify diário e posição na lista Tranco.

É sinal, não número de vendas. Produto novo, preço que mudou e variação que esgotou e voltou
mostram que a loja está viva e mexendo no catálogo; aparecer na lista Tranco (top 1 milhão de
sites, grátis) mostra tráfego acima do comum. Loja pequena costuma ficar fora da lista.

Tarefas (fila `enrich`, nunca a de coleta):
- `store_catalog_sync` (diária): enfileira lotes de lojas Shopify com produto que tem nota.
- `store_catalog_batch`: lê o `/products.json` de cada loja do lote e compara com a foto anterior.
- `tranco_sync` (diária): baixa a lista Tranco e grava a posição dos domínios conhecidos.
"""

from __future__ import annotations

import csv
import io
import logging
import zipfile
from datetime import date, timedelta

import httpx
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from adspy.enrich.landing import MOBILE_UA
from adspy.enrich.shopify import CATALOG_TIMEOUT_S, CatalogError, fetch_catalog
from adspy.ingest.destination import host_of, registrable_domain
from adspy.jobs import queue
from adspy.jobs.handlers import register
from adspy.jobs.scheduler import get_setting, local_day, set_setting
from adspy.models import LandingPage, Product
from adspy.models.store import StoreCatalogItem, StoreSnapshot

log = logging.getLogger(__name__)

QUEUE_ENRICH = "enrich"
PRIORITY_STORE = 90  # depois da leitura de páginas (50) e da revalidação (70)
BATCH_SIZE = 10  # lojas por tarefa: ~10 × 4 páginas × 12 s no pior caso, bem abaixo de 30 min

TRANCO_URL = "https://tranco-list.eu/top-1m.csv.zip"
TRANCO_MAX_BYTES = 40 * 1024 * 1024
TRANCO_LAST_DAY_KEY = "tranco_last_day"
SNAPSHOT_KEEP_DAYS = 180

# Domínios onde muitas lojas e páginas dividem o mesmo endereço-base (`loja.myshopify.com`,
# `pay.hotmart.com`) e marketplaces: a posição na Tranco é da plataforma, não da loja.
SHARED_HOSTS = frozenset({
    "myshopify.com", "shopify.com", "hotmart.com", "hotmart.host", "kiwify.com.br", "kiwify.app",
    "vercel.app", "netlify.app", "pages.dev", "github.io", "herokuapp.com", "webflow.io",
    "wixsite.com", "wix.com", "blogspot.com", "wordpress.com", "carrd.co", "linktr.ee",
    "bit.ly", "wa.me", "whatsapp.com", "instagram.com", "facebook.com", "fb.com", "google.com",
    "youtube.com", "tiktok.com", "doubleclick.net", "yampi.com.br", "nuvemshop.com.br",
    "lojaintegrada.com.br", "tray.com.br", "cartpanda.com", "mycartpanda.com", "eduzz.com",
    "monetizze.com.br", "braip.com", "workers.dev", "fbcdn.net", "apple.com", "goo.gl",
    "yahoo.com", "bing.com", "spotify.com", "microsoft.com", "cloud.microsoft", "linkedin.com",
    "t.me", "x.com", "twitter.com", "pinterest.com", "beacons.ai", "canva.site", "sites.google",
    "chatgpt.site", "lovable.app", "framer.website", "typedream.app",
})
_MARKETPLACES = (
    "amazon", "shopee", "mercadolivre", "mercadolibre", "aliexpress", "temu", "shein", "ebay",
    "walmart", "magazineluiza", "americanas",
)


# --------------------------------------------------------------------------- lojas alvo


def store_host(final_url: str | None, first_url: str | None, domain: str | None) -> str | None:
    """Endereço exato da loja (host sem `www.`): `loja.myshopify.com`, não `myshopify.com`."""
    return host_of(final_url) or host_of(first_url) or (domain or None)


def catalog_domains(session: Session) -> list[str]:
    """Lojas Shopify com produto que tem nota e não é ruído; as de melhor nota primeiro."""
    melhor = func.max(Product.opportunity)
    rows = session.execute(
        select(LandingPage.final_url, LandingPage.first_url, LandingPage.domain)
        .join(Product, Product.landing_page_id == LandingPage.id)
        .where(
            LandingPage.store_platform == "Shopify",
            Product.is_noise.is_(False),
            Product.opportunity.is_not(None),
        )
        .group_by(LandingPage.id)
        .order_by(melhor.desc().nulls_last(), LandingPage.id)
    ).all()
    vistos: dict[str, None] = {}
    for final, primeira, dominio in rows:
        host = store_host(final, primeira, dominio)
        if host and host not in SHARED_HOSTS:
            vistos.setdefault(host, None)
    return list(vistos)


def tracked_domains(session: Session) -> list[str]:
    """Endereços das páginas com produto que não é ruído (conferidos contra a lista Tranco)."""
    rows = session.execute(
        select(LandingPage.final_url, LandingPage.first_url, LandingPage.domain)
        .join(Product, Product.landing_page_id == LandingPage.id)
        .where(Product.is_noise.is_(False))
        .distinct()
    ).all()
    return sorted({h for h in (store_host(*r) for r in rows) if h})


# --------------------------------------------------------------------------- catálogo


def apply_catalog(
    session: Session, domain: str, day: date, produtos: list[dict], truncado: bool
) -> dict:
    """Compara o catálogo lido hoje com o guardado e grava itens e a foto do dia.

    A primeira leitura da loja vira base: os produtos dela não contam como "novos".
    """
    existentes = {
        it.handle: it
        for it in session.execute(
            select(StoreCatalogItem).where(StoreCatalogItem.domain == domain)
        ).scalars()
    }
    primeira = not existentes
    novos = precos = repostos = esgotados = 0
    vistos: set[str] = set()
    for p in produtos:
        if p["handle"] in vistos:
            continue
        vistos.add(p["handle"])
        it = existentes.get(p["handle"])
        if it is None:
            session.add(
                StoreCatalogItem(
                    domain=domain, handle=p["handle"], shopify_id=p["shopify_id"],
                    title=p["title"], price=p["price"], available=p["available"],
                    variants=p["variants"], published_at=p["published_at"],
                    first_seen=day, last_seen=day, baseline=primeira,
                )
            )
            if not primeira:
                novos += 1
            continue
        if it.last_seen >= day:  # já lido hoje: não conta de novo
            continue
        if p["price"] is not None and it.price is not None and p["price"] != it.price:
            it.prev_price, it.price_changed_at = it.price, day
            precos += 1
        if p["price"] is not None:
            it.price = p["price"]
        antes = it.variants or {}
        voltou = (not it.available and p["available"]) or any(
            antes.get(vid) is False and ok for vid, ok in p["variants"].items()
        )
        acabou = (it.available and not p["available"]) or any(
            antes.get(vid) is True and not ok for vid, ok in p["variants"].items()
        )
        if voltou:
            it.restocked_at = day
            repostos += 1
        if acabou:
            it.sold_out_at = day
            esgotados += 1
        it.available, it.variants = p["available"], p["variants"]
        it.title = p["title"] or it.title
        it.shopify_id = p["shopify_id"] or it.shopify_id
        it.last_seen = day
    resumo = {
        "catalog_ok": True, "catalog_error": None, "products_count": len(vistos),
        "catalog_truncated": truncado, "new_count": novos, "price_changes": precos,
        "restocks": repostos, "sold_outs": esgotados,
    }
    _upsert_snapshot(session, domain, day, resumo)
    return resumo


def _upsert_snapshot(session: Session, domain: str, day: date, campos: dict) -> None:
    stmt = insert(StoreSnapshot).values(domain=domain, day=day, **campos)
    session.execute(
        stmt.on_conflict_do_update(
            constraint="ux_store_snapshot_day", set_={k: stmt.excluded[k] for k in campos}
        )
    )


def sync_catalog(
    session: Session, domain: str, day: date, *, client: httpx.Client | None = None
) -> dict:
    """Lê o catálogo de uma loja e grava o resultado (inclusive a falha, com o motivo)."""
    try:
        produtos, truncado = fetch_catalog(domain, client=client)
    except CatalogError as exc:
        campos = {"catalog_ok": False, "catalog_error": str(exc)[:200]}
        _upsert_snapshot(session, domain, day, campos)
        return campos
    return apply_catalog(session, domain, day, produtos, truncado)


def enqueue_catalog_batches(session: Session, day: date) -> int:
    """Enfileira as lojas do dia em lotes; devolve quantos lotes entraram."""
    dominios = catalog_domains(session)
    n = 0
    for i in range(0, len(dominios), BATCH_SIZE):
        lote = dominios[i : i + BATCH_SIZE]
        job = queue.enqueue(
            session, QUEUE_ENRICH, "store_catalog_batch",
            {"day": day.isoformat(), "domains": lote},
            dedupe_key=f"store_catalog_batch:{day.isoformat()}:{i // BATCH_SIZE}",
            priority=PRIORITY_STORE,
        )
        if job is not None:
            n += 1
    return n


# --------------------------------------------------------------------------- Tranco


def parse_tranco(conteudo: bytes, wanted: set[str]) -> dict[str, int]:
    """{domínio: posição} dos domínios pedidos, lidos do zip da lista Tranco (CSV rank,domínio)."""
    achados: dict[str, int] = {}
    with zipfile.ZipFile(io.BytesIO(conteudo)) as zf:
        nomes = [n for n in zf.namelist() if n.lower().endswith(".csv")]
        if not nomes:
            raise ValueError("zip da lista Tranco sem CSV")
        with zf.open(nomes[0]) as bruto:
            for linha in csv.reader(io.TextIOWrapper(bruto, encoding="utf-8", errors="replace")):
                if len(linha) < 2:
                    continue
                dominio = linha[1].strip().lower()
                if dominio in wanted and dominio not in achados:
                    try:
                        achados[dominio] = int(linha[0])
                    except ValueError:
                        continue
    return achados


def download_tranco(client: httpx.Client | None = None) -> bytes:
    """Baixa o zip da lista do dia (~10 MB), com limite de tamanho. É dado, não programa."""
    proprio = client is None
    cli = client or httpx.Client(timeout=60.0, follow_redirects=True)
    try:
        with cli.stream("GET", TRANCO_URL, headers={"User-Agent": MOBILE_UA}) as resp:
            resp.raise_for_status()
            partes: list[bytes] = []
            total = 0
            for bloco in resp.iter_bytes():
                total += len(bloco)
                if total > TRANCO_MAX_BYTES:
                    raise ValueError("lista Tranco maior que o esperado")
                partes.append(bloco)
        return b"".join(partes)
    finally:
        if proprio:
            cli.close()


def _tranco_key(host: str) -> str | None:
    """Domínio registrável a procurar na lista; None em plataforma compartilhada ou marketplace."""
    h = host.lower().strip().removeprefix("www.")
    base = registrable_domain(h) or h
    if base in SHARED_HOSTS or h in SHARED_HOSTS or base.split(".", 1)[0] in _MARKETPLACES:
        return None
    return base


def apply_tranco(session: Session, day: date, ranks: dict[str, int], domains: list[str]) -> int:
    """Grava a posição do dia de cada domínio conhecido que está na lista. Devolve quantos."""
    n = 0
    for dominio in domains:
        chave = _tranco_key(dominio)
        rank = ranks.get(chave) if chave else None
        if rank is None:
            continue
        _upsert_snapshot(session, dominio, day, {"tranco_rank": rank})
        n += 1
    set_setting(session, TRANCO_LAST_DAY_KEY, day.isoformat())
    return n


def sync_tranco(session: Session, day: date, *, client: httpx.Client | None = None) -> int:
    dominios = tracked_domains(session)
    wanted = {k for k in (_tranco_key(d) for d in dominios) if k}
    ranks = parse_tranco(download_tranco(client), wanted)
    return apply_tranco(session, day, ranks, dominios)


# --------------------------------------------------------------------------- resumo (rota)


def _tendencia(serie: list[tuple[date, int]]) -> str | None:
    """"subindo" (posição menor = mais tráfego), "caindo" ou "estavel"; None sem 2 pontos."""
    if len(serie) < 2:
        return None
    primeiro, ultimo = serie[0][1], serie[-1][1]
    if ultimo < primeiro * 0.9:
        return "subindo"
    if ultimo > primeiro * 1.1:
        return "caindo"
    return "estavel"


def store_proof(session: Session, domain: str, today: date, days: int = 30) -> dict:
    """Resumo da prova de loja para a tela: Tranco dos últimos dias e movimentos do catálogo."""
    desde = today - timedelta(days=days)
    fotos = session.execute(
        select(StoreSnapshot)
        .where(StoreSnapshot.domain == domain, StoreSnapshot.day >= desde)
        .order_by(StoreSnapshot.day)
    ).scalars().all()
    serie = [(f.day, f.tranco_rank) for f in fotos if f.tranco_rank is not None]
    ultimo_tranco = get_setting(session, TRANCO_LAST_DAY_KEY)
    dia_tranco = date.fromisoformat(str(ultimo_tranco)) if ultimo_tranco else None
    rank_atual = next((r for d, r in serie if d == dia_tranco), None) if dia_tranco else None

    leituras = [f for f in fotos if f.catalog_ok is not None]
    ultima = leituras[-1] if leituras else None
    ok = [f for f in leituras if f.catalog_ok]
    primeira = session.execute(
        select(func.min(StoreSnapshot.day)).where(
            StoreSnapshot.domain == domain, StoreSnapshot.catalog_ok.is_(True)
        )
    ).scalar()

    def _soma(campo: str) -> int:
        return sum(getattr(f, campo) or 0 for f in ok)

    itens = session.execute(
        select(StoreCatalogItem).where(StoreCatalogItem.domain == domain)
    ).scalars().all()
    eventos: list[dict] = []
    for it in itens:
        base = {"handle": it.handle, "title": it.title, "price": it.price}
        if not it.baseline and it.first_seen >= desde:
            eventos.append({**base, "kind": "novo", "day": it.first_seen})
        if it.price_changed_at and it.price_changed_at >= desde:
            eventos.append(
                {**base, "kind": "preco", "day": it.price_changed_at, "prev_price": it.prev_price}
            )
        if it.restocked_at and it.restocked_at >= desde:
            eventos.append({**base, "kind": "voltou", "day": it.restocked_at})
    eventos.sort(key=lambda e: (e["day"], e["kind"]), reverse=True)

    return {
        "domain": domain,
        "tranco": {
            "checked_day": dia_tranco,
            "applicable": _tranco_key(domain) is not None,
            "rank": rank_atual,
            "best_rank": min((r for _, r in serie), default=None),
            "trend": _tendencia(serie),
            "series": [{"day": d, "rank": r} for d, r in serie],
        },
        "catalog": {
            "tracked_since": primeira,
            "last_day": ultima.day if ultima else None,
            "ok": ultima.catalog_ok if ultima else None,
            "error": ultima.catalog_error if ultima else None,
            "products_count": next(
                (f.products_count for f in reversed(ok) if f.products_count is not None), None
            ),
            "truncated": bool(ok[-1].catalog_truncated) if ok else False,
            "days_read": len(ok),
            "new_count": _soma("new_count"),
            "price_changes": _soma("price_changes"),
            "restocks": _soma("restocks"),
            "events": eventos[:8],
        },
    }


# --------------------------------------------------------------------------- tarefas


@register("store_catalog_sync")
def store_catalog_sync(session: Session, payload: dict) -> None:
    dia = date.fromisoformat(payload["day"]) if payload.get("day") else local_day()
    n = enqueue_catalog_batches(session, dia)
    log.info("store_catalog_sync: %s lote(s) de lojas enfileirado(s) para %s", n, dia)


@register("store_catalog_batch")
def store_catalog_batch(session: Session, payload: dict) -> None:
    """Uma loja por vez; cada uma é confirmada sozinha, então uma falha não perde as outras."""
    dia = date.fromisoformat(payload["day"])
    with httpx.Client(timeout=CATALOG_TIMEOUT_S, follow_redirects=True) as cli:
        for dominio in payload.get("domains") or []:
            try:
                r = sync_catalog(session, dominio, dia, client=cli)
                session.commit()
            except Exception:  # noqa: BLE001 - uma loja ruim não derruba o lote
                session.rollback()
                log.exception("store_catalog_batch: falha em %s", dominio)
                continue
            log.debug("store_catalog_batch: %s -> %s", dominio, r)


@register("tranco_sync")
def tranco_sync(session: Session, payload: dict) -> None:
    dia = date.fromisoformat(payload["day"]) if payload.get("day") else local_day()
    n = sync_tranco(session, dia)
    # guarda 180 dias de fotos; a tela usa 30
    apagadas = session.execute(
        delete(StoreSnapshot).where(StoreSnapshot.day < dia - timedelta(days=SNAPSHOT_KEEP_DAYS))
    ).rowcount
    log.info(
        "tranco_sync: %s domínio(s) na lista Tranco de %s; %s foto(s) antiga(s) apagada(s)",
        n, dia, apagadas,
    )
