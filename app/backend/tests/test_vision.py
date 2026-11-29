"""IA que vê o vídeo (plano v6, E2): `adspy.modeling.vision`, tarefa `vision` e envio de imagem.

A IA é sempre falsa: nenhum teste usa internet nem gasta.
"""

from __future__ import annotations

import io
import json
from decimal import Decimal
from types import SimpleNamespace

import httpx
import pytest
from PIL import Image
from sqlalchemy import select

from adspy.media import paths as media_paths
from adspy.modeling import brief, llm, vision
from adspy.modeling import opportunity_ai as oai
from adspy.modeling.providers.base import image_message, image_of, text_of
from adspy.models import AiResult, Creative, Job, MediaAsset, Page

CHAVE = "chave-muapi-de-teste-0123456789abcdef"

VISTO = {
    "resumo_visual": "Mulher mostra um corretor de postura em casa.",
    "estilo": "UGC",
    "cenario": "quarto",
    "pessoas": "mulher adulta de camiseta",
    "produto_visivel": "na mão e depois vestido",
    "gancho_visual": "close no rosto com legenda grande",
    "cenas": [
        {"quadro": 1, "enquadramento": "close", "o_que_aparece": "rosto da mulher",
         "produto": "", "texto_na_tela": "STOP SLOUCHING"},
        {"quadro": 2, "enquadramento": "plano médio", "o_que_aparece": "ela veste o produto",
         "produto": "vestido nas costas", "texto_na_tela": ""},
        {"quadro": 9, "enquadramento": "close", "o_que_aparece": "quadro que não existe"},
        {"quadro": 2, "enquadramento": "repetido", "o_que_aparece": "repetido"},
    ],
    "como_filmar": ["Grave com o celular na vertical, luz de janela."],
}


class FakeClient:
    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.chamadas: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.chamadas.append(kwargs)
        r = self.respostas.pop(0)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(r)))],
            usage=SimpleNamespace(prompt_tokens=1000, completion_tokens=500),
        )


@pytest.fixture(autouse=True)
def _ia_com_visao(monkeypatch, tmp_path):
    monkeypatch.setattr(llm.settings, "llm_provider", "muapi")
    monkeypatch.setattr(llm.settings, "muapi_api_key", CHAVE)
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")
    monkeypatch.setattr(media_paths.settings, "media_dir", str(tmp_path))
    yield
    llm.set_client_factory(None)


def _criativo(db, tmp_path, quadros=2, chave="c1") -> Creative:
    page = db.scalar(select(Page).where(Page.page_id == "pg")) or Page(page_id="pg", name="Loja")
    db.add(page)
    db.flush()
    c = Creative(creative_key=chave, page_id=page.id, destination="site", display_format="video")
    db.add(c)
    db.flush()
    for i in range(quadros):
        rel = f"{c.id}/storyboard-{i}.jpg"
        arquivo = tmp_path / rel
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (90, 160), (200, 30 * i, 40)).save(arquivo, format="JPEG")
        db.add(MediaAsset(
            creative_id=c.id, kind="storyboard", position=i, path=rel, status="ok",
            bytes=arquivo.stat().st_size, time_s=Decimal(i * 5),
        ))
    db.flush()
    return c


# ------------------------------------------------------------------ imagem e pedido


def test_folha_de_contato_e_mensagem_com_imagem(db_session, tmp_path):
    c = _criativo(db_session, tmp_path, quadros=5)
    insumo = vision.vision_input(db_session, c)
    assert [q["n"] for q in insumo["quadros"]] == [1, 2, 3, 4, 5]
    assert insumo["quadros"][1]["tempo_s"] == 5.0

    msgs = vision.build_messages(insumo)
    assert msgs[0]["role"] == "system" and "Não invente fala" in msgs[0]["content"]
    assert "Quadro 2: 0:05" in text_of(msgs[1]["content"])
    mime, dados = image_of(msgs)
    assert mime == "image/jpeg"
    folha = Image.open(io.BytesIO(dados))
    # 4 colunas, 2 linhas (5 quadros)
    assert folha.width == vision.GAP + 4 * (vision.CELL_WIDTH + vision.GAP)
    assert folha.height > 2 * vision.LABEL_HEIGHT


