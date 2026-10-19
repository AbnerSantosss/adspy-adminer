"""Anatomia do criativo (`adspy.modeling.analyze`) e rotas de transcrição/análise.

Nenhum teste usa internet nem a IA de verdade: o cliente é sempre falso.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from adspy.jobs import handlers, worker
from adspy.modeling import analyze as an
from adspy.modeling import llm
from adspy.modeling import transcribe as tr
from adspy.models import (
    Collection,
    CollectionItem,
    Creative,
    CreativeAnalysis,
    Job,
    LandingPage,
    MediaAsset,
    Page,
    Product,
)

CHAVES = {
    "idioma_original", "resumo", "formato", "gancho", "angulo", "publico", "nivel_consciencia",
    "dor_principal", "promessa", "prova", "oferta", "objecoes_tratadas", "chamada", "estrutura",
    "o_que_modelar", "alertas",
    # v2 (plano v4 T2)
    "elementos_visuais", "audio", "texto_na_tela", "pais_alvo", "avaliacao_cultural_br",
    "potencial_br", "versao_prompt", "desatualizada",
}

RESPOSTA_COMPLETA = {
    "idioma_original": "pt",
    "resumo": "Depoimento sobre dor nas costas.",
    "formato": "depoimento",
    "gancho": {"texto": "Você já tentou de tudo?", "tipo": "pergunta", "por_que_funciona": "dor"},
    "angulo": "método simples",
    "publico": "adultos com dor lombar",
    "nivel_consciencia": "problema",
    "dor_principal": "dor nas costas",
    "promessa": "alívio em sete dias",
    "prova": ["milhares de pessoas"],
    "oferta": {"preco": "R$ 97", "bonus": ["guia"], "garantia": "7 dias", "urgencia": ""},
    "objecoes_tratadas": ["não funciona comigo"],
    "chamada": "Clique em saiba mais",
    "estrutura": [{"inicio_s": 0, "fim_s": 4.2, "bloco": "gancho", "o_que_acontece": "pergunta"}],
    "o_que_modelar": ["abrir com pergunta"],
    "alertas": [],
}


class FakeClient:
    """Imita `openai.OpenAI`; guarda as chamadas para inspeção."""

    def __init__(self, respostas, prompt_tokens=2000, completion_tokens=800):
        self.respostas = [r if isinstance(r, str) else json.dumps(r) for r in respostas]
        self.chamadas: list[dict] = []
        self.usage = (prompt_tokens, completion_tokens)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.chamadas.append(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.respostas.pop(0)))],
            usage=SimpleNamespace(prompt_tokens=self.usage[0], completion_tokens=self.usage[1]),
        )


@pytest.fixture(autouse=True)
def _ia_ligada(monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "sk-chave-de-teste-0000")
    yield
    llm.set_client_factory(None)


def _criativo(db, chave="k1", **kw) -> Creative:
    page = Page(page_id=f"pg-{chave}", name="Loja")
    db.add(page)
    db.flush()
    kw.setdefault("qualified", True)
    kw.setdefault("body_text", "Acabe com a dor nas costas")
    c = Creative(creative_key=chave, page_id=page.id, destination="site",
                 display_format="video", **kw)
    db.add(c)
    db.flush()
    return c


def _transcrita(db, c: Creative, language="pt", **kw) -> CreativeAnalysis:
    a = CreativeAnalysis(
        creative_id=c.id, cost_usd=0, transcript="Você já tentou de tudo para a dor nas costas.",
        segments=[{"start": 0.0, "end": 4.2, "text": "Você já tentou de tudo"}],
        language=language, transcribed_at=datetime.now(UTC), **kw,
    )
    db.add(a)
    db.flush()
    return a


def _jobs(db, kind) -> list[Job]:
    return list(db.execute(select(Job).where(Job.kind == kind).order_by(Job.id)).scalars())


# ------------------------------------------------------------------ normalize_anatomy


def test_normalize_completa_todas_as_chaves_com_vazios():
    r = an.normalize_anatomy({"resumo": "  oi  "})
    assert set(r) == CHAVES
    assert r["resumo"] == "oi" and r["formato"] == "" and r["nivel_consciencia"] == ""
    assert r["gancho"] == {"texto": "", "tipo": "", "por_que_funciona": ""}
    assert r["oferta"] == {"preco": "", "bonus": [], "garantia": "", "urgencia": ""}
    assert r["prova"] == [] and r["estrutura"] == [] and r["alertas"] == []


def test_normalize_forca_tipos_e_descarta_o_desconhecido():
    r = an.normalize_anatomy({
        "formato": "inventado", "prova": "um depoimento", "nivel_consciencia": "Produto",
        "gancho": "texto solto", "extra": "x", "alertas": [None, "cura garantida", ""],
        "estrutura": [{"inicio_s": "1.5", "fim_s": "x", "bloco": "gancho"}, "lixo"],
    })
    assert "extra" not in r
    assert r["formato"] == "outro"  # formato presente, mas fora da lista
    assert r["prova"] == ["um depoimento"]
    assert r["nivel_consciencia"] == "produto"
    assert r["gancho"]["texto"] == ""
    assert r["alertas"] == ["cura garantida"]
    assert r["estrutura"] == [
        {"inicio_s": 1.5, "fim_s": 0.0, "bloco": "gancho", "o_que_acontece": ""}
    ]


def test_normalize_aceita_lixo_inteiro():
    for entrada in (None, [], "texto", 3):
        assert set(an.normalize_anatomy(entrada)) == CHAVES


# ------------------------------------------------------------------ build_messages


def test_build_messages_inclui_material_e_nao_pede_traducao_em_pt(db_session):
    lp = LandingPage(url_key="l.com/", first_url="https://l.com", domain="l.com",
                     title="Método Costas",
                     text_excerpt="Texto da página", price=Decimal("97.00"), currency="BRL")
    db_session.add(lp)
    db_session.flush()
    c = _criativo(db_session, title="Título do anúncio", landing_page_id=lp.id)
    a = _transcrita(db_session, c, language="pt")

    msgs = an.build_messages(c, a, lp, None, video_duration_s=14.0)
    assert [m["role"] for m in msgs] == ["system", "user"]
    texto = msgs[1]["content"]
    assert "Acabe com a dor nas costas" in texto and "Título do anúncio" in texto
    assert "[0.0s–4.2s] Você já tentou de tudo" in texto
    assert "Método Costas" in texto and "Texto da página" in texto
    assert "97.00 BRL" in texto and "14.0 s" in texto
    assert "transcricao_pt" not in texto
    assert "Não invente" in msgs[0]["content"]


def test_build_messages_pede_traducao_quando_idioma_nao_e_pt(db_session):
    c = _criativo(db_session)
    a = _transcrita(db_session, c, language="en")
    texto = an.build_messages(c, a, None, None)[1]["content"]
    assert '"transcricao_pt"' in texto and "idioma detectado: en" in texto


def test_build_messages_sem_transcricao_diz_que_nao_ha(db_session):
    c = _criativo(db_session)
    texto = an.build_messages(c, None, None, None)[1]["content"]
    assert "não há transcrição" in texto and "(não informado)" in texto
    assert "transcricao_pt" not in texto


def test_build_messages_video_sem_audio_avisa_e_usa_o_texto_do_anuncio(db_session):
    c = _criativo(db_session)
    a = CreativeAnalysis(creative_id=c.id, cost_usd=0, transcript="", segments=[],
                         no_audio=True, transcribed_at=datetime.now(UTC))
    texto = an.build_messages(c, a, None, None)[1]["content"]
    assert "o vídeo não tem áudio" in texto and "Acabe com a dor nas costas" in texto
    assert "transcricao_pt" not in texto


def test_analyze_video_sem_audio_nao_falha(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(tr.settings, "media_dir", str(tmp_path))
    monkeypatch.setattr(tr, "has_audio_stream", lambda video: False)
    c = _criativo(db_session)
    rel = f"{c.id % 1000}/{c.id}/video-0.mp4"
    (tmp_path / rel).parent.mkdir(parents=True)
    (tmp_path / rel).write_bytes(b"VIDEO")
    db_session.add(MediaAsset(creative_id=c.id, kind="video", position=0, path=rel,
                              status="ok", duration_s=14.0))
    db_session.flush()
    cli = FakeClient([RESPOSTA_COMPLETA])

    assert an.analyze_creative(db_session, c.id, client=cli) == "ok"
    a = db_session.get(CreativeAnalysis, c.id)
    assert a.no_audio is True and a.transcript == "" and a.anatomy is not None
    assert "o vídeo não tem áudio" in cli.chamadas[0]["messages"][1]["content"]


# ------------------------------------------------------------------ analyze_creative


def test_analyze_grava_anatomia_completa_e_custo(db_session):
    c = _criativo(db_session)
    _transcrita(db_session, c)
    cli = FakeClient([{"resumo": "só isto", "formato": "lista", "extra": 1}])
    agora = datetime(2026, 10, 4, 12, 0, tzinfo=UTC)

    assert an.analyze_creative(db_session, c.id, client=cli, now=agora) == "ok"
    db_session.commit()

    a = db_session.get(CreativeAnalysis, c.id)
    assert set(a.anatomy) == CHAVES  # campos faltantes viram vazios
    assert a.anatomy["resumo"] == "só isto" and a.anatomy["formato"] == "lista"
    assert a.anatomy["idioma_original"] == "pt"  # preenchido com o idioma medido
    assert a.model == llm.model_name() and a.analyzed_at == agora
    assert float(a.cost_usd) == pytest.approx(0.00142)  # 2000*0,27/M + 800*1,10/M
    assert cli.chamadas[0]["response_format"] == {"type": "json_object"}


def test_analyze_resposta_completa_e_preservada(db_session):
    c = _criativo(db_session)
    an.analyze_creative(db_session, c.id, client=FakeClient([RESPOSTA_COMPLETA]))
    anatomia = db_session.get(CreativeAnalysis, c.id).anatomy
    assert {k: anatomia[k] for k in RESPOSTA_COMPLETA} == RESPOSTA_COMPLETA
    # resposta no formato antigo: as chaves da v2 entram vazias, com a versão do pedido
    assert anatomia["elementos_visuais"] == [] and anatomia["potencial_br"] == ""
    assert anatomia["versao_prompt"] == an.ANATOMY_PROMPT_VERSION
    assert anatomia["desatualizada"] is False


RESPOSTA_V2 = {
    **RESPOSTA_COMPLETA,
    "elementos_visuais": ["mulher segurando o produto"],
    "audio": {"trilha": "animada", "narracao": "feminina"},
    "texto_na_tela": ["50% OFF"],
    "pais_alvo": "us",
    "avaliacao_cultural_br": "funciona no Brasil com preço em reais",
    "potencial_br": "Alto",
}


def test_analyze_v2_grava_campos_novos_normalizados(db_session):
    c = _criativo(db_session, countries=["US"])
    an.analyze_creative(db_session, c.id, client=FakeClient([RESPOSTA_V2]))
    a = db_session.get(CreativeAnalysis, c.id).anatomy
    assert a["elementos_visuais"] == ["mulher segurando o produto"]
    assert a["audio"] == {"trilha": "animada", "narracao": "feminina"}
    assert a["texto_na_tela"] == ["50% OFF"]
    assert a["pais_alvo"] == "US" and a["potencial_br"] == "alto"
    assert set(a) == CHAVES


def test_analyze_v2_valor_fora_da_lista_fica_vazio():
    r = an.normalize_anatomy({"potencial_br": "enorme", "pais_alvo": "Estados Unidos"})
    assert r["potencial_br"] == "" and r["pais_alvo"] == ""


def test_build_messages_leva_pais_e_idioma(db_session):
    c = _criativo(db_session, countries=["MX", "US"], language="es")
    texto = an.build_messages(c, None, None, None)[1]["content"]
    assert "MX" in texto and "US" in texto and "es" in texto


def test_retranscricao_marca_anatomia_desatualizada(db_session):
    c = _criativo(db_session)
    a = _transcrita(db_session, c, anatomy={"resumo": "x"})
    assert an.is_outdated(a.anatomy) is False
    an.mark_outdated(a)
    assert an.is_outdated(a.anatomy) is True and a.anatomy["resumo"] == "x"
    an.mark_outdated(None)  # sem análise: nada a fazer
    # analisar de novo limpa a marca
    an.analyze_creative(db_session, c.id, client=FakeClient([RESPOSTA_COMPLETA]), force=True)
    assert an.is_outdated(db_session.get(CreativeAnalysis, c.id).anatomy) is False


def test_analyze_pula_quando_ja_analisada_e_force_refaz(db_session):
    c = _criativo(db_session)
    cli = FakeClient([RESPOSTA_COMPLETA, {"resumo": "novo"}])
    assert an.analyze_creative(db_session, c.id, client=cli) == "ok"
    assert an.analyze_creative(db_session, c.id, client=cli) == "skipped"
    assert len(cli.chamadas) == 1
    assert an.analyze_creative(db_session, c.id, client=cli, force=True) == "ok"
    a = db_session.get(CreativeAnalysis, c.id)
    assert a.anatomy["resumo"] == "novo"
    assert float(a.cost_usd) == pytest.approx(0.00142 * 2)  # o custo acumula


def test_analyze_traduz_quando_idioma_nao_e_pt(db_session):
    c = _criativo(db_session)
    _transcrita(db_session, c, language="en")
    resp = dict(RESPOSTA_COMPLETA, idioma_original="en", transcricao_pt="Você já tentou de tudo?")
    cli = FakeClient([resp])
    an.analyze_creative(db_session, c.id, client=cli)
    a = db_session.get(CreativeAnalysis, c.id)
    assert a.transcript_pt == "Você já tentou de tudo?"
    assert "transcricao_pt" not in a.anatomy
    assert '"transcricao_pt"' in cli.chamadas[0]["messages"][1]["content"]


def test_analyze_em_portugues_nao_grava_traducao(db_session):
    c = _criativo(db_session)
    _transcrita(db_session, c, language="pt")
    resp = dict(RESPOSTA_COMPLETA, transcricao_pt="qualquer coisa")
    an.analyze_creative(db_session, c.id, client=FakeClient([resp]))
    assert db_session.get(CreativeAnalysis, c.id).transcript_pt is None


def test_analyze_sem_chave_levanta_e_nao_chama_a_ia(db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    c = _criativo(db_session)
    cli = FakeClient([RESPOSTA_COMPLETA])
    with pytest.raises(llm.LLMDisabledError):
        an.analyze_creative(db_session, c.id, client=cli)
    assert cli.chamadas == []


def test_analyze_criativo_inexistente(db_session):
    assert an.analyze_creative(db_session, 9999, client=FakeClient([])) == "missing"


def test_analyze_json_quebrado_levanta_e_nao_grava(db_session):
    c = _criativo(db_session)
    with pytest.raises(llm.LLMResponseError):
        an.analyze_creative(db_session, c.id, client=FakeClient(["nada", "ainda nada"]))
    assert db_session.get(CreativeAnalysis, c.id) is None


def test_analyze_transcreve_antes_quando_ha_video_e_nao_ha_transcricao(
    db_session, tmp_path, monkeypatch
):
    monkeypatch.setattr(tr.settings, "media_dir", str(tmp_path))
    monkeypatch.setattr(tr, "extract_audio", lambda v, w: Path(w).write_bytes(b"RIFF"))
    fala = "Você já tentou de tudo para acabar com a dor nas costas e nada funcionou até hoje?"
    modelo = SimpleNamespace(
        transcribe=lambda path, **kw: (
            iter([SimpleNamespace(start=0.0, end=5.0, text=fala)]),
            SimpleNamespace(language="pt", duration=14.0),
        )
    )
    monkeypatch.setattr(tr, "get_model", lambda: modelo)
    c = _criativo(db_session)
    rel = f"{c.id % 1000}/{c.id}/video-0.mp4"
    (tmp_path / rel).parent.mkdir(parents=True)
    (tmp_path / rel).write_bytes(b"VIDEO")
    db_session.add(MediaAsset(creative_id=c.id, kind="video", position=0, path=rel,
                              status="ok", duration_s=14.0))
    db_session.flush()
    cli = FakeClient([RESPOSTA_COMPLETA])

    assert an.analyze_creative(db_session, c.id, client=cli) == "ok"
    a = db_session.get(CreativeAnalysis, c.id)
    assert a.transcript == fala and a.anatomy is not None
    pedido = cli.chamadas[0]["messages"][1]["content"]
    assert "[0.0s–5.0s]" in pedido and "14.0 s" in pedido


def test_analyze_usa_produto_e_preco(db_session):
    prod = Product(product_key="faixa-lombar", domain="l.com", title="Faixa Lombar",
                   price=Decimal("147.00"), currency="BRL")
    db_session.add(prod)
    db_session.flush()
    c = _criativo(db_session, product_id=prod.id)
    cli = FakeClient([RESPOSTA_COMPLETA])
    an.analyze_creative(db_session, c.id, client=cli)
    assert "147.00 BRL" in cli.chamadas[0]["messages"][1]["content"]


# ------------------------------------------------------------------ rota /analyze


def test_rota_analyze_enfileira_sem_duplicar(client, db_session):
    c = _criativo(db_session)
    db_session.commit()
    r1 = client.post(f"/api/creatives/{c.id}/analyze")
    assert r1.status_code == 200 and r1.json()["queued"] is True
    r2 = client.post(f"/api/creatives/{c.id}/analyze", json={"force": True})
    assert r2.json() == {"queued": False, "job_id": r1.json()["job_id"]}
    (job,) = _jobs(db_session, "analyze_creative")
    assert job.queue == "analyze" and job.dedupe_key == f"analyze:{c.id}"
    assert job.payload == {"creative_id": c.id} and job.max_attempts == 2


def test_rota_analyze_com_force_no_corpo(client, db_session):
    c = _criativo(db_session)
    db_session.commit()
    assert client.post(f"/api/creatives/{c.id}/analyze", json={"force": True}).status_code == 200
    (job,) = _jobs(db_session, "analyze_creative")
    assert job.payload == {"creative_id": c.id, "force": True}


def test_rota_analyze_404(client):
    r = client.post("/api/creatives/9999/analyze")
    assert r.status_code == 404 and r.json()["detail"] == "Criativo não encontrado."


def test_rota_analyze_409_sem_chave(client, db_session, monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    c = _criativo(db_session)
    db_session.commit()
    r = client.post(f"/api/creatives/{c.id}/analyze")
    assert r.status_code == 409
    assert r.json()["detail"] == "IA desligada. Configure a chave em Configurações."
    assert _jobs(db_session, "analyze_creative") == []


def test_rota_analyze_409_teto_atingido(client, db_session):
    c = _criativo(db_session)
    outro = _criativo(db_session, "k2")
    db_session.add(CreativeAnalysis(creative_id=outro.id, cost_usd=Decimal("6.00000"),
                                    analyzed_at=datetime.now(UTC)))
    db_session.commit()
    r = client.post(f"/api/creatives/{c.id}/analyze")
    assert r.status_code == 409 and "Teto mensal" in r.json()["detail"]
    assert _jobs(db_session, "analyze_creative") == []


# ------------------------------------------------------------------ rota /transcribe


def test_rota_transcribe_404_409_e_ok(client, db_session):
    assert client.post("/api/creatives/9999/transcribe").status_code == 404
    c = _criativo(db_session)
    db_session.commit()
    r = client.post(f"/api/creatives/{c.id}/transcribe")
    assert r.status_code == 409 and r.json()["detail"] == "Arquive o vídeo antes de transcrever."

    db_session.add(MediaAsset(creative_id=c.id, kind="video", position=0, path="x/video.mp4",
                              status="ok"))
    db_session.commit()
    r1 = client.post(f"/api/creatives/{c.id}/transcribe")
    assert r1.status_code == 200 and r1.json()["queued"] is True
    r2 = client.post(f"/api/creatives/{c.id}/transcribe").json()
    assert r2 == {"queued": False, "job_id": r1.json()["job_id"]}
    (job,) = _jobs(db_session, "transcribe")
    assert job.queue == "analyze" and job.payload == {"creative_id": c.id}


# ------------------------------------------------------------------ tarefa analyze_creative


@pytest.fixture
def fila(test_sessionmaker, monkeypatch):
    monkeypatch.setattr(worker, "SessionLocal", test_sessionmaker)
    handlers.load_all()


def test_tarefa_analyze_roda_pela_fila_com_cliente_falso(client, db_session, fila):
    c = _criativo(db_session)
    db_session.commit()
    job_id = client.post(f"/api/creatives/{c.id}/analyze").json()["job_id"]
    llm.set_client_factory(lambda: FakeClient([RESPOSTA_COMPLETA]))

    assert worker.process_one(["analyze"]) is True
    db_session.expire_all()
    assert db_session.get(Job, job_id).status == "done"
    assert db_session.get(CreativeAnalysis, c.id).anatomy["resumo"].startswith("Depoimento")


def test_tarefa_analyze_com_ia_desligada_falha_sem_repetir(
    client, db_session, fila, monkeypatch
):
    c = _criativo(db_session)
    db_session.commit()
    job_id = client.post(f"/api/creatives/{c.id}/analyze").json()["job_id"]
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")  # desligada depois de enfileirar

    assert worker.process_one(["analyze"]) is True  # o worker não propaga a exceção
    db_session.expire_all()
    job = db_session.get(Job, job_id)
    assert job.status == "failed" and "IA desligada" in job.last_error
    assert worker.process_one(["analyze"]) is False  # nada voltou para a fila
    assert db_session.get(CreativeAnalysis, c.id) is None


def test_tarefa_analyze_com_teto_atingido_falha_sem_repetir(client, db_session, fila):
    c = _criativo(db_session)
    outro = _criativo(db_session, "k2")
    db_session.commit()
    job_id = client.post(f"/api/creatives/{c.id}/analyze").json()["job_id"]
    db_session.add(CreativeAnalysis(creative_id=outro.id, cost_usd=Decimal("9.00000"),
                                    analyzed_at=datetime.now(UTC)))
    db_session.commit()

    worker.process_one(["analyze"])
    db_session.expire_all()
    job = db_session.get(Job, job_id)
    assert job.status == "failed" and "Teto mensal" in job.last_error


# ------------------------------------------------------------------ filtros e dossiê


def _ids(resp):
    assert resp.status_code == 200, resp.text
    return {i["id"]: i for i in resp.json()["items"]}


def test_filtros_has_analysis_has_transcript_e_cartao(client, db_session):
    sem = _criativo(db_session, "sem")
    so_texto = _criativo(db_session, "texto")
    _transcrita(db_session, so_texto)
    vazio = _criativo(db_session, "vazio")
    db_session.add(CreativeAnalysis(creative_id=vazio.id, cost_usd=0, transcript="",
                                    transcribed_at=datetime.now(UTC)))
    completo = _criativo(db_session, "completo")
    _transcrita(db_session, completo, anatomy=RESPOSTA_COMPLETA)
    db_session.commit()

    todos = _ids(client.get("/api/creatives"))
    assert todos[completo.id]["has_analysis"] is True
    assert todos[so_texto.id]["has_analysis"] is False and todos[sem.id]["has_analysis"] is False

    com = _ids(client.get("/api/creatives?has_analysis=true"))
    assert set(com) == {completo.id}
    assert set(_ids(client.get("/api/creatives?has_analysis=false"))) == {sem.id, so_texto.id,
                                                                         vazio.id}
    assert set(_ids(client.get("/api/creatives?has_transcript=true"))) == {so_texto.id,
                                                                           completo.id}
    assert set(_ids(client.get("/api/creatives?has_transcript=false"))) == {sem.id, vazio.id}


def test_filtro_collection_id(client, db_session):
    a, b = _criativo(db_session, "a"), _criativo(db_session, "b")
    col = Collection(name="Minha coleção")
    db_session.add(col)
    db_session.flush()
    db_session.add(CollectionItem(collection_id=col.id, creative_id=a.id))
    db_session.commit()
    assert set(_ids(client.get(f"/api/creatives?collection_id={col.id}"))) == {a.id}
    assert set(_ids(client.get("/api/creatives?collection_id=9999"))) == set()
    assert set(_ids(client.get("/api/creatives"))) == {a.id, b.id}


def test_dossie_traz_analise_e_colecoes(client, db_session):
    c = _criativo(db_session)
    a = _transcrita(db_session, c, anatomy=RESPOSTA_COMPLETA, model="deepseek-chat",
                    transcript_pt=None)
    a.cost_usd = Decimal("0.00142")
    a.analyzed_at = datetime.now(UTC)
    col1, col2 = Collection(name="B coleção"), Collection(name="A coleção")
    db_session.add_all([col1, col2])
    db_session.flush()
    db_session.add_all([CollectionItem(collection_id=col1.id, creative_id=c.id),
                        CollectionItem(collection_id=col2.id, creative_id=c.id)])
    db_session.commit()

    dossie = client.get(f"/api/creatives/{c.id}").json()
    assert dossie["creative"]["has_analysis"] is True
    an_out = dossie["analysis"]
    assert an_out["anatomy"] == RESPOSTA_COMPLETA and an_out["model"] == "deepseek-chat"
    assert an_out["cost_usd"] == pytest.approx(0.00142)
    assert an_out["segments"][0]["text"] == "Você já tentou de tudo"
    assert an_out["language"] == "pt" and an_out["transcribed_at"] and an_out["analyzed_at"]
    assert dossie["collections"] == [
        {"id": col2.id, "name": "A coleção"}, {"id": col1.id, "name": "B coleção"},
    ]


def test_dossie_sem_analise_nem_colecoes(client, db_session):
    c = _criativo(db_session)
    db_session.commit()
    dossie = client.get(f"/api/creatives/{c.id}").json()
    assert dossie["analysis"] is None and dossie["collections"] == []
    assert dossie["creative"]["has_analysis"] is False
