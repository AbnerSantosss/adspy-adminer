"""Resumo diário (ops/digest.py). O SMTP é sempre falso: nenhum e-mail real sai daqui."""

from __future__ import annotations

import smtplib
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from adspy.config import settings
from adspy.jobs.handlers import HANDLERS
from adspy.jobs.scheduler import get_setting, set_setting
from adspy.models import Competitor, Creative, Job, Page, Product
from adspy.ops import digest

# 12:00 UTC = 09:00 em São Paulo
AGORA = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)


class SMTPFalso:
    """Substitui `smtplib.SMTP` e `smtplib.SMTP_SSL`; guarda tudo em `enviados`."""

    enviados: list = []
    iniciou_tls = 0
    logins: list = []
    falhar_com: Exception | None = None
    criados: list = []

    def __init__(self, host, port, timeout=None):
        self.host, self.port = host, port
        SMTPFalso.criados.append((type(self).__name__, host, port))
        if SMTPFalso.falhar_com is not None:
            raise SMTPFalso.falhar_com

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self):
        SMTPFalso.iniciou_tls += 1

    def login(self, user, senha):
        SMTPFalso.logins.append((user, senha))

    def send_message(self, msg):
        SMTPFalso.enviados.append(msg)


class SMTPFalsoSSL(SMTPFalso):
    pass


@pytest.fixture(autouse=True)
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "tz", "America/Sao_Paulo")
    monkeypatch.setattr(settings, "export_dir", str(tmp_path / "export"))
    monkeypatch.setattr(settings, "backup_dir", str(tmp_path / "backups"))
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "smtp_user", "")
    monkeypatch.setattr(settings, "smtp_password", "")
    monkeypatch.setattr(settings, "digest_to", "")
    SMTPFalso.enviados, SMTPFalso.logins, SMTPFalso.criados = [], [], []
    SMTPFalso.iniciou_tls, SMTPFalso.falhar_com = 0, None
    monkeypatch.setattr(smtplib, "SMTP", SMTPFalso)
    monkeypatch.setattr(smtplib, "SMTP_SSL", SMTPFalsoSSL)


@pytest.fixture
def com_smtp(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.exemplo.test")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_user", "avisos@exemplo.test")
    monkeypatch.setattr(settings, "smtp_password", "senha-de-teste")
    monkeypatch.setattr(settings, "digest_to", "bia@hotmail.com")


_n = 0


def _criativo(s, pagina, **kw) -> Creative:
    global _n
    _n += 1
    dados = {
        "creative_key": f"dg{_n}", "page_id": pagina.id, "display_format": "video",
        "destination": "site", "qualified": True, "is_active": True, "badge": "campeao",
        "score": Decimal("88.5"), "active_ads": 3, "title": "Frete grátis hoje",
        "start_date": date(2026, 9, 25), "first_seen_at": AGORA - timedelta(hours=2),
    }
    dados.update(kw)
    c = Creative(**dados)
    s.add(c)
    s.flush()
    return c


def _pagina(s, nome="Loja Alfa", **kw) -> Page:
    p = Page(page_id=f"p{nome}", name=nome, **kw)
    s.add(p)
    s.flush()
    return p


# ------------------------------------------------------------------ montagem


def test_estado_vazio_nao_inventa_nada(db_session):
    dados = digest.build_digest(db_session, AGORA)
    assert dados.is_empty
    assert dados.new_champions == [] and dados.rising == []
    assert dados.competitors == [] and dados.hot_products == []
    html = digest.render_html(dados)
    assert "Ainda não há campeões" in html
    assert "Nenhum campeão novo." in html
    assert "Nenhum criativo em ascensão agora." in html
    assert "Nenhum concorrente teve novidade." in html
    assert "Nenhum produto quente ainda." in html
    assert "Nenhum aviso. O sistema está funcionando normalmente." in html