def test_sem_quadros_ou_arquivo_sumido_levanta_no_frames(db_session, tmp_path):
    c = _criativo(db_session, tmp_path, quadros=0)
    with pytest.raises(vision.NoFrames):
        vision.build_messages(vision.vision_input(db_session, c))
    c2 = _criativo(db_session, tmp_path, quadros=1, chave="c2")
    (tmp_path / f"{c2.id}/storyboard-0.jpg").unlink()
    with pytest.raises(vision.NoFrames):
        vision.build_messages(vision.vision_input(db_session, c2))


def test_validacao_tira_quadro_inexistente_e_repetido_e_usa_o_tempo_do_storyboard(
    db_session, tmp_path
):
    c = _criativo(db_session, tmp_path)
    saida = vision.validate_output(VISTO, vision.vision_input(db_session, c))
    assert [x["quadro"] for x in saida["cenas"]] == [1, 2]
    assert saida["cenas"][1]["tempo_s"] == 5.0
    assert saida["estilo"] == "ugc" and saida["estilo_label"].startswith("Pessoa comum")
    assert saida["aviso"] == vision.LIMIT_NOTE and saida["quadros_vistos"] == 2
    assert vision.is_empty(vision.validate_output({}, vision.vision_input(db_session, c)))


# ------------------------------------------------------------------ tarefa


def test_tarefa_grava_usa_cache_e_soma_o_custo(db_session, tmp_path):
    c = _criativo(db_session, tmp_path)
    cli = FakeClient([VISTO])
    r = oai.run_task(db_session, "creative", c.id, oai.TASK_VISION, client=cli)
    assert r["cached"] is False
    linha = db_session.get(AiResult, r["id"])
    assert linha.status == "ok" and linha.task == "vision" and linha.prompt_version == "visao-v1"
    assert len(linha.output["cenas"]) == 2
    assert image_of(cli.chamadas[0]["messages"]) is not None
    assert llm.monthly_spent_usd(db_session) == pytest.approx(float(linha.cost_usd))
    de_novo = oai.run_task(db_session, "creative", c.id, oai.TASK_VISION, client=cli)
    assert de_novo["cached"] is True and len(cli.chamadas) == 1


def test_sem_storyboard_nao_chama_a_ia(db_session, tmp_path):
    c = _criativo(db_session, tmp_path, quadros=0)
    cli = FakeClient([VISTO])
    with pytest.raises(vision.NoFrames):
        oai.run_task(db_session, "creative", c.id, oai.TASK_VISION, client=cli)
    assert cli.chamadas == []


def test_resposta_vazia_vira_erro_claro_e_o_custo_entra_no_teto(db_session, tmp_path):
    c = _criativo(db_session, tmp_path)
    cli = FakeClient([{"cenas": [], "resumo_visual": ""}])
    with pytest.raises(llm.LLMError) as exc:
        oai.run_task(db_session, "creative", c.id, oai.TASK_VISION, client=cli)
    assert "não descreveu os quadros" in str(exc.value)
    linha = db_session.scalar(select(AiResult).where(AiResult.task == "vision"))
    assert linha.status == "erro" and Decimal(linha.cost_usd) > 0


def test_fornecedor_que_nao_le_imagem_e_recusado(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(llm.settings, "llm_provider", "deepseek")
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "sk-chave-de-teste-0000")
    with pytest.raises(llm.LLMDisabledError) as exc:
        llm.check_available(db_session, task="vision")
    assert "não lê imagem" in str(exc.value)
    llm.check_available(db_session, task="translate_adapt")  # texto continua liberado


# ------------------------------------------------------------------ rotas


def test_rota_enfileira_e_409_sem_storyboard(client, db_session, tmp_path):
    c = _criativo(db_session, tmp_path)
    vazio = _criativo(db_session, tmp_path, quadros=0, chave="c2")
    db_session.commit()
    r = client.post(f"/api/creatives/{c.id}/ai/vision")
    assert r.status_code == 200 and r.json()["status"] == "na_fila"
    job = db_session.scalar(select(Job).where(Job.kind == oai.AI_TASK_KIND))
    assert job.payload["task"] == "vision"
    r = client.post(f"/api/creatives/{vazio.id}/ai/vision")
    assert r.status_code == 409 and "storyboard" in r.json()["detail"]
    assert client.post("/api/creatives/999999/ai/vision").status_code == 404


