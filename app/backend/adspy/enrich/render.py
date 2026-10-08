"""Captura da página de venda no Chromium (plano-backend §8.3, F3-06).

`capture_page` usa o Playwright síncrono (import tardio; só o `worker-geral` tem o Chromium).
`render_landing_page` captura, converte para WebP em `MEDIA_DIR/landing/<id>.webp`, repete a
detecção no HTML renderizado completando campos vazios e avalia a suspeita de cloaker.

Falha do navegador levanta `RenderError`: nada é gravado e `landing_pages.status` não muda (a
mensagem fica em `jobs.last_error` quando chamada pela fila).
"""

from __future__ import annotations

import io
import logging
import os
import re
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.enrich.landing import (
    EXCERPT_CHARS,
    MOBILE_UA,
    TITLE_CHARS,
    currency_hint,
    extract,
    price_from_text,
)
from adspy.enrich.signatures import Detected, detect, load_signatures
from adspy.models import Creative, LandingPage, Product

log = logging.getLogger(__name__)

VIEWPORT = {"width": 390, "height": 844}
SCALE_FACTOR = 2
GOTO_TIMEOUT_MS = 20_000
MAX_CSS_HEIGHT = 8_000  # com fator 2 => 16 000 px, abaixo do limite de 16 383 px do WebP
SHOT_MAX_WIDTH = 780
SHOT_QUALITY = 75
LANDING_SUBDIR = "landing"
MIN_VISIBLE_CHARS = 200
MAX_AD_TEXTS = 30


class RenderError(Exception):
    """O navegador não conseguiu abrir ou capturar a página."""


@dataclass
class Captured:
    png: bytes
    html: str
    visible_text: str
    title: str
    final_url: str


CaptureFn = Callable[[str], Captured]


# --------------------------------------------------------------------------- navegador


def capture_page(url: str) -> Captured:
    """Abre `url` no Chromium (390x844, agente de celular) e captura a página inteira em PNG."""
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RenderError(f"Playwright não está instalado neste contêiner: {exc}") from exc

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    viewport=VIEWPORT,
                    user_agent=MOBILE_UA,
                    device_scale_factor=SCALE_FACTOR,
                    is_mobile=True,
                    has_touch=True,
                    locale="pt-BR",
                )
                page = context.new_page()
                try:
                    page.goto(url, wait_until="networkidle", timeout=GOTO_TIMEOUT_MS)
                except PlaywrightTimeout:
                    # rede nunca acalmou (vídeo, chat, pixels): vale o que já carregou
                    log.info("Rede não acalmou em 20 s (%s); capturando o que carregou", url)
                    try:
                        page.wait_for_load_state("load", timeout=GOTO_TIMEOUT_MS)
                    except PlaywrightTimeout:
                        if page.url in ("", "about:blank"):
                            raise RenderError("A página não carregou em 20 s.") from None
                altura = int(page.evaluate("document.documentElement.scrollHeight") or 0)
                shot_args: dict = {"full_page": True, "type": "png"}
                if altura > MAX_CSS_HEIGHT:
                    shot_args["clip"] = {
                        "x": 0, "y": 0, "width": VIEWPORT["width"], "height": MAX_CSS_HEIGHT,
                    }
                png = page.screenshot(**shot_args)
                html = page.content()
                try:
                    texto = page.inner_text("body", timeout=5000)
                except PlaywrightError:
                    texto = ""
                return Captured(
                    png=png,
                    html=html,
                    visible_text=re.sub(r"\s+", " ", texto or "").strip(),
                    title=(page.title() or "").strip(),
                    final_url=page.url,
                )
            finally:
                browser.close()
    except RenderError:
        raise
    except PlaywrightError as exc:
        raise RenderError(f"O navegador não conseguiu abrir a página: {exc}") from exc
    except Exception as exc:
        raise RenderError(f"Falha ao capturar a página: {exc}") from exc


def png_to_webp(png: bytes, dest: Path, *, media_dir: Path | None = None) -> str:
    """PNG -> WebP (largura máx. 780 px, altura máx. 16 000 px), gravação atômica.

    Devolve o caminho relativo a `media_dir` (ou o destino, se não informado)."""
    try:
        with Image.open(io.BytesIO(png)) as img:
            img.load()
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")
            if img.width > SHOT_MAX_WIDTH:
                altura = max(1, round(img.height * SHOT_MAX_WIDTH / img.width))
                img = img.resize((SHOT_MAX_WIDTH, altura), Image.Resampling.LANCZOS)
            if img.height > 16_000:
                img = img.crop((0, 0, img.width, 16_000))
            buf = io.BytesIO()
            img.save(buf, format="WEBP", quality=SHOT_QUALITY, method=4)
    except Exception as exc:
        raise RenderError(f"A captura não é uma imagem válida: {exc}") from exc
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    tmp.write_bytes(buf.getvalue())
    os.replace(tmp, dest)
    return dest.relative_to(media_dir).as_posix() if media_dir else str(dest)