def test_novos_campeoes_sem_resumo_anterior_usa_as_ultimas_24h(db_session):
    p = _pagina(db_session)
    novo = _criativo(db_session, p, title="Campeão novo")
    _criativo(db_session, p, title="Campeão velho", first_seen_at=AGORA - timedelta(days=3))
    db_session.commit()
    dados = digest.build_digest(db_session, AGORA)
    assert dados.champions_basis == "24h"
    assert [c.id for c in dados.new_champions] == [novo.id]
    assert len(dados.champion_ids) == 2  # os dois são campeões ativos


def test_novos_campeoes_desde_o_ultimo_resumo(db_session):
    p = _pagina(db_session)
    antigo = _criativo(db_session, p, title="Já avisado", first_seen_at=AGORA - timedelta(hours=1))
    novo = _criativo(db_session, p, title="Novo de verdade")
    set_setting(db_session, digest.KNOWN_KEY, [antigo.id])
    db_session.commit()
    dados = digest.build_digest(db_session, AGORA)
    assert dados.champions_basis == "ultimo_resumo"
    assert [c.id for c in dados.new_champions] == [novo.id]
    assert "desde o último resumo" in digest.render_html(dados)


def test_so_entram_criativos_ativos_e_qualificados(db_session):
    p = _pagina(db_session)
    _criativo(db_session, p, is_active=False)
    _criativo(db_session, p, qualified=False)
    _criativo(db_session, p, badge="teste")
    db_session.commit()
    assert digest.build_digest(db_session, AGORA).new_champions == []


def test_em_ascensao_e_produtos_quentes(db_session):
    p = _pagina(db_session)
    _criativo(db_session, p, badge="ascensao", title="Subindo rápido", score=Decimal("61"))
    db_session.add_all([
        Product(product_key="k1", domain="quente.com.br", title="Produto Quente",
                temperature=Decimal("80"), active_creatives=4, active_ads=9),
        Product(product_key="k2", domain="frio.com.br", temperature=Decimal("0")),
        Product(product_key="k3", domain="escondido.com.br", temperature=Decimal("95"),
                hidden=True),
    ])
    db_session.commit()
    dados = digest.build_digest(db_session, AGORA)
    assert [c.text for c in dados.rising] == ["Subindo rápido"]
    assert [p.domain for p in dados.hot_products] == ["quente.com.br"]
    html = digest.render_html(dados)
    assert "Subindo rápido" in html and "Produto Quente" in html and "quente.com.br" in html
    assert "frio.com.br" not in html and "escondido.com.br" not in html


def test_novidades_dos_concorrentes(db_session):
    conc = Competitor(name="Rival Um")
    sem_novidade = Competitor(name="Rival Parado")
    db_session.add_all([conc, sem_novidade])
    db_session.flush()
    p = _pagina(db_session, "Página do Rival", competitor_id=conc.id)
    p2 = _pagina(db_session, "Página Parada", competitor_id=sem_novidade.id)
    _criativo(db_session, p, badge="teste")  # novo nas últimas 24 h
    _criativo(db_session, p, badge="teste", is_active=False,
              inactive_since=date(2026, 10, 4), first_seen_at=AGORA - timedelta(days=9))
    _criativo(db_session, p2, badge="teste", first_seen_at=AGORA - timedelta(days=9))
    db_session.commit()
    dados = digest.build_digest(db_session, AGORA)
    assert [(c.name, c.new, c.paused) for c in dados.competitors] == [("Rival Um", 1, 1)]
    assert "<b>Rival Um</b>: 1 criativo(s) novo(s), 1 pausado(s)" in digest.render_html(dados)


def test_lista_limitada_a_10_e_texto_comprido_cortado(db_session):
    p = _pagina(db_session)
    for i in range(14):
        _criativo(db_session, p, title="T" * 200 if i == 0 else f"Campeão {i}",
                  score=Decimal(100 - i))
    db_session.commit()
    dados = digest.build_digest(db_session, AGORA)
    assert len(dados.new_champions) == 10
    assert len(dados.champion_ids) == 14
    assert dados.new_champions[0].text.endswith("...") and len(dados.new_champions[0].text) <= 90


