"""Resumo diário (plano-backend §14): monta, desenha em HTML e envia por e-mail.

- `build_digest` junta só dados que existem no banco (nada é inventado) e `render_html` os
  desenha em português, com estado vazio para cada bloco;
- `send_digest` envia por SMTP quando `SMTP_HOST` e `DIGEST_TO` estão no `.env`; sem SMTP (ou se o
  envio falhar) grava o HTML em `EXPORT_DIR/resumo-AAAA-MM-DD.html`;
- "novos campeões": criativos ativos com o selo Campeão que não estavam na lista guardada no
  último resumo enviado (`digest_known_champions`); sem resumo anterior, os que apareceram nas
  últimas 24 horas. O teste (`test=True`) nunca atualiza essa lista nem o `digest_last_sent_at`.
"""

from __future__ import annotations

import html
import logging
import smtplib
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.jobs.scheduler import _aware, get_setting, get_tz, local_day, set_setting, utcnow
from adspy.models import Competitor, Creative, Page, Product
from adspy.ops.alerts import current_alerts, mask_email

log = logging.getLogger(__name__)

# Padrão de todo e-mail do app: remetente "Adminer Abner" e assunto "[Adminer Abner] <notificação>".
EMAIL_NOME = "Adminer Abner"
EMAIL_PREFIXO = f"[{EMAIL_NOME}]"

LIMITE_LISTA = 10
KNOWN_KEY = "digest_known_champions"
SENT_KEY = "digest_last_sent_at"
CHAMPIONS_KEEP = 2000  # teto da lista guardada, para a setting não crescer sem limite


@dataclass
class CreativeLine:
    id: int
    page: str
    text: str
    active_ads: int
    days: int | None  # dias no ar (None se a data de início é desconhecida)
    score: float


@dataclass
class CompetitorLine:
    name: str
    new: int
    paused: int


@dataclass
class ProductLine:
    id: int
    title: str
    domain: str
    temperature: float
    active_creatives: int
    active_ads: int


@dataclass
class DigestData:
    generated_at: datetime
    day: date
    new_champions: list[CreativeLine] = field(default_factory=list)
    champions_basis: str = "24h"  # "24h" ou "ultimo_resumo"
    rising: list[CreativeLine] = field(default_factory=list)
    competitors: list[CompetitorLine] = field(default_factory=list)
    hot_products: list[ProductLine] = field(default_factory=list)
    alerts: list[dict] = field(default_factory=list)
    champion_ids: list[int] = field(default_factory=list)  # todos os campeões ativos agora

    @property
    def is_empty(self) -> bool:
        return not (
            self.new_champions or self.rising or self.competitors or self.hot_products
        )


# --------------------------------------------------------------------------- montagem


def _line(c: Creative, page_name: str, hoje: date) -> CreativeLine:
    texto = (c.title or c.body_text or "").strip().replace("\n", " ")
    if len(texto) > 90:
        texto = texto[:87].rstrip() + "..."
    return CreativeLine(
        id=c.id,
        page=page_name,
        text=texto or "(anúncio sem texto)",
        active_ads=c.active_ads,
        days=(hoje - c.start_date).days if c.start_date else None,
        score=float(c.score),
    )


def _creatives(session: Session, *where, limit: int | None = None):
    stmt = (
        select(Creative, Page.name)
        .join(Page, Page.id == Creative.page_id)
        .where(Creative.qualified.is_(True), Creative.is_active.is_(True), *where)
        .order_by(Creative.score.desc(), Creative.id)
    )
    if limit:
        stmt = stmt.limit(limit)
    return session.execute(stmt).all()


def _competitor_news(session: Session, agora: datetime, hoje: date) -> list[CompetitorLine]:
    desde = agora - timedelta(hours=24)
    ontem = hoje - timedelta(days=1)
    rows = session.execute(
        select(
            Competitor.name,
            func.count().filter(Creative.first_seen_at >= desde),
            func.count().filter(
                Creative.is_active.is_(False),
                Creative.inactive_since.is_not(None),
                Creative.inactive_since >= ontem,
            ),
        )
        .join(Page, Page.competitor_id == Competitor.id)
        .join(Creative, Creative.page_id == Page.id)
        .group_by(Competitor.id, Competitor.name)
        .order_by(Competitor.name)
    ).all()
    return [CompetitorLine(nome, novos, pausados) for nome, novos, pausados in rows
            if novos or pausados]