def test_resultado_aparece_em_ai_results(client, db_session, tmp_path):
    c = _criativo(db_session, tmp_path)
    oai.run_task(db_session, "creative", c.id, oai.TASK_VISION, client=FakeClient([VISTO]))
    db_session.commit()
    r = client.get(f"/api/ai/results?subject_type=creative&subject_id={c.id}&task=vision")
    assert r.status_code == 200
    item = r.json()["items"][0]
    assert item["task"] == "vision" and item["task_label"] == "O que aparece no vídeo"
    assert item["current"] is True and item["output"]["cenas"][0]["texto_na_tela"]


# ------------------------------------------------------------------ roteiro usa o que a IA viu


def test_roteiro_recebe_a_descricao_visual(db_session, tmp_path):
    c = _criativo(db_session, tmp_path)
    assert vision.latest_visual(db_session, c.id) is None
    oai.run_task(db_session, "creative", c.id, oai.TASK_VISION, client=FakeClient([VISTO]))
    visual = vision.latest_visual(db_session, c.id)
    produto = {"name": "Meu corretor", "audience": "quem trabalha sentado"}
    com = brief.build_messages(c, {"estrutura": []}, None, produto, "ia", visual)[1]["content"]
    sem = brief.build_messages(c, {"estrutura": []}, None, produto, "ia")[1]["content"]
    assert "O que aparece no vídeo original" in com and "plano médio" in com
    assert "O que aparece no vídeo original" not in sem


# ------------------------------------------------------------------ muapi: envio da imagem


def test_muapi_sobe_a_imagem_e_manda_o_link(db_session):
    visto: dict = {"envios": []}

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/upload_file"):
            visto["upload_tipo"] = req.headers["content-type"]
            visto["upload_chave"] = req.headers["x-api-key"]
            visto["upload_corpo"] = req.content
            return httpx.Response(200, json={"url": "https://cdn.muapi.test/quadros.jpg"})
        if "/predictions/" in req.url.path:
            return httpx.Response(200, json={
                "status": "completed", "outputs": [json.dumps(VISTO)],
                "cost": {"amount_usd": 0.0001},
            })
        visto["envios"].append(json.loads(req.content))
        if len(visto["envios"]) == 1:
            return httpx.Response(422, json={"detail": "campo não aceito"})
        return httpx.Response(200, json={"request_id": "req-1", "status": "processing"})

    cli = llm.MuapiClient(
        CHAVE, "https://muapi.test/api/v1", transport=httpx.MockTransport(handler),
        sleep=lambda s: None, poll_interval_s=0,
    )
    msgs = [
        {"role": "system", "content": "Descreva."},
        image_message("O que aparece?", b"\xff\xd8bytes-da-imagem", "image/jpeg"),
    ]
    dados, custo = llm.complete_json(msgs, client=cli, task="vision")
    assert dados["estilo"] == "UGC" and custo == Decimal("0.0001")
    assert visto["upload_tipo"].startswith("multipart/form-data")
    assert visto["upload_chave"] == CHAVE
    assert b"bytes-da-imagem" in visto["upload_corpo"] and b'name="file"' in visto["upload_corpo"]
    primeiro, enxuto = visto["envios"]
    assert primeiro["image_url"] == "https://cdn.muapi.test/quadros.jpg"
    assert primeiro["prompt"].startswith("O que aparece?")
    assert "base64" not in json.dumps(primeiro)
    # o repeteco enxuto não pode perder a imagem
    assert enxuto["image_url"] == primeiro["image_url"] and "temperature" not in enxuto


def test_muapi_sem_link_no_upload_explica(db_session):
    cli = llm.MuapiClient(
        CHAVE, "https://muapi.test/api/v1",
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"ok": True})),
    )
    with pytest.raises(llm.MuapiError) as exc:
        cli.upload_image(b"x")
    assert "link da imagem" in str(exc.value)