def test_html_escapa_texto_de_anuncio(db_session):
    p = _pagina(db_session, "Loja <b>x</b>")
    _criativo(db_session, p, title="<script>alert(1)</script>")
    db_session.commit()
    html = digest.render_html(digest.build_digest(db_session, AGORA))
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "Loja &lt;b&gt;x&lt;/b&gt;" in html


def test_html_em_portugues_com_data_e_hora_locais(db_session):
    html = digest.render_html(digest.build_digest(db_session, AGORA))
    assert html.startswith("<!DOCTYPE html><html lang=\"pt-BR\">")
    assert "Resumo do dia 05/10/2026" in html
    assert "Gerado às 09:00" in html
    for palavra in ("Novos campeões", "Criativos em ascensão", "Novidades dos concorrentes",
                    "Os 10 produtos mais quentes", "Saúde do sistema"):
        assert palavra in html
    for ingles in ("Champions", "Rising", "Competitors", "Hot products", "Health"):
        assert ingles not in html


def test_avisos_de_saude_aparecem_no_resumo(db_session):
    db_session.add(Job(queue="enrich", kind="enrich_landing", status="failed",
                       finished_at=AGORA - timedelta(hours=1)))
    db_session.commit()
    html = digest.render_html(digest.build_digest(db_session, AGORA))
    assert "tarefa(s) com falha nas últimas 24 horas" in html
    assert "Aviso:" in html


# ------------------------------------------------------------------ envio


def test_sem_smtp_grava_arquivo_e_nao_conecta(db_session, tmp_path):
    r = digest.send_digest(db_session, now=AGORA)
    esperado = tmp_path / "export" / "resumo-2026-10-05.html"
    assert r["sent"] is False and r["path"] == str(esperado)
    assert r["message"] == f"SMTP não configurado; resumo gravado em {esperado}"
    assert "Resumo do dia 05/10/2026" in esperado.read_text(encoding="utf-8")
    assert SMTPFalso.criados == []
    assert get_setting(db_session, digest.SENT_KEY) is None