def build_digest(session: Session, now: datetime | None = None) -> DigestData:
    """Reúne os dados do resumo (só leitura)."""
    agora = _aware(now or utcnow())
    hoje = local_day(agora)
    conhecidos = get_setting(session, KNOWN_KEY)
    base = "ultimo_resumo" if isinstance(conhecidos, list) else "24h"

    campeoes = _creatives(session, Creative.badge == "campeao")
    ids = [c.id for c, _ in campeoes]
    if base == "ultimo_resumo":
        ja_vistos = {int(i) for i in conhecidos if isinstance(i, int)}
        novos = [(c, p) for c, p in campeoes if c.id not in ja_vistos]
    else:
        corte = agora - timedelta(hours=24)
        novos = [(c, p) for c, p in campeoes if c.first_seen_at >= corte]

    em_alta = _creatives(session, Creative.badge == "ascensao", limit=LIMITE_LISTA)
    quentes = session.execute(
        select(Product)
        .where(Product.hidden.is_(False), Product.temperature > 0)
        .order_by(Product.temperature.desc(), Product.id)
        .limit(LIMITE_LISTA)
    ).scalars()
    return DigestData(
        generated_at=agora,
        day=hoje,
        new_champions=[_line(c, p, hoje) for c, p in novos[:LIMITE_LISTA]],
        champions_basis=base,
        rising=[_line(c, p, hoje) for c, p in em_alta],
        competitors=_competitor_news(session, agora, hoje),
        hot_products=[
            ProductLine(
                id=p.id,
                title=p.title or p.domain,
                domain=p.domain,
                temperature=float(p.temperature),
                active_creatives=p.active_creatives,
                active_ads=p.active_ads,
            )
            for p in quentes
        ],
        alerts=current_alerts(session, agora),
        champion_ids=ids,
    )


# --------------------------------------------------------------------------- HTML

_ESTILO = (
    "body{font-family:Arial,Helvetica,sans-serif;color:#1f2933;max-width:680px;margin:0 auto;"
    "padding:16px}h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:24px 0 8px;"
    "border-bottom:1px solid #d9e0e7;padding-bottom:4px}p.sub{color:#52606d;margin:0}"
    "ul{padding-left:20px;margin:8px 0}li{margin:6px 0}.vazio{color:#7b8794;font-style:italic}"
    ".erro{color:#b42318;font-weight:bold}.aviso{color:#b54708;font-weight:bold}"
    ".meta{color:#52606d;font-size:13px}"
)


def _e(texto: object) -> str:
    return html.escape(str(texto))


def _num(valor: float) -> str:
    return f"{valor:.1f}".replace(".", ",")


def _creative_items(linhas: list[CreativeLine]) -> str:
    itens = []
    for c in linhas:
        dias = f", {c.days} dia(s) no ar" if c.days is not None else ""
        itens.append(
            f"<li><b>{_e(c.page)}</b>: {_e(c.text)}<br>"
            f"<span class=\"meta\">{c.active_ads} anúncio(s) ativo(s){dias}, "
            f"nota {_num(c.score)}</span></li>"
        )
    return "<ul>" + "".join(itens) + "</ul>"


def _section(titulo: str, corpo: str | None, vazio: str) -> str:
    conteudo = corpo if corpo else f"<p class=\"vazio\">{_e(vazio)}</p>"
    return f"<h2>{_e(titulo)}</h2>{conteudo}"


def render_html(data: DigestData) -> str:
    """HTML simples do resumo, em português. Cada bloco vazio explica que não há novidade."""
    dia = data.day.strftime("%d/%m/%Y")
    hora = data.generated_at.astimezone(get_tz()).strftime("%H:%M")
    partes = [
        "<!DOCTYPE html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">",
        f"<title>{EMAIL_PREFIXO} Resumo de {_e(dia)}</title><style>{_ESTILO}</style></head><body>",
        f"<h1>{EMAIL_NOME} · Resumo do dia {_e(dia)}</h1>",
        f"<p class=\"sub\">Gerado às {_e(hora)}. Só aparece o que está no seu banco.</p>",
    ]
    if data.is_empty:
        partes.append(
            "<p class=\"vazio\">Ainda não há campeões, criativos em ascensão, novidades de "
            "concorrentes nem produtos quentes para mostrar. Quando as coletas rodarem, "
            "eles aparecem aqui.</p>"
        )

    base = (
        "desde o último resumo" if data.champions_basis == "ultimo_resumo"
        else "nas últimas 24 horas"
    )
    partes.append(_section(
        f"Novos campeões ({base})",
        _creative_items(data.new_champions) if data.new_champions else None,
        "Nenhum campeão novo.",
    ))
    partes.append(_section(
        "Criativos em ascensão",
        _creative_items(data.rising) if data.rising else None,
        "Nenhum criativo em ascensão agora.",
    ))

    if data.competitors:
        itens = "".join(
            f"<li><b>{_e(c.name)}</b>: {c.new} criativo(s) novo(s), {c.paused} pausado(s)</li>"
            for c in data.competitors
        )
        corpo = f"<ul>{itens}</ul>"
    else:
        corpo = None
    partes.append(_section(
        "Novidades dos concorrentes (últimas 24 horas)", corpo,
        "Nenhum concorrente teve novidade.",
    ))

    if data.hot_products:
        itens = "".join(
            f"<li><b>{_e(p.title)}</b> ({_e(p.domain)})<br><span class=\"meta\">"
            f"temperatura {_num(p.temperature)}, {p.active_creatives} criativo(s) e "
            f"{p.active_ads} anúncio(s) ativo(s)</span></li>"
            for p in data.hot_products
        )
        corpo = f"<ol>{itens}</ol>"
    else:
        corpo = None
    partes.append(_section("Os 10 produtos mais quentes", corpo, "Nenhum produto quente ainda."))

    if data.alerts:
        itens = "".join(
            f"<li><span class=\"{_e(a['level'])}\">"
            f"{'Erro' if a['level'] == 'erro' else 'Aviso'}:</span> {_e(a['message'])}</li>"
            for a in data.alerts
        )
        corpo = f"<ul>{itens}</ul>"
    else:
        corpo = "<p>Nenhum aviso. O sistema está funcionando normalmente.</p>"
    partes.append(_section("Saúde do sistema", corpo, ""))
    partes.append("</body></html>")
    return "".join(partes)


