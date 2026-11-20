"""Tarefas de enriquecimento (fila `enrich`): `enrich_landing`, `revalidate_landings`,
`render_landing` (plano-backend §8, §12.4).

Payloads:
- `enrich_landing`: `{"landing_page_id": N, "force"?: true}`
- `revalidate_landings`: `{}` (agendada uma vez por dia)
- `render_landing`: `{"landing_page_id": N}` (precisa do Chromium: roda no `worker-geral`)

`enrich_landing` lê a página de venda (HTTP simples), detecta checkout, plataformas, player e
pixels, extrai título, preço e imagem, atualiza `landing_pages`, recalcula a `product_key` com a
URL final (reaponta criativos para o produto definitivo) e dispara a bola de neve.

Falha de rede: a tarefa levanta erro e a fila repete (3 tentativas, espera crescente). Na última
tentativa a landing vira `failed` (se já estava `ok`, mantém os dados antigos).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.enrich import render as render_mod
from adspy.enrich import shopify
from adspy.enrich.landing import FetchResult, extract, fetch_landing
from adspy.enrich.signatures import detect, load_signatures
from adspy.enrich.snowball import auto_pages_limit, maybe_promote_page
from adspy.ingest.destination import registrable_domain
from adspy.ingest.urlnorm import normalize_url, product_key
from adspy.jobs import queue
from adspy.jobs.handlers import register
from adspy.jobs.scheduler import utcnow
from adspy.lexicon.tasks import enqueue_for_landing
from adspy.media.thumbs import make_thumb
from adspy.models import Creative, Job, LandingPage, Page, Product

log = logging.getLogger(__name__)

ENRICH_QUEUE = "enrich"
ENRICH_KIND = "enrich_landing"
ENRICH_PRIORITY = 50
REVALIDATE_PRIORITY = 70
RECHECK_AFTER = timedelta(days=7)
PRODUCT_IMAGE_WIDTH = 480
PRODUCTS_SUBDIR = "products"

FetchFn = Callable[[str], FetchResult]
DownloadFn = Callable[[str], bytes]
ProductJsonFn = Callable[[str], dict | None]


class LandingFetchError(Exception):
    """Falha passageira ao ler a página (rede, tempo esgotado, HTTP 5xx/429): a fila repete."""


# --------------------------------------------------------------------------- produto


def _repoint_product(
    session: Session, landing: LandingPage, titulo_antigo: str | None, extra
) -> Product:
    """Acha ou cria o produto da URL final, move os criativos da landing para ele e limpa o
    produto provisório que ficou sem criativos. Devolve o produto definitivo."""
    chave = product_key(landing.final_url or landing.first_url)
    produto = session.execute(
        select(Product).where(Product.product_key == chave)
    ).scalar_one_or_none()

    criativos = session.execute(
        select(Creative.id, Creative.product_id, Creative.countries).where(
            Creative.landing_page_id == landing.id
        )
    ).all()
    paises = sorted({p for _, _, ps in criativos for p in (ps or [])})
    antigos_ids = {pid for _, pid, _ in criativos if pid is not None}

    if produto is None:
        produto = Product(
            product_key=chave, landing_page_id=landing.id, domain=landing.domain, countries=paises
        )
        session.add(produto)
        session.flush()
    else:
        produto.countries = sorted(set(produto.countries or []) | set(paises))

    antigos = [
        session.get(Product, pid) for pid in sorted(antigos_ids) if pid != produto.id
    ]
    if criativos:
        session.execute(
            update(Creative)
            .where(Creative.landing_page_id == landing.id)
            .values(product_id=produto.id)
        )
    session.flush()

    for velho in antigos:
        if velho is None:
            continue
        produto.countries = sorted(set(produto.countries or []) | set(velho.countries or []))
        produto.favorite = produto.favorite or velho.favorite
        produto.hidden = produto.hidden or velho.hidden
        produto.niche = produto.niche or velho.niche
        if produto.landing_page_id is None and velho.landing_page_id == landing.id:
            produto.landing_page_id = landing.id
        resta = session.scalar(
            select(func.count()).select_from(Creative).where(Creative.product_id == velho.id)
        )
        if not resta:  # produto provisório órfão
            session.delete(velho)
    session.flush()

    # dados do produto: título/preço novos só entram se vierem preenchidos; o título que o usuário
    # editou à mão (diferente do último título lido da página) não é sobrescrito
    produto.domain = landing.domain
    if extra.title and (produto.title is None or produto.title == titulo_antigo):
        produto.title = extra.title
    if extra.price is not None:
        produto.price = extra.price
        produto.currency = extra.currency or produto.currency
    elif getattr(extra, "price_note", None):  # vitrine: o preço antigo era o primeiro da lista
        produto.price = None
    elif extra.currency and not produto.currency:
        produto.currency = extra.currency
    if produto.landing_page_id is None:
        produto.landing_page_id = landing.id
    return produto


def _store_product_image(
    session: Session, produto: Product, image_url: str | None,
    download: DownloadFn, *, force: bool,
) -> None:
    """Baixa a imagem para `MEDIA_DIR/products/<id>.webp` (480 px). Falha não derruba a tarefa."""
    if not image_url:
        return
    base = Path(settings.media_dir)
    destino = base / PRODUCTS_SUBDIR / f"{produto.id}.webp"
    if produto.image_path and (base / produto.image_path).exists() and not force:
        return
    try:
        info = make_thumb(download(image_url), destino, media_dir=base, width=PRODUCT_IMAGE_WIDTH)
    except Exception as exc:  # rede, imagem inválida, disco: o produto segue sem imagem
        log.warning("Imagem do produto %s não baixada (%s): %s", produto.id, image_url, exc)
        return
    produto.image_path = info.path


# --------------------------------------------------------------------------- enrich_landing


def _creative_pages(session: Session, landing_id: int) -> list[Page]:
    return list(
        session.execute(
            select(Page)
            .where(
                Page.id.in_(
                    select(Creative.page_id).where(Creative.landing_page_id == landing_id)
                )
            )
            .order_by(Page.id)
        ).scalars()
    )


def enrich_landing_page(
    session: Session,
    landing_page_id: int,
    *,
    fetch: FetchFn | None = None,
    download_image: DownloadFn | None = None,
    fetch_product_json: ProductJsonFn | None = None,
    now: datetime | None = None,
    force: bool = False,
    final_attempt: bool = True,
) -> str:
    """Lê a página de venda e atualiza landing, produto e páginas anunciantes.

    Devolve `"ok"`, `"failed"`, `"skipped"` (já lida há menos de 7 dias) ou `"missing"`.
    Falha passageira com `final_attempt=False` levanta `LandingFetchError` (a fila repete);
    com `final_attempt=True` a landing vira `failed`. Não faz commit.
    """
    agora = now or utcnow()
    landing = session.get(LandingPage, landing_page_id)
    if landing is None:
        log.warning("enrich_landing: página de destino %s não existe mais", landing_page_id)
        return "missing"
    if (
        not force
        and landing.status == "ok"
        and landing.last_checked_at is not None
        and agora - landing.last_checked_at < RECHECK_AFTER
    ):
        log.info("enrich_landing: %s lida há menos de 7 dias; nada a fazer", landing.url_key)
        return "skipped"

    res = (fetch or fetch_landing)(landing.first_url)
    transitorio = res.error is not None or (
        res.status_code is not None and (res.status_code >= 500 or res.status_code == 429)
    )
    if transitorio:
        motivo = res.error or f"A página respondeu HTTP {res.status_code}."
        if not final_attempt:
            raise LandingFetchError(motivo)
        log.warning("enrich_landing: %s falhou de vez: %s", landing.url_key, motivo)
        landing.http_status = res.status_code
        landing.last_checked_at = agora
        landing.last_error = motivo[:500]
        if landing.status != "ok":  # página lida antes mantém os dados antigos
            landing.status = "failed"
        session.flush()
        return "failed"

    landing.http_status = res.status_code
    landing.last_checked_at = agora
    if res.final_url:
        landing.final_url = res.final_url
        n = normalize_url(res.final_url)
        if n.host:
            landing.domain = registrable_domain(n.host) or n.host
            landing.path_norm = n.path
    if res.status_code is not None and res.status_code >= 400:
        landing.last_error = f"A página respondeu HTTP {res.status_code}."
        if landing.status != "ok":
            landing.status = "failed"
        log.info("enrich_landing: %s respondeu HTTP %s", landing.url_key, res.status_code)
        session.flush()
        return "failed"

    sinais = detect(res.html, res.final_url, load_signatures(session))
    extra = extract(res.html, res.final_url)

    # loja Shopify com /products/<handle>: o JSON público traz título, preço e imagem certos
    if sinais.store_platform == "Shopify" and shopify.is_shopify_product_url(res.final_url):
        dados = (fetch_product_json or shopify.fetch_product_json)(res.final_url)
        titulo, preco, moeda, imagem = shopify.parse_product_json(dados)
        extra.title = titulo or extra.title
        if preco is not None:
            extra.price = preco
            extra.currency = moeda or extra.currency
            extra.price_note = None  # página de um produto só: o preço é confiável
        extra.image_url = imagem or extra.image_url

    titulo_antigo = landing.title
    landing.title = extra.title or landing.title
    if extra.price is not None:
        landing.price = extra.price
        landing.currency = extra.currency or landing.currency
        landing.price_note = None
    elif extra.price_note:
        landing.price = None
        landing.price_note = extra.price_note
        landing.currency = extra.currency or landing.currency
    elif extra.currency and not landing.currency:
        landing.currency = extra.currency
    landing.checkout = sinais.checkout or landing.checkout
    landing.info_platform = sinais.info_platform or landing.info_platform
    landing.store_platform = sinais.store_platform or landing.store_platform
    landing.vsl_player = sinais.vsl_player or landing.vsl_player
    landing.pixels = {
        **(landing.pixels or {}),
        **{k: bool((landing.pixels or {}).get(k)) or v for k, v in sinais.pixels.items()},
    }
    landing.text_excerpt = extra.text_excerpt or landing.text_excerpt
    landing.status = "ok"
    landing.last_error = None
    session.flush()

    produto = _repoint_product(session, landing, titulo_antigo, extra)
    _store_product_image(
        session, produto, extra.image_url, download_image or _default_download, force=force
    )

    limite = auto_pages_limit(session)
    for pagina in _creative_pages(session, landing.id):
        maybe_promote_page(session, pagina, landing, agora, limite)
    # nicho sensível e funil (plano v5): o texto da página entra na classificação dos criativos
    enqueue_for_landing(session, landing.id)
    session.flush()
    log.info(
        "enrich_landing: %s ok (checkout=%s, info=%s, loja=%s, player=%s, preço=%s)",
        landing.url_key, landing.checkout, landing.info_platform, landing.store_platform,
        landing.vsl_player, landing.price,
    )
    return "ok"


def _default_download(url: str) -> bytes:
    from adspy.media import thumbs

    return thumbs.download_image(url)


def _is_final_attempt(session: Session, landing_page_id: int) -> bool:
    """A tarefa em execução é a última tentativa da fila? (sem tarefa achada: sim)."""
    job = session.execute(
        select(Job)
        .where(
            Job.kind == ENRICH_KIND,
            Job.status == "running",
            Job.payload["landing_page_id"].as_string() == str(landing_page_id),
        )
        .order_by(Job.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if job is None:
        return True
    return (job.attempts or 0) + 1 >= (job.max_attempts or 3)


@register("enrich_landing")
def enrich_landing(session: Session, payload: dict) -> None:
    lp_id = int(payload["landing_page_id"])
    enrich_landing_page(
        session,
        lp_id,
        force=bool(payload.get("force")),
        final_attempt=_is_final_attempt(session, lp_id),
    )


# --------------------------------------------------------------------------- revalidação


def enqueue_revalidations(session: Session, now: datetime | None = None) -> int:
    """Enfileira `enrich_landing` das páginas de destino com criativo ativo qualificado cuja
    última leitura tem mais de 7 dias (ou nunca houve). Devolve quantas tarefas novas."""
    agora = now or utcnow()
    ativo = exists().where(
        Creative.landing_page_id == LandingPage.id,
        Creative.is_active.is_(True),
        Creative.qualified.is_(True),
    )
    ids = session.execute(
        select(LandingPage.id)
        .where(
            ativo,
            or_(
                LandingPage.last_checked_at.is_(None),
                LandingPage.last_checked_at < agora - RECHECK_AFTER,
            ),
        )
        .order_by(LandingPage.id)
    ).scalars().all()
    novas = 0
    for lp_id in ids:
        job = queue.enqueue(
            session, ENRICH_QUEUE, ENRICH_KIND, {"landing_page_id": lp_id},
            dedupe_key=f"enrich_landing:{lp_id}", priority=REVALIDATE_PRIORITY,
        )
        novas += 1 if job is not None else 0
    return novas


def enqueue_failed_landings(session: Session, priority: int = REVALIDATE_PRIORITY) -> int:
    """Enfileira de novo a leitura das páginas de venda com erro (`status = failed`) que ainda
    têm criativo qualificado. Devolve quantas tarefas novas (plano v3, D-03)."""
    com_criativo = exists().where(
        Creative.landing_page_id == LandingPage.id, Creative.qualified.is_(True)
    )
    ids = session.execute(
        select(LandingPage.id)
        .where(LandingPage.status == "failed", com_criativo)
        .order_by(LandingPage.id)
    ).scalars().all()
    novas = 0
    for lp_id in ids:
        job = queue.enqueue(
            session, ENRICH_QUEUE, ENRICH_KIND, {"landing_page_id": lp_id, "force": True},
            dedupe_key=f"enrich_landing:{lp_id}", priority=priority,
        )
        novas += 1 if job is not None else 0
    return novas


@register("revalidate_landings")
def revalidate_landings(session: Session, payload: dict) -> None:
    n = enqueue_revalidations(session)
    log.info("revalidate_landings: %s página(s) de destino enfileirada(s)", n)


# --------------------------------------------------------------------------- render_landing


@register("render_landing")
def render_landing(session: Session, payload: dict) -> None:
    """Captura a página no Chromium. Falha do navegador levanta `RenderError`: a mensagem fica
    em `jobs.last_error` e `landing_pages.status` não muda."""
    render_mod.render_landing_page(session, int(payload["landing_page_id"]))
