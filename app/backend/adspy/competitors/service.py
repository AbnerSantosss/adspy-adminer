"""Serviço de concorrentes: entende o que o usuário colou e liga a página ao concorrente.

Tudo aqui é offline: nunca acessa a internet para descobrir o número de uma página.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.jobs import queue
from adspy.jobs.scheduler import utcnow
from adspy.models import Competitor, Page

MSG_ENTRADA_INVALIDA = (
    "Não consegui achar o número da página nesse texto. Informe o número da página, o link da "
    "página com número (facebook.com/profile.php?id=...) ou o link da Biblioteca de Anúncios da "
    "página (com view_all_page_id=...). Link só com o nome da página não dá para resolver sem "
    "acessar a Meta."
)
MANUAL_PRIORITY = 10
INTERVALO_PADRAO_H = 24

_SO_DIGITOS = re.compile(r"^\d{5,25}$")
_ID_NO_CAMINHO = re.compile(r"/(\d{8,25})(?:/|$)")  # ex.: facebook.com/people/Nome/100012345/
_HOSTS_FB = ("facebook.com", "fb.com", "fb.me")


def _is_fb_host(host: str) -> bool:
    host = host.lower().split(":")[0]
    return any(host == h or host.endswith("." + h) for h in _HOSTS_FB)


def parse_page_input(text: str | None) -> str | None:
    """Número da página (texto) a partir do que o usuário colou, ou None se não der.

    Aceita: o número (`123456789`); link da página com id (`facebook.com/profile.php?id=123`,
    `facebook.com/people/Nome/123/`); link da Biblioteca de Anúncios com `view_all_page_id=123`.
    Link da página só com o nome (`facebook.com/NomeDaPagina`) devolve None.
    """
    bruto = (text or "").strip()
    if not bruto:
        return None
    if _SO_DIGITOS.match(bruto):
        return bruto
    url = bruto if "://" in bruto else "https://" + bruto
    try:
        partes = urlparse(url)
    except ValueError:
        return None
    if not partes.hostname or not _is_fb_host(partes.hostname):
        return None
    query = parse_qs(partes.query)
    # `id=` só vale em profile.php; na biblioteca `?id=` é o número de um anúncio, não da página
    chaves = ["view_all_page_id"]
    if partes.path.rstrip("/").endswith("profile.php"):
        chaves.append("id")
    for chave in chaves:
        for valor in query.get(chave, []):
            if _SO_DIGITOS.match(valor.strip()):
                return valor.strip()
    achado = _ID_NO_CAMINHO.search(partes.path)
    if achado:
        return achado.group(1)
    return None


def attach_page(session: Session, competitor: Competitor, page_id_str: str) -> Page:
    """Liga a página ao concorrente como `watch` e enfileira uma coleta manual.

    Cria a página se ainda não existir (nome provisório até a primeira coleta). Não faz commit.
    Se a página já estava ligada a outro concorrente, passa para este.
    """
    agora = utcnow()
    page = session.execute(select(Page).where(Page.page_id == page_id_str)).scalar_one_or_none()
    if page is None:
        page = Page(
            page_id=page_id_str,
            name=f"Página {page_id_str}",
            tracking="watch",
            competitor_id=competitor.id,
            collect_interval_h=INTERVALO_PADRAO_H,
            next_collect_at=agora,
        )
        session.add(page)
    else:
        page.tracking = "watch"
        page.competitor_id = competitor.id
        if page.next_collect_at is None:
            page.next_collect_at = agora
    session.flush()
    queue.enqueue(
        session, "collect", "collect_page", {"page_id": page.id, "manual": True},
        dedupe_key=f"collect_page:{page.id}", priority=MANUAL_PRIORITY,
    )
    return page


def detach_page(page: Page) -> None:
    """Desliga a página do concorrente (deixa de ser acompanhada)."""
    page.competitor_id = None
    page.tracking = "none"