def test_so_host_sem_destinatario_tambem_nao_envia(db_session, monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.exemplo.test")
    r = digest.send_digest(db_session, now=AGORA)
    assert r["sent"] is False and SMTPFalso.criados == []


def test_com_smtp_envia_e_guarda_marcadores(db_session, com_smtp):
    p = _pagina(db_session)
    c = _criativo(db_session, p, title="Campeão do dia")
    db_session.commit()
    r = digest.send_digest(db_session, now=AGORA)
    assert r == {"sent": True, "path": None, "message": "Resumo enviado para b***@hotmail.com."}
    assert SMTPFalso.criados == [("SMTPFalso", "smtp.exemplo.test", 587)]
    assert SMTPFalso.iniciou_tls == 1
    assert SMTPFalso.logins == [("avisos@exemplo.test", "senha-de-teste")]
    msg = SMTPFalso.enviados[0]
    assert msg["To"] == "bia@hotmail.com"
    assert msg["From"] == "Adminer Abner <avisos@exemplo.test>"
    assert msg["Subject"] == "[Adminer Abner] Resumo de 05/10/2026"
    corpo = msg.get_body(preferencelist=("html",)).get_content()
    assert "Campeão do dia" in corpo
    assert get_setting(db_session, digest.SENT_KEY) == AGORA.isoformat()
    assert get_setting(db_session, digest.KNOWN_KEY) == [c.id]


def test_porta_465_usa_ssl_direto_sem_starttls(db_session, com_smtp, monkeypatch):
    monkeypatch.setattr(settings, "smtp_port", 465)
    digest.send_digest(db_session, now=AGORA)
    assert SMTPFalso.criados == [("SMTPFalsoSSL", "smtp.exemplo.test", 465)]
    assert SMTPFalso.iniciou_tls == 0


def test_varios_destinatarios_e_remetente_sem_arroba(db_session, com_smtp, monkeypatch):
    monkeypatch.setattr(settings, "digest_to", "a@x.com, b@y.com")
    monkeypatch.setattr(settings, "smtp_user", "usuario-sem-arroba")
    digest.send_digest(db_session, now=AGORA)
    msg = SMTPFalso.enviados[0]
    assert msg["To"] == "a@x.com, b@y.com"
    assert msg["From"] == "Adminer Abner <a@x.com>"


def test_falha_de_envio_nao_levanta_grava_arquivo_e_nao_marca_como_enviado(
    db_session, com_smtp, tmp_path
):
    SMTPFalso.falhar_com = smtplib.SMTPAuthenticationError(535, b"senha errada")
    r = digest.send_digest(db_session, now=AGORA)
    esperado = tmp_path / "export" / "resumo-2026-10-05.html"
    assert r["sent"] is False and r["path"] == str(esperado)
    assert r["message"].startswith("Não foi possível enviar o e-mail (")
    assert esperado.exists()
    assert get_setting(db_session, digest.SENT_KEY) is None
    assert get_setting(db_session, digest.KNOWN_KEY) is None


def test_teste_envia_mas_nao_atualiza_ultimo_envio_nem_campeoes(db_session, com_smtp):
    p = _pagina(db_session)
    _criativo(db_session, p)
    db_session.commit()
    r = digest.send_digest(db_session, now=AGORA, test=True)
    assert r["sent"] is True
    assert SMTPFalso.enviados[0]["Subject"] == "[Adminer Abner] [Teste] Resumo de 05/10/2026"
    assert get_setting(db_session, digest.SENT_KEY) is None
    assert get_setting(db_session, digest.KNOWN_KEY) is None


def test_assunto_padrao_de_todo_email():
    assert digest.assunto_email("Resumo de 05/10/2026") == "[Adminer Abner] Resumo de 05/10/2026"
    assert digest.assunto_email("  Aviso  ", test=True) == "[Adminer Abner] [Teste] Aviso"


def test_segundo_resumo_so_traz_o_que_apareceu_depois(db_session, com_smtp):
    p = _pagina(db_session)
    primeiro = _criativo(db_session, p, title="Primeiro campeão")
    db_session.commit()
    digest.send_digest(db_session, now=AGORA)
    db_session.commit()
    segundo = _criativo(db_session, p, title="Segundo campeão", first_seen_at=AGORA)
    db_session.commit()
    dados = digest.build_digest(db_session, AGORA + timedelta(days=1))
    assert [c.id for c in dados.new_champions] == [segundo.id]
    assert primeiro.id in dados.champion_ids


def test_lista_guardada_tem_teto(db_session, com_smtp, monkeypatch):
    monkeypatch.setattr(digest, "CHAMPIONS_KEEP", 2)
    p = _pagina(db_session)
    for _ in range(4):
        _criativo(db_session, p)
    db_session.commit()
    digest.send_digest(db_session, now=AGORA)
    assert len(get_setting(db_session, digest.KNOWN_KEY)) == 2


# ------------------------------------------------------------------ tarefa send_digest


def test_tarefa_send_digest_registrada_e_grava_arquivo_sem_smtp(db_session, tmp_path):
    import adspy.ops.tasks  # noqa: F401

    assert "send_digest" in HANDLERS
    HANDLERS["send_digest"](db_session, {})
    arquivos = list((tmp_path / "export").glob("resumo-*.html"))
    assert len(arquivos) == 1


def test_mensagem_devolvida_nunca_traz_o_endereco_inteiro(db_session, com_smtp):
    r = digest.send_digest(db_session, now=AGORA)
    assert "bia@hotmail.com" not in r["message"]