# --------------------------------------------------------------------------- envio


def _recipients() -> list[str]:
    return [a.strip() for a in settings.digest_to.split(",") if a.strip()]


def assunto_email(notificacao: str, *, test: bool = False) -> str:
    """Padrão de todo e-mail do app: `[Adminer Abner] <notificação>`; teste ganha `[Teste]`."""
    teste = "[Teste] " if test else ""
    return f"{EMAIL_PREFIXO} {teste}{notificacao.strip()}"


def _send_smtp(subject: str, body_html: str) -> None:
    """Envia por SMTP (STARTTLS na 587, SSL direto na 465). Levanta exceção se falhar."""
    destinos = _recipients()
    remetente = settings.smtp_user if "@" in settings.smtp_user else destinos[0]
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((EMAIL_NOME, remetente))
    msg["To"] = ", ".join(destinos)
    msg.set_content("Seu leitor de e-mail não mostra HTML. Abra o resumo em um leitor que mostre.")
    msg.add_alternative(body_html, subtype="html")
    porta = settings.smtp_port
    if porta == 465:
        servidor = smtplib.SMTP_SSL(settings.smtp_host, porta, timeout=30)
    else:
        servidor = smtplib.SMTP(settings.smtp_host, porta, timeout=30)
    with servidor:
        if porta == 587:
            servidor.starttls()
        if settings.smtp_user and settings.smtp_password:
            servidor.login(settings.smtp_user, settings.smtp_password)
        servidor.send_message(msg)


def _write_file(day: date, body_html: str) -> str:
    pasta = Path(settings.export_dir)
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"resumo-{day:%Y-%m-%d}.html"
    destino.write_text(body_html, encoding="utf-8")
    return str(destino)


def send_digest(
    session: Session, *, now: datetime | None = None, test: bool = False
) -> dict:
    """Monta e envia o resumo. Devolve `{"sent", "path", "message"}`. Não faz commit.

    Falha de envio nunca levanta: o resumo é gravado em arquivo e a mensagem explica.
    """
    agora = _aware(now or utcnow())
    dados = build_digest(session, agora)
    corpo = render_html(dados)
    assunto = assunto_email(f"Resumo de {dados.day:%d/%m/%Y}", test=test)

    if not settings.smtp_enabled:
        caminho = _write_file(dados.day, corpo)
        return {
            "sent": False,
            "path": caminho,
            "message": f"SMTP não configurado; resumo gravado em {caminho}",
        }
    try:
        _send_smtp(assunto, corpo)
    except Exception as exc:  # qualquer falha de rede/autenticação: não derruba a tarefa
        log.error("Falha ao enviar o resumo diário por e-mail: %s", exc)
        caminho = _write_file(dados.day, corpo)
        return {
            "sent": False,
            "path": caminho,
            "message": f"Não foi possível enviar o e-mail ({exc}); resumo gravado em {caminho}",
        }
    log.info("Resumo diário enviado para %s", mask_email(settings.digest_to))
    if not test:
        set_setting(session, SENT_KEY, agora.isoformat())
        set_setting(session, KNOWN_KEY, dados.champion_ids[:CHAMPIONS_KEEP])
    return {
        "sent": True,
        "path": None,
        "message": f"Resumo enviado para {mask_email(settings.digest_to)}.",
    }