# --------------------------------------------------------------------------- cloaker

_STOPWORDS = frozenset(
    """para como mais muito pelo pela pelos pelas esta este estes estas isso essa esse essas
    esses aqui voce voces seu sua seus suas nosso nossa quando onde porque entre sobre ainda
    tambem apenas todos todas tudo cada outro outra sem com uma umas uns dos das nos nas que
    the and for you your with this that from have are not but all can will our una unos unas
    con por los las del como pero mas sus""".split()
)
_WORD_RE = re.compile(r"[a-z]{4,}")


def _words(texto: str | None) -> set[str]:
    if not texto:
        return set()
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return {w for w in _WORD_RE.findall(sem_acento.lower()) if w not in _STOPWORDS}


def is_cloaker_suspect(
    visible_text: str | None,
    page_title: str | None,
    ad_texts: Iterable[str | None],
    detected: Detected | None,
) -> bool:
    """Suspeita de cloaker (§8.3): texto visível com menos de 200 caracteres, OU título da página
    sem nenhuma palavra (4 letras ou mais) em comum com os textos dos anúncios E nenhuma assinatura
    de venda. Sem texto de anúncio para comparar, só vale a primeira regra."""
    if len((visible_text or "").strip()) < MIN_VISIBLE_CHARS:
        return True
    if detected is not None and detected.has_sales_funnel:
        return False
    palavras_anuncio: set[str] = set()
    for t in ad_texts:
        palavras_anuncio |= _words(t)
    if not palavras_anuncio:
        return False
    return not (_words(page_title) & palavras_anuncio)


# --------------------------------------------------------------------------- tarefa


def _ad_texts(session: Session, landing_id: int) -> list[str]:
    linhas = session.execute(
        select(
            Creative.body_text, Creative.title, Creative.link_description, Creative.caption
        )
        .where(Creative.landing_page_id == landing_id)
        .limit(MAX_AD_TEXTS)
    ).all()
    return [t for linha in linhas for t in linha if t]


def render_landing_page(
    session: Session,
    landing_page_id: int,
    *,
    now: datetime | None = None,  # reservado: a captura não grava horário próprio
    capture: CaptureFn | None = None,
) -> str:
    """Captura a página de venda e completa a landing. Devolve `"ok"` ou `"missing"`.

    Levanta `RenderError` se o navegador falhar (nada muda). Não faz commit.
    """
    landing = session.get(LandingPage, landing_page_id)
    if landing is None:
        log.warning("render_landing: página de destino %s não existe mais", landing_page_id)
        return "missing"

    url = landing.final_url or landing.first_url
    cap = (capture or capture_page)(url)

    base = Path(settings.media_dir)
    rel = png_to_webp(cap.png, base / LANDING_SUBDIR / f"{landing.id}.webp", media_dir=base)

    # repete a detecção no HTML renderizado, completando só o que estava vazio
    atual = Detected(
        checkout=landing.checkout,
        info_platform=landing.info_platform,
        store_platform=landing.store_platform,
        vsl_player=landing.vsl_player,
        pixels=dict(landing.pixels or {}),
    )
    atual.merge_missing(detect(cap.html, cap.final_url, load_signatures(session)))
    landing.checkout = atual.checkout
    landing.info_platform = atual.info_platform
    landing.store_platform = atual.store_platform
    landing.vsl_player = atual.vsl_player
    landing.pixels = atual.pixels

    extra = extract(cap.html, cap.final_url)
    titulo = cap.title or extra.title
    if not landing.title and titulo:
        landing.title = titulo[:TITLE_CHARS]
    if landing.price is None:
        preco, moeda = (extra.price, extra.currency) if extra.price is not None else (
            price_from_text(cap.visible_text, cap.final_url)
        )
        if preco is not None:
            landing.price = preco
            landing.currency = landing.currency or moeda or currency_hint(cap.final_url)
    if len(cap.visible_text) > len(landing.text_excerpt or ""):
        landing.text_excerpt = cap.visible_text[:EXCERPT_CHARS]

    landing.cloaker_suspect = is_cloaker_suspect(
        cap.visible_text, titulo, _ad_texts(session, landing.id), atual
    )
    landing.screenshot_path = rel

    # produto ligado a esta landing: completa só o que estava vazio
    for produto in session.execute(
        select(Product).where(Product.landing_page_id == landing.id)
    ).scalars():
        if produto.price is None and landing.price is not None:
            produto.price, produto.currency = landing.price, produto.currency or landing.currency
        if not produto.title and landing.title:
            produto.title = landing.title
    session.flush()
    log.info(
        "render_landing: %s capturada em %s (cloaker_suspect=%s)",
        landing.url_key, rel, landing.cloaker_suspect,
    )
    return "ok"
