"""API de execuções, opções de filtro (meta) e saúde."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from adspy.models import (
    CollectRun,
    Creative,
    Job,
    Keyword,
    LandingPage,
    MediaAsset,
    Page,
    Product,
    Setting,
)

AGORA = datetime(2026, 10, 1, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def pastas_isoladas(tmp_path, monkeypatch):
    """O health mede as pastas de exportação e de backup: aqui elas são pastas vazias de teste."""
    from adspy.config import settings

    monkeypatch.setattr(settings, "backup_dir", str(tmp_path / "backups"))
    monkeypatch.setattr(settings, "export_dir", str(tmp_path / "export"))
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "digest_to", "")


def make_run(db, minutos_atras=0, **kw) -> CollectRun:
    dados = {"kind": "keyword", "country": "BR", "status": "ok"}
    dados.update(kw)
    inicio = datetime.now(UTC) - timedelta(minutes=minutos_atras)
    dados.setdefault("started_at", inicio)
    if dados["status"] != "running":
        dados.setdefault("finished_at", inicio + timedelta(seconds=30))
    r = CollectRun(**dados)
    db.add(r)
    db.flush()
    return r


# ------------------------------------------------------------------ runs


def test_runs_vazio(client):
    assert client.get("/api/runs").json() == {"items": [], "total": 0, "page": 1, "page_size": 40}


def test_runs_ordem_campos_e_nomes(client, db_session):
    k = Keyword(term="frete grátis", country="BR", language="pt")
    p = Page(page_id="999", name="Varejo Original")
    db_session.add_all([k, p])
    db_session.flush()
    velha = make_run(db_session, 120, keyword_id=k.id, ads_seen=100, ads_new=40, ads_qualified=12)
    nova = make_run(db_session, 5, kind="page", page_id=p.id, complete=True, status="partial",
                    error="Só viu 40%")
    db_session.commit()

    data = client.get("/api/runs").json()
    assert data["total"] == 2
    assert [i["id"] for i in data["items"]] == [nova.id, velha.id]  # mais recente primeiro
    n, v = data["items"]
    assert (n["kind"], n["page_id"], n["page_name"], n["keyword_term"]) == (
        "page", p.id, "Varejo Original", None
    )
    assert (n["status"], n["complete"], n["error"]) == ("partial", True, "Só viu 40%")
    assert (v["keyword_id"], v["keyword_term"], v["page_name"]) == (k.id, "frete grátis", None)
    assert (v["ads_seen"], v["ads_new"], v["ads_qualified"], v["country"]) == (100, 40, 12, "BR")
    for campo in ("id", "started_at", "finished_at"):
        assert campo in v


def test_runs_filtros_e_paginacao(client, db_session):
    for i in range(5):
        make_run(db_session, i, kind="keyword", status="ok")
    erro = make_run(db_session, 10, kind="page", status="error")
    db_session.commit()
    assert [i["id"] for i in client.get("/api/runs?kind=page").json()["items"]] == [erro.id]
    assert client.get("/api/runs?status=ok").json()["total"] == 5
    assert client.get("/api/runs?kind=page&status=ok").json()["total"] == 0
    p2 = client.get("/api/runs?page_size=2&page=2").json()
    assert (p2["total"], p2["page"], p2["page_size"], len(p2["items"])) == (6, 2, 2, 2)
    assert client.get("/api/runs?page_size=101").status_code == 422


def test_runs_de_palavra_apagada_continuam_na_lista(client, db_session):
    k = Keyword(term="x", country="BR", language="pt")
    db_session.add(k)
    db_session.flush()
    make_run(db_session, keyword_id=k.id)
    db_session.commit()
    client.delete(f"/api/keywords/{k.id}")
    item = client.get("/api/runs").json()["items"][0]
    assert item["keyword_id"] is None and item["keyword_term"] is None


# ------------------------------------------------------------------ meta

MERCADOS = [
    "BR", "US", "MX", "CO", "CL", "PE", "AR", "PT", "ES", "IT", "DE", "FR", "CA", "GB", "AU",
]


def test_meta_options_com_banco_vazio(client):
    data = client.get("/api/meta/options").json()
    # os 15 mercados aparecem sempre, mesmo sem nenhum criativo coletado
    assert data["countries"] == MERCADOS and data["formats"] == []
    assert [m["code"] for m in data["markets"]] == MERCADOS
    assert all(m["active_creatives"] == 0 for m in data["markets"])
    assert data["badges"] == ["campeao", "ascensao", "validado", "teste", "ex_campeao"]
    assert data["destinations"] == ["site", "whatsapp", "social", "app", "marketplace",
                                    "sem_link"]
    sorts = {s["value"]: s["label"] for s in data["sorts"]}
    assert sorts == {
        "score": "Mais pontuados",
        "newest": "Mais recentes",
        "days": "Mais tempo ativo",
        "active_ads": "Mais variações",
        "replicas": "Mais copiados",
        "growth": "Maior crescimento",
        "impressions": "Mais impressões",
        "eu_reach": "Maior alcance na Europa",
    }
    assert data["destination_labels"]["whatsapp"] == "WhatsApp"
    assert data["badge_labels"]["campeao"] == "Campeão"
    for chave in ("checkouts", "info_platforms", "store_platforms", "vsl_players", "niches",
                  "ctas"):
        assert data[chave] == []
    assert [b["value"] for b in data["bands"]] == [
        "teste", "aquecendo", "muito_quente", "fervendo",
    ]
    assert {b["value"]: b["label"] for b in data["bands"]}["muito_quente"] == "Muito quente"
    assert [s["value"] for s in data["product_sorts"]] == [
        "temperature", "active_ads", "active_creatives", "growth", "newest",
    ]


def test_meta_options_com_dados(client, db_session):
    pagina = Page(page_id="1", name="L")
    db_session.add_all([
        pagina,
        Keyword(term="a", country="MX", language="es", niche="pet"),
        Keyword(term="b", country="BR", language="pt", niche="casa"),
        Keyword(term="c", country="BR", language="pt", niche=None),
        LandingPage(url_key="a/1", first_url="https://a/1", domain="a", checkout="Yampi",
                    store_platform="Shopify"),
        LandingPage(url_key="b/1", first_url="https://b/1", domain="b", checkout="Yampi",
                    info_platform="Kiwify", vsl_player="VTurb"),
    ])
    db_session.flush()
    for i, (pais, formato, cta) in enumerate([
        (["BR", "US"], "video", "Comprar agora"),
        (["BR"], "image", "Comprar agora"),
        (["PT"], "video", "Saiba mais"),
    ]):
        db_session.add(Creative(creative_key=f"k{i}", page_id=pagina.id, display_format=formato,
                                destination="site", qualified=True, countries=pais,
                                cta_text=cta))
    db_session.commit()
    d = client.get("/api/meta/options").json()
    assert d["countries"] == MERCADOS  # lista fixa de mercados, na ordem de prioridade
    assert d["formats"] == ["image", "video"]
    db_session.add(Product(product_key="x/1", domain="x", niche="moda"))
    db_session.commit()
    d = client.get("/api/meta/options").json()
    # "pet" já faz parte da taxonomia (niche_topics); em "niches" ficam só os gravados à mão
    assert d["niches"] == ["casa", "moda"]
    assert "pet" in {t["value"] for t in d["niche_topics"]}
    assert d["checkouts"] == ["Yampi"]
    assert d["info_platforms"] == ["Kiwify"]
    assert d["store_platforms"] == ["Shopify"]
    assert d["vsl_players"] == ["VTurb"]
    assert d["ctas"] == ["Comprar agora", "Saiba mais"]  # mais usados primeiro


# ------------------------------------------------------------------ health


def test_health_banco_vazio(client):
    d = client.get("/api/health").json()
    ai, paths = d.pop("ai"), d.pop("paths")
    budget, disk = d.pop("budget"), d.pop("disk")
    backup, digest = d.pop("backup"), d.pop("digest")
    assert d == {
        "status": "ok", "db": True, "last_collect_at": None, "last_collect_status": None,
        "collect_paused_until": None, "failing_streak": 0, "pending_jobs": {}, "failed_jobs": {},
        "disk_usage_gb": 0.0, "detail": None, "error_rate_7d": 0.0, "runs_7d": 0,
        "smtp_enabled": False, "alerts": [], "failed_landings": 0,
    }
    assert set(budget) == {"used", "limit", "window"} and budget["used"] == 0
    assert set(disk) == {"media_gb", "export_gb", "backups_gb", "limit_gb"}
    assert disk["backups_gb"] == 0 and disk["export_gb"] == 0
    assert backup["count"] == 0 and backup["last_at"] is None and backup["dir"].endswith("backups")
    assert digest["to_masked"] is None and digest["last_sent_at"] is None
    assert digest["time"] == "08:00"
    assert set(ai) == {
        "enabled", "provider", "key_source", "model", "spent_month_usd", "cap_usd",
            "cap_reached",
    }
    assert ai["spent_month_usd"] == 0 and ai["cap_usd"] == 5 and ai["cap_reached"] is False
    assert set(paths) == {"media_dir", "export_dir", "models_dir"}


def test_health_ia_liga_e_desliga_pela_chave_e_mostra_o_teto(client, monkeypatch):
    from adspy.modeling import llm

    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    assert client.get("/api/health").json()["ai"]["enabled"] is False
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "sk-chave-de-teste-0000")
    ai = client.get("/api/health").json()["ai"]
    assert ai["enabled"] is True and ai["model"] == llm.model_name()
    assert "sk-chave-de-teste-0000" not in client.get("/api/health").text


def test_health_uso_de_disco_em_gb(client, db_session):
    pagina = Page(page_id="9", name="L")
    db_session.add(pagina)
    db_session.flush()
    c = Creative(creative_key="d1", page_id=pagina.id, display_format="video",
                 destination="site", qualified=True)
    db_session.add(c)
    db_session.flush()
    db_session.add(MediaAsset(creative_id=c.id, kind="video", position=0, status="ok",
                              path="1/1/video-0.mp4", bytes=3 * 1024**3))
    db_session.commit()
    assert client.get("/api/health").json()["disk_usage_gb"] == 3.0


def test_health_ultima_coleta_e_sequencia_de_falhas(client, db_session):
    make_run(db_session, 400, status="ok")
    make_run(db_session, 300, status="error")
    make_run(db_session, 200, status="blocked")
    make_run(db_session, 100, status="error")
    make_run(db_session, 1, status="running")  # em andamento não conta nem quebra a sequência
    db_session.commit()
    d = client.get("/api/health").json()
    assert d["failing_streak"] == 3
    assert d["last_collect_status"] == "error"
    assert d["status"] == "degraded"
    assert d["last_collect_at"] is not None


def test_health_sequencia_zera_apos_sucesso(client, db_session):
    make_run(db_session, 300, status="error")
    make_run(db_session, 200, status="error")
    make_run(db_session, 100, status="ok")
    db_session.commit()
    d = client.get("/api/health").json()
    assert d["failing_streak"] == 0
    assert d["last_collect_status"] == "ok"
    assert d["status"] == "ok"


def test_health_pausa_de_coleta(client, db_session):
    futuro = (datetime.now(UTC) + timedelta(hours=5)).isoformat()
    db_session.add(Setting(key="collect_paused_until", value=futuro))
    db_session.commit()
    d = client.get("/api/health").json()
    assert d["collect_paused_until"] is not None
    assert datetime.fromisoformat(d["collect_paused_until"]) > datetime.now(UTC)
    assert d["status"] == "degraded"


def test_health_pausa_ja_vencida_ou_ilegivel_nao_degrada(client, db_session):
    db_session.add(Setting(key="collect_paused_until",
                           value=(datetime.now(UTC) - timedelta(hours=1)).isoformat()))
    db_session.commit()
    assert client.get("/api/health").json()["status"] == "ok"
    setting = db_session.get(Setting, "collect_paused_until")
    setting.value = "não é data"
    db_session.commit()
    d = client.get("/api/health").json()
    assert d["collect_paused_until"] is None and d["status"] == "ok"


def test_health_contagem_de_tarefas_por_fila(client, db_session):
    agora = datetime.now(UTC)
    db_session.add_all([
        Job(queue="media", kind="fetch_thumb", status="pending"),
        Job(queue="media", kind="fetch_thumb", status="pending"),
        Job(queue="collect", kind="collect_keyword", status="pending"),
        Job(queue="media", kind="fetch_thumb", status="running"),
        Job(queue="enrich", kind="enrich_landing", status="done", finished_at=agora),
        Job(queue="enrich", kind="enrich_landing", status="failed", finished_at=agora),
        Job(queue="media", kind="fetch_thumb", status="failed",
            finished_at=agora - timedelta(days=3)),  # falha antiga fora da janela de 24 h
    ])
    db_session.commit()
    d = client.get("/api/health").json()
    assert d["pending_jobs"] == {"collect": 1, "media": 2}
    assert d["failed_jobs"] == {"enrich": 1}
    assert d["status"] == "degraded"


def test_health_banco_fora_do_ar(client, db_session, monkeypatch):
    def quebra(*a, **k):
        raise RuntimeError("banco caiu")

    monkeypatch.setattr(db_session, "execute", quebra)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    d = resp.json()
    assert d["status"] == "down" and d["db"] is False
    assert d["detail"] == "Banco de dados indisponível."


def test_health_taxa_de_erro_de_7_dias(client, db_session):
    make_run(db_session, 60, status="ok")
    make_run(db_session, 50, status="ok")
    make_run(db_session, 40, status="error")
    make_run(db_session, 30, status="blocked")
    make_run(db_session, 5, status="running")  # em andamento não entra na conta
    make_run(db_session, 60 * 24 * 9, status="error")  # fora da janela de 7 dias
    db_session.commit()
    d = client.get("/api/health").json()
    assert d["runs_7d"] == 4
    assert d["error_rate_7d"] == 0.5


def test_health_alerta_de_coleta_falhando_so_com_3_falhas_e_vira_degradado(client, db_session):
    make_run(db_session, 300, status="error")
    make_run(db_session, 200, status="error")
    db_session.commit()
    assert client.get("/api/health").json()["alerts"] == []
    make_run(db_session, 100, status="blocked")
    db_session.commit()
    d = client.get("/api/health").json()
    assert d["status"] == "degraded"
    erro = [a for a in d["alerts"] if a["code"] == "coleta_falhando"]
    assert len(erro) == 1 and erro[0]["level"] == "erro"
    assert "3 vezes seguidas" in erro[0]["message"]


def test_health_orcamento_vem_da_tabela_settings(client, db_session):
    db_session.add_all([
        Setting(key="collect_daily_ad_budget", value=123),
        Setting(key="collect_window", value="01:00-05:00"),
    ])
    db_session.commit()
    b = client.get("/api/health").json()["budget"]
    assert (b["limit"], b["window"]) == (123, "01:00-05:00")


def test_health_aviso_de_orcamento_esgotado(client, db_session):
    db_session.add(Setting(key="collect_daily_ad_budget", value=50))
    make_run(db_session, 10, ads_seen=80)
    db_session.commit()
    d = client.get("/api/health").json()
    assert d["budget"]["used"] == 80
    aviso = [a for a in d["alerts"] if a["code"] == "orcamento_esgotado"]
    assert aviso and aviso[0]["level"] == "aviso"
    assert d["status"] == "ok"  # aviso não degrada


def test_health_aviso_de_tarefas_com_falha_e_pausa(client, db_session):
    db_session.add(Job(queue="enrich", kind="enrich_landing", status="failed",
                       finished_at=datetime.now(UTC)))
    db_session.add(Setting(key="collect_paused_until",
                           value=(datetime.now(UTC) + timedelta(hours=2)).isoformat()))
    db_session.commit()
    codigos = {a["code"]: a["level"] for a in client.get("/api/health").json()["alerts"]}
    assert codigos == {"coleta_pausada": "aviso", "tarefas_com_falha": "aviso"}


def test_health_disco_e_backup_leem_as_pastas(client, tmp_path):
    pasta = tmp_path / "backups"
    pasta.mkdir()
    (pasta / "adspy-2026-10-01_0330.dump").write_bytes(b"x" * 2048)
    (pasta / "adspy-2026-10-02_0330.dump").write_bytes(b"x" * 2048)
    (pasta / "outro.txt").write_bytes(b"x")  # não é backup
    d = client.get("/api/health").json()
    assert d["backup"]["count"] == 2
    assert d["backup"]["last_at"].startswith("2026-10-02")
    assert d["disk"]["backups_gb"] >= 0


def test_health_aviso_de_backup_atrasado(client, tmp_path):
    pasta = tmp_path / "backups"
    pasta.mkdir()
    (pasta / "adspy-2020-01-01_0330.dump").write_bytes(b"x")
    d = client.get("/api/health").json()
    assert [a["code"] for a in d["alerts"]] == ["backup_atrasado"]


def test_health_smtp_e_resumo_com_destino_mascarado(client, db_session, monkeypatch):
    from adspy.config import settings

    monkeypatch.setattr(settings, "smtp_host", "smtp.exemplo.test")
    monkeypatch.setattr(settings, "digest_to", "bia@hotmail.com")
    db_session.add_all([
        Setting(key="digest_time", value="07:15"),
        Setting(key="digest_last_sent_at", value="2026-10-03T11:00:00+00:00"),
    ])
    db_session.commit()
    d = client.get("/api/health").json()
    assert d["smtp_enabled"] is True
    assert d["digest"]["to_masked"] == "b***@hotmail.com"
    assert d["digest"]["time"] == "07:15"
    assert d["digest"]["last_sent_at"].startswith("2026-10-03T11:00")
    assert "bia@hotmail.com" not in client.get("/api/health").text


def test_openapi_lista_as_rotas_novas(client):
    paths = set(client.get("/openapi.json").json()["paths"])
    assert {
        "/api/health", "/api/creatives", "/api/creatives/{creative_id}", "/api/keywords",
        "/api/keywords/{keyword_id}", "/api/keywords/{keyword_id}/run", "/api/runs",
        "/api/meta/options",
    } <= paths
