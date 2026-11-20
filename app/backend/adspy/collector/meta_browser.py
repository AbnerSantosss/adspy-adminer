"""Coletor real da Biblioteca de Anúncios da Meta (plano-backend §6.2).

Portado de `spike/coleta_teste.py`. Abre a busca em Chromium headless (Playwright, síncrono), sem
login, sem cookies guardados e sem proxy, rola a página em ritmo humano e guarda os anúncios que a
própria página recebe: a primeira leva vem embutida no HTML (`script[type="application/json"]`) e as
demais nas respostas GraphQL de `/api/graphql`.

As partes sem navegador (URL, leitura do JSON, fim de lista, detecção de bloqueio) são funções
puras, testadas sem internet. O `playwright` só é importado quando uma coleta de verdade começa,
então este módulo importa normalmente em imagens sem Chromium.

Uso pela linha de comando (dentro do contêiner `worker-coleta`):
    python -m adspy.collector.meta_browser --term "pagamento na entrega" --country BR \
        --max-ads 100 --out /data/debug/h1.jsonl
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import logging
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

try:  # o outro módulo (collector/base.py) é o dono do tipo; se ainda não existir, usa um idêntico
    from adspy.collector.base import CollectResult
except ImportError:  # pragma: no cover - só roda enquanto base.py não existe

    @dataclasses.dataclass
    class CollectResult:  # type: ignore[no-redef]
        """Cópia local de `adspy.collector.base.CollectResult` (mesmos nomes de campo)."""

        ads: list[dict]
        complete: bool = False
        blocked: bool = False
        error: str | None = None
        http_errors: list[int] = dataclasses.field(default_factory=list)
        duration_s: float = 0.0


log = logging.getLogger(__name__)

ADS_LIBRARY_URL = "https://www.facebook.com/ads/library/"
RESULTS_KEY = "search_results_connection"
GRAPHQL_PREFIX = "for (;;);"

MAX_MINUTES = 15
NO_NEWS_LIMIT = 8  # rolagens seguidas sem anúncio novo = fim da lista
EMPTY_FIRST_LIMIT = 5  # rolagens sem nenhum anúncio desde o início = suspeita de bloqueio
GRAPHQL_FAIL_LIMIT = 3  # respostas GraphQL seguidas com status != 200 = bloqueio
SCROLL_PX = (2500, 4000)
PAUSE_MS = (2000, 4000)
LOG_EVERY = 50

TIMEZONES = {
    "BR": "America/Sao_Paulo",
    "MX": "America/Mexico_City",
    "US": "America/New_York",
    "AR": "America/Argentina/Buenos_Aires",
    "CO": "America/Bogota",
    "CL": "America/Santiago",
    "PE": "America/Lima",
    "CA": "America/Toronto",
    "GB": "Europe/London",
    "AU": "Australia/Sydney",
    "PT": "Europe/Lisbon",
    "ES": "Europe/Madrid",
    "IT": "Europe/Rome",
    "DE": "Europe/Berlin",
    "FR": "Europe/Paris",
}

# Memória do Chromium: sem GPU, um só processo de renderer, heap do V8 limitado.
CHROMIUM_ARGS = [
    "--disable-gpu",
    "--disable-dev-shm-usage",
    "--renderer-process-limit=1",
    "--js-flags=--max-old-space-size=2048",
    "--disable-extensions",
    "--disable-background-networking",
]
BLOCKED_RESOURCES = {"image", "media", "font"}

# Frases (em minúsculas) que indicam bloqueio, em qualquer página.
BLOCK_TEXT_HARD = (
    "temporariamente bloqueado",
    "temporarily blocked",
    "você está temporariamente",
    "you're temporarily",
    "you’re temporarily",
    "verificação de segurança",
    "security check",
    "captcha",
    "confirme que você é uma pessoa",
    "confirm you're a human",
    "confirm you’re a human",
    "não é um robô",
    "we suspect automated behavior",
    "comportamento automatizado",
)
# Frases de login forçado: só contam quando ainda não veio nenhum anúncio.
BLOCK_TEXT_LOGIN = (
    "faça login para continuar",
    "entre para continuar",
    "log in to continue",
    "you must log in",
    "você precisa fazer login",
)
BLOCK_URL_PARTS = ("/checkpoint", "/login", "login.php", "/two_step_verification", "/recover")

JS_INITIAL_BLOCKS = """() => Array.from(
    document.querySelectorAll('script[type="application/json"]'))
    .map(s => s.textContent)
    .filter(t => t && t.includes('search_results_connection'))"""

EMPTY_RESULT_TEXT = (
    "nenhum anúncio",
    "nenhum resultado",
    "no ads match",
    "no results",
    "sem resultados",
)


# --------------------------------------------------------------------------- funções puras


def build_url(
    country: str,
    *,
    term: str | None = None,
    page_id: str | None = None,
    exact_phrase: bool = False,
) -> str:
    """URL da Biblioteca de Anúncios, igual à do spike (por página tem prioridade sobre termo).

    `exact_phrase=True` (plano v5, coleta sensível) busca a frase exata
    (`search_type=keyword_exact_phrase`, termo entre aspas, como a própria Biblioteca faz);
    sem ele, as palavras em qualquer ordem (`keyword_unordered`).
    """
    params: dict[str, str] = {
        "active_status": "active",
        "ad_type": "all",
        "country": country,
        "media_type": "all",
    }
    if page_id:
        params.update({"view_all_page_id": str(page_id), "search_type": "page"})
    elif term and exact_phrase:
        frase = term.strip().strip('"').strip()
        params.update({"q": f'"{frase}"', "search_type": "keyword_exact_phrase"})
    elif term:
        params.update({"q": term, "search_type": "keyword_unordered"})
    else:
        raise ValueError("informe o termo de busca ou o page_id")
    return ADS_LIBRARY_URL + "?" + urlencode(params)


def find_connections(obj: Any, found: list[dict] | None = None) -> list[dict]:
    """Procura, recursivamente, os blocos `search_results_connection` dentro de um JSON qualquer."""
    if found is None:
        found = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == RESULTS_KEY and isinstance(value, dict):
                found.append(value)
            else:
                find_connections(value, found)
    elif isinstance(obj, list):
        for item in obj:
            find_connections(item, found)
    return found


def ads_from_connection(connection: dict) -> list[dict]:
    """Anúncios de uma conexão: `edges[].node.collated_results[]`."""
    ads: list[dict] = []
    for edge in connection.get("edges") or []:
        if not isinstance(edge, dict):
            continue
        node = edge.get("node") or {}
        if not isinstance(node, dict):
            continue
        for ad in node.get("collated_results") or []:
            if isinstance(ad, dict):
                ads.append(ad)
    return ads


def page_info_from_connection(connection: dict) -> dict:
    """`has_next_page` e `end_cursor` da conexão, quando existirem."""
    info = connection.get("page_info")
    if not isinstance(info, dict):
        return {}
    return {k: info[k] for k in ("has_next_page", "end_cursor") if k in info}


def parse_json_documents(text: str) -> list[Any]:
    """Lê o corpo de uma resposta GraphQL: tira `for (;;);`; aceita JSON único ou um por linha."""
    if not isinstance(text, str):
        return []
    body = text.strip()
    if body.startswith(GRAPHQL_PREFIX):
        body = body[len(GRAPHQL_PREFIX) :]
    if not body.strip():
        return []
    try:
        return [json.loads(body)]
    except json.JSONDecodeError:
        pass
    docs: list[Any] = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(GRAPHQL_PREFIX):
            line = line[len(GRAPHQL_PREFIX) :]
        if not line:
            continue
        try:
            docs.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return docs


def extract_ads_from_documents(docs: list[Any]) -> tuple[list[dict], dict]:
    ads: list[dict] = []
    page_info: dict = {}
    for doc in docs:
        for con in find_connections(doc):
            ads.extend(ads_from_connection(con))
            page_info.update(page_info_from_connection(con))
    return ads, page_info


def extract_ads_from_response(text: str) -> tuple[list[dict], dict]:
    """Anúncios brutos e `page_info` de uma resposta GraphQL (texto cru). Inválido -> ([], {})."""
    return extract_ads_from_documents(parse_json_documents(text))


def extract_ads_from_json_blocks(blocks: list[str]) -> tuple[list[dict], dict]:
    """Mesma leitura para os `<script type="application/json">` do HTML inicial."""
    docs: list[Any] = []
    for block in blocks:
        if not isinstance(block, str) or RESULTS_KEY not in block:
            continue
        try:
            docs.append(json.loads(block))
        except json.JSONDecodeError:
            continue
    return extract_ads_from_documents(docs)


def graphql_has_errors(text: str) -> bool:
    """True se a resposta traz `errors` no topo e nenhum bloco de resultados."""
    docs = parse_json_documents(text)
    has_error = any(isinstance(d, dict) and d.get("errors") for d in docs)
    has_results = any(find_connections(d) for d in docs)
    return has_error and not has_results


def update_streak(streak: int, gained: int) -> int:
    """Rolagens seguidas sem anúncio novo."""
    return 0 if gained > 0 else streak + 1


def loop_stop_reason(
    *,
    total: int,
    max_ads: int,
    no_news_streak: int,
    has_next_page: bool | None,
    limit: int = NO_NEWS_LIMIT,
) -> str | None:
    """Motivo para parar de rolar, ou None para continuar.

    `fim_da_lista` (a Meta disse `has_next_page = false`), `max_ads` ou `sem_novidade`
    (N rolagens seguidas sem anúncio novo).
    """
    if has_next_page is False:
        return "fim_da_lista"
    if total >= max_ads:
        return "max_ads"
    if no_news_streak >= limit:
        return "sem_novidade"
    return None


def is_complete(reason: str | None, *, has_next_page: bool | None, truncated: bool) -> bool:
    """`complete` só quando a lista chegou ao fim de verdade (não por `max_ads` nem por tempo)."""
    if truncated:
        return False
    if reason == "fim_da_lista":
        return True
    if reason == "sem_novidade":
        # a Meta ainda dizia que havia mais páginas: provavelmente travou, não acabou
        return has_next_page is not True
    return False


def detect_block_text(text: str | None, ads_seen: int = 0) -> str | None:
    """Frase de bloqueio encontrada no texto visível da página, ou None."""
    if not text:
        return None
    low = text.lower()
    for phrase in BLOCK_TEXT_HARD:
        if phrase in low:
            return phrase
    if ads_seen == 0:
        for phrase in BLOCK_TEXT_LOGIN:
            if phrase in low:
                return phrase
    return None


def detect_block_url(url: str | None) -> str | None:
    """Parte da URL que indica checkpoint/login forçado, ou None."""
    if not url:
        return None
    low = url.lower()
    path = low.split("?", 1)[0]
    for part in BLOCK_URL_PARTS:
        if part in path:
            return part
    return None


def looks_empty(text: str | None) -> bool:
    """A página diz que a busca não tem resultados (não é bloqueio)."""
    low = (text or "").lower()
    if re.search(r"(?<![\d.,])0 resultados", low):
        return True
    return any(phrase in low for phrase in EMPTY_RESULT_TEXT)


def _make_result(**kwargs: Any) -> CollectResult:
    """Cria o `CollectResult` só com os campos que a versão do tipo conhece."""
    names = {f.name for f in dataclasses.fields(CollectResult)}
    return CollectResult(**{k: v for k, v in kwargs.items() if k in names})  # type: ignore[arg-type]


# --------------------------------------------------------------------------- coletor


class MetaBrowserCollector:
    """Coleta anúncios ativos da Biblioteca de Anúncios (deslogado). Implementa `Collector`."""

    def __init__(
        self,
        *,
        headless: bool = True,
        max_minutes: float = MAX_MINUTES,
        debug_dir: str | Path | None = None,
        raw_dump_path: str | Path | None = None,
        user_agent: str | None = None,
    ) -> None:
        self.headless = headless
        self.max_minutes = max_minutes
        self.debug_dir = Path(debug_dir) if debug_dir else _default_debug_dir()
        self.raw_dump_path = Path(raw_dump_path) if raw_dump_path else None
        self.user_agent = user_agent
        self.last_stats: dict[str, Any] = {}

    # API pública (Protocol Collector)

    def collect_keyword(
        self, term: str, country: str, max_ads: int = 3000, *, exact_phrase: bool = False
    ) -> CollectResult:
        rotulo = f"frase exata '{term}'" if exact_phrase else f"termo '{term}'"
        return self._collect(
            build_url(country, term=term, exact_phrase=exact_phrase), country, max_ads, rotulo
        )

    def collect_page(self, page_id: str, country: str, max_ads: int = 3000) -> CollectResult:
        return self._collect(
            build_url(country, page_id=page_id), country, max_ads, f"página {page_id}"
        )

    # internos

    def _save_screenshot(self, page: Any, name: str) -> str | None:
        try:
            self.debug_dir.mkdir(parents=True, exist_ok=True)
            path = self.debug_dir / name
            page.screenshot(path=str(path))
            return str(path)
        except Exception as exc:  # noqa: BLE001
            log.warning("não consegui salvar a captura de tela: %s", exc)
            return None

    def _collect(self, url: str, country: str, max_ads: int, label: str) -> CollectResult:
        started = time.time()
        deadline = started + self.max_minutes * 60
        ads: dict[str, dict] = {}  # dedupe por ad_archive_id, mantém a ordem de chegada
        state: dict[str, Any] = {
            "page_info": {},
            "page_info_seen": [],
            "graphql_responses": 0,
            "graphql_with_ads": 0,
            "graphql_errors": 0,
            "graphql_fail_streak": 0,
            "http_errors": [],
            "got_429": False,
            "raw_saved": False,
        }
        self.last_stats = state

        def add(found: list[dict]) -> int:
            new = 0
            for ad in found:
                key = str(ad.get("ad_archive_id") or "")
                if key and key not in ads:
                    ads[key] = ad
                    new += 1
            return new

        def on_response(resp: Any) -> None:
            try:
                if "/api/graphql" not in resp.url:
                    return
                state["graphql_responses"] += 1
                if resp.status != 200:
                    state["http_errors"].append(resp.status)
                    state["graphql_fail_streak"] += 1
                    if resp.status == 429:
                        state["got_429"] = True
                    return
                state["graphql_fail_streak"] = 0
                body = resp.text()
                if RESULTS_KEY not in body:
                    if graphql_has_errors(body):
                        state["graphql_errors"] += 1
                    return
                found, info = extract_ads_from_response(body)
                if info:
                    state["page_info"].update(info)
                    state["page_info_seen"].append({"origem": "graphql", **info})
                if found:
                    state["graphql_with_ads"] += 1
                add(found)
                if self.raw_dump_path and not state["raw_saved"]:
                    self.raw_dump_path.parent.mkdir(parents=True, exist_ok=True)
                    self.raw_dump_path.write_text(body, encoding="utf-8")
                    state["raw_saved"] = True
            except Exception as exc:  # noqa: BLE001 - nunca derrubar a coleta por causa de uma resposta
                log.debug("falha ao ler resposta GraphQL: %s", exc)

        def blocked_result(reason: str, page: Any) -> CollectResult:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            shot = self._save_screenshot(page, f"block-{stamp}.png") if page is not None else None
            msg = f"Bloqueio detectado ({reason}). Coleta interrompida; não tente de novo agora."
            if shot:
                msg += f" Captura de tela: {shot}"
            log.error(msg)
            state["block_reason"] = reason
            return self._result(ads, max_ads, False, True, msg, state, started)

        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            return self._result(
                ads, max_ads, False, False, f"playwright não instalado: {exc}", state, started
            )

        log.info(
            "Coletando %s (%s), no máximo %d anúncios, %s min",
            label,
            country,
            max_ads,
            self.max_minutes,
        )
        page = None
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    headless=self.headless,
                    args=CHROMIUM_ARGS,  # limita memória do renderer
                )
                try:
                    ua = self.user_agent or (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        f"(KHTML, like Gecko) Chrome/{browser.version} Safari/537.36"
                    )
                    context = browser.new_context(
                        locale="pt-BR",
                        timezone_id=TIMEZONES.get(country.upper(), "America/Sao_Paulo"),
                        viewport={"width": 1366, "height": 900},
                        user_agent=ua,
                    )
                    # imagens/vídeos/fontes não entram na extração (só o JSON do GraphQL);
                    # bloqueá-los evita que o renderer passe de GBs em rolagens longas.
                    context.route(
                        "**/*",
                        lambda route: route.abort()
                        if route.request.resource_type in BLOCKED_RESOURCES
                        else route.continue_(),
                    )
                    page = context.new_page()
                    page.on("response", on_response)

                    resp = page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    status = resp.status if resp else None
                    log.info("Status da página: %s | URL final: %s", status, page.url)
                    if status == 429:
                        return blocked_result("HTTP 429 na página", page)
                    why = detect_block_url(page.url)
                    if why:
                        return blocked_result(f"redirecionado para {why}", page)
                    page.wait_for_timeout(5000)

                    # primeira leva: embutida no HTML
                    blocks = page.evaluate(JS_INITIAL_BLOCKS)
                    if self.raw_dump_path and blocks:
                        html_dump = self.raw_dump_path.with_name(
                            self.raw_dump_path.stem + "-html.json"
                        )
                        html_dump.parent.mkdir(parents=True, exist_ok=True)
                        html_dump.write_text(blocks[0], encoding="utf-8")
                    found, info = extract_ads_from_json_blocks(blocks or [])
                    if info:
                        state["page_info"].update(info)
                        state["page_info_seen"].append({"origem": "html_inicial", **info})
                    n_html = add(found)
                    state["ads_html_inicial"] = n_html
                    log.info("Anúncios no HTML inicial: %d", n_html)

                    if state["got_429"]:
                        return blocked_result("HTTP 429 no GraphQL", page)
                    if not ads:
                        text = _visible_text(page)
                        why = detect_block_text(text, 0) or detect_block_url(page.url)
                        if why:
                            return blocked_result(f"texto/URL de bloqueio: {why}", page)
                        if state["graphql_errors"]:
                            return blocked_result(
                                "resposta GraphQL com erros e nenhum anúncio", page
                            )

                    streak = 0
                    scrolls = 0
                    reason: str | None = None
                    next_log = LOG_EVERY
                    while True:
                        reason = loop_stop_reason(
                            total=len(ads),
                            max_ads=max_ads,
                            no_news_streak=streak,
                            has_next_page=state["page_info"].get("has_next_page"),
                        )
                        if reason:
                            break
                        if time.time() >= deadline:
                            reason = "tempo"
                            break

                        before = len(ads)
                        page.mouse.wheel(0, random.randint(*SCROLL_PX))
                        page.wait_for_timeout(random.randint(*PAUSE_MS))
                        try:  # alguns layouts pedem clique em "Ver mais"
                            button = page.get_by_role("button", name="Ver mais").first
                            if button.is_visible(timeout=500):
                                button.click()
                                page.wait_for_timeout(2000)
                        except Exception:  # noqa: BLE001
                            pass
                        scrolls += 1
                        gained = len(ads) - before
                        streak = update_streak(streak, gained)
                        log.debug("rolagem %d | total %d | +%d", scrolls, len(ads), gained)
                        if len(ads) >= next_log:
                            log.info("Progresso: %d anúncios (%d rolagens)", len(ads), scrolls)
                            while next_log <= len(ads):
                                next_log += LOG_EVERY

                        # sinais de bloqueio
                        if state["got_429"]:
                            return blocked_result("HTTP 429 no GraphQL", page)
                        if state["graphql_fail_streak"] >= GRAPHQL_FAIL_LIMIT:
                            return blocked_result(
                                f"{GRAPHQL_FAIL_LIMIT} respostas GraphQL seguidas com erro HTTP "
                                f"({state['http_errors'][-GRAPHQL_FAIL_LIMIT:]})",
                                page,
                            )
                        why = detect_block_url(page.url)
                        if why:
                            return blocked_result(f"redirecionado para {why}", page)
                        if gained == 0:
                            why = detect_block_text(_visible_text(page), len(ads))
                            if why:
                                return blocked_result(f"texto de bloqueio: {why}", page)
                        if not ads:
                            if state["graphql_errors"]:
                                return blocked_result(
                                    "resposta GraphQL com erros e nenhum anúncio", page
                                )
                            if scrolls >= EMPTY_FIRST_LIMIT:
                                if looks_empty(_visible_text(page)):
                                    reason = "sem_resultados"
                                    break
                                return blocked_result(
                                    f"nenhum anúncio no HTML nem após {EMPTY_FIRST_LIMIT} rolagens",
                                    page,
                                )

                    state["scrolls"] = scrolls
                    state["stop_reason"] = reason
                    truncated = len(ads) > max_ads
                    has_next = state["page_info"].get("has_next_page")
                    complete = is_complete(reason, has_next_page=has_next, truncated=truncated)
                    if reason == "sem_resultados":
                        complete = True
                    error = None
                    if reason == "tempo":
                        error = (
                            f"Tempo máximo de {self.max_minutes:g} min atingido; coleta incompleta."
                        )
                    elif reason == "sem_novidade" and not complete:
                        error = "Sem anúncios novos, mas a Meta indicava mais páginas; incompleta."
                    elif reason == "max_ads":
                        log.info("Limite de %d anúncios atingido", max_ads)
                    return self._result(ads, max_ads, complete, False, error, state, started)
                finally:
                    browser.close()
        except Exception as exc:  # noqa: BLE001
            log.exception("Falha na coleta")
            return self._result(
                ads, max_ads, False, False, f"Falha na coleta: {exc}", state, started
            )

    @staticmethod
    def _result(
        ads: dict[str, dict],
        max_ads: int,
        complete: bool,
        blocked: bool,
        error: str | None,
        state: dict[str, Any],
        started: float,
    ) -> CollectResult:
        out = list(ads.values())[:max_ads]
        state["duration_s"] = round(time.time() - started, 1)
        state["ads_total"] = len(out)
        return _make_result(
            ads=out,
            complete=complete,
            blocked=blocked,
            error=error,
            http_errors=list(state.get("http_errors", [])),
            duration_s=state["duration_s"],
            pages_info={
                "page_info": dict(state.get("page_info", {})),
                "scrolls": state.get("scrolls"),
                "stop_reason": state.get("stop_reason"),
            },
        )


def _visible_text(page: Any) -> str:
    try:
        return page.inner_text("body", timeout=3000)[:20000]
    except Exception:  # noqa: BLE001
        return ""


def _short_info(info: dict) -> dict:
    """`page_info` para o resumo: o cursor vira só o tamanho e o começo."""
    out = dict(info)
    cursor = out.get("end_cursor")
    if isinstance(cursor, str) and len(cursor) > 24:
        out["end_cursor"] = f"{cursor[:12]}...({len(cursor)} car.)"
    return out


def _default_debug_dir() -> Path:
    try:
        from adspy.config import settings

        return Path(settings.media_dir).parent / "debug"
    except Exception:  # noqa: BLE001
        return Path("/data/debug")


# --------------------------------------------------------------------------- linha de comando


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Coleta de teste da Biblioteca de Anúncios (sem login)."
    )
    p.add_argument("--term", help="termo de busca")
    p.add_argument("--page-id", help="page_id de um anunciante (em vez do termo)")
    p.add_argument("--exact", action="store_true", help="busca a frase exata (entre aspas)")
    p.add_argument("--country", default="BR")
    p.add_argument("--max-ads", type=int, default=100)
    p.add_argument("--max-minutes", type=float, default=MAX_MINUTES)
    p.add_argument("--out", help="arquivo .jsonl de saída (um anúncio por linha)")
    p.add_argument("--save-raw", help="salva a primeira resposta GraphQL bruta neste arquivo")
    p.add_argument("--headed", action="store_true", help="mostra a janela do navegador")
    args = p.parse_args(argv)
    if not args.term and not args.page_id:
        p.error("informe --term ou --page-id")

    try:
        from adspy.config import setup_logging

        setup_logging()
    except Exception:  # noqa: BLE001
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    collector = MetaBrowserCollector(
        headless=not args.headed, max_minutes=args.max_minutes, raw_dump_path=args.save_raw
    )
    if args.page_id:
        result = collector.collect_page(args.page_id, args.country, args.max_ads)
    else:
        result = collector.collect_keyword(
            args.term, args.country, args.max_ads, exact_phrase=args.exact
        )

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8") as fh:
            for ad in result.ads:
                fh.write(json.dumps(ad, ensure_ascii=False) + "\n")

    stats = collector.last_stats
    summary = {
        "lidos": len(result.ads),
        "complete": result.complete,
        "blocked": result.blocked,
        "error": result.error,
        "page_info_visto": [_short_info(i) for i in stats.get("page_info_seen", [])],
        "motivo_parada": stats.get("stop_reason"),
        "rolagens": stats.get("scrolls"),
        "ads_html_inicial": stats.get("ads_html_inicial"),
        "respostas_graphql": stats.get("graphql_responses"),
        "respostas_graphql_com_anuncios": stats.get("graphql_with_ads"),
        "http_errors": stats.get("http_errors"),
        "tempo_s": stats.get("duration_s"),
        "arquivo": args.out,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 2 if result.blocked else (0 if result.ads else 1)


if __name__ == "__main__":
    sys.exit(main())
