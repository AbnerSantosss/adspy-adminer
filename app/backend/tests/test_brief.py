"""Roteiro modelado: prompt, validação, geração com cliente falso, tarefa e rotas. Sem IA real."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest

from adspy.jobs import queue
from adspy.jobs.handlers import HANDLERS
from adspy.modeling import brief_tasks, llm
from adspy.modeling.brief import (
    AI_KIT_TITLE,
    SYSTEM_PROMPT,
    SYSTEM_PROMPT_AI,
    build_messages,
    generate_brief,
    normalize_mode,
    normalize_product,
    product_hash,
    retry_message,
    section_titles,
    structural_problems,
    system_prompt,
    validate_brief_md,
)
from adspy.models import CreativeAnalysis, Job, ModelingBrief, MyProduct
from tests.test_api_creatives import make_creative

ORIGINAL_HOOK = "Você ainda perde horas todos os dias limpando a casa inteira sozinha"
ORIGINAL_BODY = "Compre o aspirador mágico agora com frete grátis e garantia de sete dias"

ANATOMY = {
    "idioma_original": "pt",
    "resumo": "Demonstração de aspirador portátil.",
    "formato": "demonstracao",
    "gancho": {"texto": ORIGINAL_HOOK, "tipo": "dor", "por_que_funciona": "mostra a dor"},
    "estrutura": [
        {"inicio_s": 0, "fim_s": 3, "bloco": "gancho", "o_que_acontece": "pergunta sobre a dor"},
        {"inicio_s": 3, "fim_s": 10, "bloco": "problema", "o_que_acontece": "mostra a sujeira"},
        {"inicio_s": 10, "fim_s": 20, "bloco": "solucao", "o_que_acontece": "usa o produto"},
        {"inicio_s": 20, "fim_s": 25, "bloco": "chamada", "o_que_acontece": "pede o clique"},
    ],
    "o_que_modelar": ["abrir com a dor"],
}

PRODUCT = {
    "name": "Escova Elétrica Mimo",
    "audience": "mães de pets",
    "promise": "tirar pelo do sofá em minutos",
    "price": "R$ 89,90",
    "proof": "",
    "notes": "",
}

FULL_MD = """## Roteiro bloco a bloco
- 0–3 s · gancho: Seu sofá virou casa de pelo de cachorro?
- 3–10 s · problema: Close no pelo grudado no tecido.
- 10–20 s · solucao: A escova passa e o pelo sai de uma vez.
- 20–25 s · chamada: Toque no botão e peça a sua.

## 5 ganchos alternativos
1. Cansada de pelo em tudo?
2. Teste de 10 segundos no sofá.
3. O erro que toda dona de pet comete.
4. Veja o que sai deste sofá.
5. Sem aspirador, sem estresse.

## 3 variações de texto do anúncio
1. Tire o pelo do sofá em minutos.
2. A escova que donas de pet pedem.
3. Sofá limpo sem esforço.

## 3 títulos
1. Escova que tira pelo
2. Sofá sem pelo
3. Limpeza rápida para pets

## Cenas para gravar
- Sofá cheio de pelo, 3 s.
- Passando a escova, 8 s.
"""

NO_SECTIONS_MD = "Aqui vai um roteiro corrido, sem as seções pedidas."

FOTO = "https://exemplo.com.br/fotos/escova-mimo.jpg"
PRODUCT_IA = {
    **PRODUCT,
    "appearance": "escova azul com cabo branco, caixa kraft",
    "image_url": FOTO,
}
_KIT_BLOCOS = (("0–3", "gancho"), ("3–10", "problema"), ("10–20", "solucao"), ("20–25", "chamada"))


def _ai_md(itens: int = 4) -> str:
    """Roteiro do modo `ia`: as 4 primeiras seções de `FULL_MD` e o kit com `itens` blocos."""
    kit = ["## Kit de vídeo com IA"]
    for n, (tempo, bloco) in enumerate(_KIT_BLOCOS[:itens], 1):
        kit += [
            f"### Bloco {n} · {tempo} s · {bloco}",
            f"- **Função:** {bloco}.",
            "- **Imagem de partida:** a escova da foto de referência sobre um sofá cinza, "
            "luz de janela, vertical 9:16; manter cor azul e cabo branco.",
            "- **Imagem para vídeo:** a mão passa a escova no tecido, câmera fixa, 3 s.",
            "- **Modelo indicado:** Seedance, pelo estilo UGC.",
            "- **Fala:** Seu sofá virou casa de pelo?",
            "- **Texto na tela:** Pelo no sofá?",
            "",
        ]
    return FULL_MD.split("## Cenas para gravar")[0] + "\n".join(kit)


AI_MD = _ai_md()


def _sha1(texto: str) -> str:
    return hashlib.sha1(texto.encode("utf-8")).hexdigest()


class FakeClient:
    """Cliente no formato da API da OpenAI: devolve as respostas em ordem e guarda as chamadas."""

    def __init__(self, *responses: str):
        self.responses = list(responses)
        self.calls: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        texto = self.responses.pop(0) if self.responses else FULL_MD
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=texto))],
            usage=SimpleNamespace(prompt_tokens=1000, completion_tokens=500),
        )


@pytest.fixture
def ai_on(monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "sk-chave-de-teste-0000")


@pytest.fixture
def ai_off(monkeypatch):
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "")


def make_analyzed(db, anatomy=ANATOMY, **kw):
    creative = make_creative(db, body_text=ORIGINAL_BODY, **kw)
    db.add(
        CreativeAnalysis(
            creative_id=creative.id,
            transcript=ORIGINAL_HOOK + " mas existe um jeito simples",
            anatomy=anatomy,
        )
    )
    db.flush()
    return creative


# ------------------------------------------------------------------ prompt


def test_build_messages_leva_estrutura_e_produto_sem_o_texto_original(db_session):
    creative = make_creative(db_session, body_text=ORIGINAL_BODY)
    msgs = build_messages(creative, ANATOMY, None, PRODUCT)
    assert [m["role"] for m in msgs] == ["system", "user"]
    system, user = msgs[0]["content"], msgs[1]["content"]
    for secao in (
        "## Roteiro bloco a bloco",
        "## 5 ganchos alternativos",
        "## 3 variações de texto do anúncio",
        "## 3 títulos",
        "## Cenas para gravar",
    ):
        assert secao in system
    assert "ESTRUTURA" in system and "não o conteúdo" in system
    assert "português do Brasil" in system
    assert '"inicio_s": 10' in user and '"bloco": "solucao"' in user
    assert "Escova Elétrica Mimo" in user and "mães de pets" in user
    assert "(não informada)" in user  # prova vazia
    assert ORIGINAL_BODY not in user


# ------------------------------------------------------------------ validação


def test_validate_aceita_roteiro_completo():
    assert validate_brief_md(FULL_MD, ANATOMY) == []


def test_validate_detecta_secao_faltando_e_poucos_itens():
    md = FULL_MD.replace("## 3 títulos", "## Outra coisa").replace(
        "5. Sem aspirador, sem estresse.\n", ""
    )
    avisos = validate_brief_md(md, ANATOMY)
    assert any("'## 3 títulos'" in a and "Faltou" in a for a in avisos)
    assert any("menos de 5 ganchos" in a for a in avisos)


def test_validate_sem_secoes():
    avisos = validate_brief_md(NO_SECTIONS_MD, ANATOMY)
    assert len([a for a in avisos if a.startswith("Faltou a seção")]) == 5


def test_validate_bloco_da_estrutura_ausente():
    md = FULL_MD.replace("solucao", "virada")
    avisos = validate_brief_md(md, ANATOMY)
    assert any("'solucao'" in a and "10–20 s" in a for a in avisos)


def test_validate_detecta_frase_copiada_do_original():
    copiado = FULL_MD.replace(
        "Teste de 10 segundos no sofá.",
        "Você ainda perde horas, todos os dias, limpando a casa inteira sozinha!",
    )
    avisos = validate_brief_md(copiado, ANATOMY, originals=[ORIGINAL_BODY])
    assert any(a.startswith("Frase copiada do original") for a in avisos)
    # copiado do texto do anúncio (não da anatomia)
    do_texto = FULL_MD.replace(
        "Sofá limpo sem esforço.", "aspirador mágico agora com frete grátis e garantia de sete dias"
    )
    avisos = validate_brief_md(do_texto, ANATOMY, originals=[ORIGINAL_BODY])
    assert any("frete gratis" in a for a in avisos)


def test_validate_frase_curta_igual_nao_e_copia():
    md = FULL_MD.replace("Cansada de pelo em tudo?", "Você ainda perde horas")
    avisos = validate_brief_md(md, ANATOMY, originals=[ORIGINAL_HOOK])
    assert not any(a.startswith("Frase copiada") for a in avisos)


# ------------------------------------------------------------------ generate_brief


def test_generate_grava_roteiro_completo(db_session, ai_on):
    creative = make_analyzed(db_session)
    client = FakeClient(FULL_MD)
    now = datetime(2026, 10, 4, 12, 0, tzinfo=UTC)
    brief = generate_brief(db_session, creative.id, PRODUCT, client=client, now=now)

    assert len(client.calls) == 1
    assert client.calls[0]["model"] == llm.model_name()
    assert brief.id is not None and brief.creative_id == creative.id
    assert brief.my_product["name"] == "Escova Elétrica Mimo"
    assert brief.output_md == FULL_MD.strip()
    assert brief.model == llm.model_name()
    assert brief.cost_usd == Decimal("0.00082")  # 1000*0.27/1e6 + 500*1.10/1e6
    assert brief.created_at == now
    for secao in ("## Roteiro bloco a bloco", "## 5 ganchos alternativos", "## 3 títulos"):
        assert secao in brief.output_md
    assert db_session.query(ModelingBrief).count() == 1


def test_generate_repete_uma_vez_quando_faltam_secoes(db_session, ai_on):
    creative = make_analyzed(db_session)
    client = FakeClient(NO_SECTIONS_MD, FULL_MD)
    brief = generate_brief(db_session, creative.id, PRODUCT, client=client)

    assert len(client.calls) == 2
    retry = client.calls[1]["messages"]
    assert retry[-2] == {"role": "assistant", "content": NO_SECTIONS_MD}
    assert "Faltou a seção" in retry[-1]["content"]
    assert brief.output_md == FULL_MD.strip()
    assert brief.cost_usd == Decimal("0.00164")  # as duas chamadas somam


def test_generate_so_repete_uma_vez_mesmo_se_continuar_incompleto(db_session, ai_on):
    creative = make_analyzed(db_session)
    client = FakeClient(NO_SECTIONS_MD, NO_SECTIONS_MD + " de novo")
    brief = generate_brief(db_session, creative.id, PRODUCT, client=client)
    assert len(client.calls) == 2
    assert brief.output_md in (NO_SECTIONS_MD, NO_SECTIONS_MD + " de novo")


def test_generate_sem_anatomia(db_session, ai_on):
    creative = make_creative(db_session)
    client = FakeClient(FULL_MD)
    with pytest.raises(ValueError, match="Analise o criativo antes de modelar."):
        generate_brief(db_session, creative.id, PRODUCT, client=client)
    # análise existe, mas ainda sem anatomia (só transcrição)
    db_session.add(CreativeAnalysis(creative_id=creative.id, transcript="oi"))
    db_session.flush()
    with pytest.raises(ValueError, match="Analise o criativo antes de modelar."):
        generate_brief(db_session, creative.id, PRODUCT, client=client)
    assert client.calls == []


def test_generate_ia_desligada_e_sem_nome(db_session, ai_off, monkeypatch):
    creative = make_analyzed(db_session)
    client = FakeClient(FULL_MD)
    with pytest.raises(llm.LLMDisabledError, match="IA desligada"):
        generate_brief(db_session, creative.id, PRODUCT, client=client)
    assert client.calls == []
    monkeypatch.setattr(llm.settings, "deepseek_api_key", "sk-chave-de-teste-0000")
    with pytest.raises(ValueError, match="nome do seu produto"):
        generate_brief(db_session, creative.id, {"name": "  "}, client=client)


def test_generate_respeita_teto_mensal(db_session, ai_on):
    creative = make_analyzed(db_session)
    db_session.add(
        ModelingBrief(creative_id=creative.id, my_product={}, output_md="x", cost_usd=Decimal("9"))
    )
    db_session.flush()
    with pytest.raises(llm.LLMBudgetError):
        generate_brief(db_session, creative.id, PRODUCT, client=FakeClient(FULL_MD))


# ------------------------------------------------------------------ tarefa


def _run_job(db_session, payload):
    queue.enqueue(
        db_session, "analyze", "modeling_brief", payload, dedupe_key="t", max_attempts=2
    )
    db_session.commit()
    picked = queue.pick(db_session, ["analyze"])
    db_session.commit()
    return picked


def test_tarefa_registrada_e_sem_repeticao_quando_ia_desligada(db_session, ai_off):
    assert HANDLERS["modeling_brief"] is brief_tasks.modeling_brief
    creative = make_analyzed(db_session)
    db_session.commit()
    job = _run_job(db_session, {"creative_id": creative.id, "my_product": PRODUCT})
    assert job.status == "running" and job.max_attempts == 2

    with pytest.raises(llm.LLMDisabledError):
        brief_tasks.modeling_brief(db_session, job.payload)
    db_session.rollback()  # o worker faz isso ao ver a exceção
    db_session.refresh(job)
    assert job.max_attempts == 1  # a tentativa atual vira a última

    queue.fail(db_session, job, f"LLMDisabledError: {llm.DISABLED_MESSAGE}")
    assert job.status == "failed"
    assert "IA desligada" in job.last_error


def test_tarefa_grava_o_roteiro(db_session, ai_on, monkeypatch):
    creative = make_analyzed(db_session)
    db_session.commit()
    client = FakeClient(FULL_MD)
    llm.set_client_factory(lambda: client)
    try:
        brief_tasks.modeling_brief(
            db_session, {"creative_id": creative.id, "my_product": PRODUCT}
        )
    finally:
        llm.set_client_factory(None)
    db_session.commit()
    assert db_session.query(ModelingBrief).filter_by(creative_id=creative.id).count() == 1


# ------------------------------------------------------------------ rotas


def test_rota_brief_409_sem_chave(client, db_session, ai_off):
    creative = make_analyzed(db_session)
    db_session.commit()
    resp = client.post(f"/api/creatives/{creative.id}/brief", json={"my_product": PRODUCT})
    assert resp.status_code == 409
    assert resp.json()["detail"] == "IA desligada. Configure a chave em Configurações."
    assert db_session.query(Job).count() == 0


def test_rota_brief_409_teto(client, db_session, ai_on):
    creative = make_analyzed(db_session)
    db_session.add(
        ModelingBrief(creative_id=creative.id, my_product={}, output_md="x", cost_usd=Decimal("9"))
    )
    db_session.commit()
    resp = client.post(f"/api/creatives/{creative.id}/brief", json={"my_product": PRODUCT})
    assert resp.status_code == 409
    assert "Teto mensal" in resp.json()["detail"]


def test_rota_brief_409_sem_anatomia_404_e_422(client, db_session, ai_on):
    creative = make_creative(db_session)
    db_session.commit()
    url = f"/api/creatives/{creative.id}/brief"
    resp = client.post(url, json={"my_product": PRODUCT})
    assert resp.status_code == 409
    assert resp.json()["detail"] == "Analise o criativo antes de modelar."
    assert client.post("/api/creatives/9999/brief", json={"my_product": PRODUCT}).status_code == 404
    assert client.post(url, json={}).status_code == 422
    assert client.post(url, json={"my_product": {}}).status_code == 422


def test_rota_brief_enfileira_com_produto_avulso_e_dedupe(client, db_session, ai_on):
    creative = make_analyzed(db_session)
    db_session.commit()
    url = f"/api/creatives/{creative.id}/brief"
    r1 = client.post(url, json={"my_product": PRODUCT})
    assert r1.status_code == 200
    assert r1.json()["queued"] is True and r1.json()["job_id"]
    job = db_session.get(Job, r1.json()["job_id"])
    assert (job.queue, job.kind, job.max_attempts) == ("analyze", "modeling_brief", 2)
    assert job.payload["creative_id"] == creative.id
    assert job.payload["my_product"]["name"] == "Escova Elétrica Mimo"
    assert job.dedupe_key == f"brief:{creative.id}:{product_hash(PRODUCT)}"
    assert db_session.query(MyProduct).count() == 0  # save=false

    r2 = client.post(url, json={"my_product": PRODUCT})
    assert r2.json() == {"queued": False, "job_id": job.id}
    # produto diferente: outra tarefa
    r3 = client.post(url, json={"my_product": {**PRODUCT, "name": "Outro"}})
    assert r3.json()["queued"] is True


def test_rota_brief_com_save_e_com_product_id(client, db_session, ai_on):
    creative = make_analyzed(db_session)
    db_session.commit()
    url = f"/api/creatives/{creative.id}/brief"
    assert client.post(url, json={"my_product": PRODUCT, "save": True}).status_code == 200
    saved = db_session.query(MyProduct).one()
    assert saved.name == "Escova Elétrica Mimo" and saved.data["promise"].startswith("tirar")

    r = client.post(url, json={"my_product_id": saved.id})
    assert r.status_code == 200
    # mesmo conteúdo do produto -> mesmo hash -> tarefa já na fila
    assert r.json()["queued"] is False
    assert client.post(url, json={"my_product_id": 9999}).status_code == 404


def test_rota_lista_roteiros_mais_recentes_primeiro(client, db_session):
    creative = make_analyzed(db_session)
    outro = make_creative(db_session)
    db_session.add_all(
        [
            ModelingBrief(
                creative_id=creative.id, my_product={"name": "A"}, output_md="primeiro",
                model="m", cost_usd=Decimal("0.01"),
                created_at=datetime(2026, 10, 1, tzinfo=UTC),
            ),
            ModelingBrief(
                creative_id=creative.id, my_product={"name": "B"}, output_md="segundo",
                model="m", cost_usd=Decimal("0.02"),
                created_at=datetime(2026, 10, 2, tzinfo=UTC),
            ),
            ModelingBrief(creative_id=outro.id, my_product={}, output_md="de outro"),
        ]
    )
    db_session.commit()
    resp = client.get(f"/api/creatives/{creative.id}/briefs")
    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["total"] == 2
    assert [i["output_md"] for i in corpo["items"]] == ["segundo", "primeiro"]
    item = corpo["items"][0]
    assert item["cost_usd"] == 0.02 and item["my_product"] == {"name": "B"}
    assert set(item) == {
        "id", "creative_id", "my_product", "mode", "output_md", "model", "cost_usd",
        "created_at",
    }
    assert item["mode"] == "gravar"
    assert client.get("/api/creatives/9999/briefs").status_code == 404


# ------------------------------------------------------------------ modo "ia" (plano v6, E1)


def test_modo_gravar_continua_igual():
    """O prompt, o pedido de repetição e o hash do produto do modo de sempre não mudaram."""
    assert _sha1(SYSTEM_PROMPT) == "f4fe68fd908c9003b5cbeeb18aae2d525b17a86b"
    assert _sha1(retry_message(["x"])) == "a0d7b291fb67c058166737a8acc68fabfa5ea9b2"
    assert product_hash({"name": "A"}) == "83117769e2"
    assert system_prompt() == system_prompt("gravar") == SYSTEM_PROMPT
    assert AI_KIT_TITLE not in SYSTEM_PROMPT


def test_modo_e_campos_novos_do_produto():
    assert normalize_mode(None) == normalize_mode("") == "gravar"
    assert normalize_mode(" IA ") == "ia"
    with pytest.raises(ValueError, match="Modo de roteiro desconhecido"):
        normalize_mode("filmar")

    # sem os campos novos, o produto gravado e o hash são os de antes
    assert set(normalize_product(PRODUCT)) == {
        "name", "audience", "promise", "price", "proof", "notes"
    }
    vazio = {**PRODUCT, "appearance": "  ", "image_url": None}
    assert normalize_product(vazio) == normalize_product(PRODUCT)
    assert product_hash(vazio) == product_hash(PRODUCT)

    com = normalize_product(PRODUCT_IA)
    assert com["appearance"] == "escova azul com cabo branco, caixa kraft"
    assert com["image_url"] == FOTO
    assert product_hash(PRODUCT_IA) != product_hash(PRODUCT)
    assert product_hash({**PRODUCT, "image_url": FOTO}) != product_hash(PRODUCT)


def test_build_messages_modo_gravar_so_ganha_a_aparencia_quando_informada(db_session):
    creative = make_creative(db_session, body_text=ORIGINAL_BODY)
    antes = build_messages(creative, ANATOMY, None, PRODUCT)[1]["content"]
    fim = "- Observações: (nenhuma)\n\nEscreva o roteiro modelado para este produto."
    assert antes.endswith(fim)
    assert "Como é o produto" not in antes and "Foto real" not in antes

    depois = build_messages(creative, ANATOMY, None, PRODUCT_IA)
    assert depois[0]["content"] == SYSTEM_PROMPT
    assert "- Como é o produto: escova azul com cabo branco, caixa kraft" in depois[1]["content"]
    assert FOTO not in depois[1]["content"]


def test_build_messages_modo_ia_pede_o_kit_e_as_regras(db_session):
    creative = make_creative(db_session, body_text=ORIGINAL_BODY)
    msgs = build_messages(creative, ANATOMY, None, PRODUCT_IA, "ia")
    system, user = msgs[0]["content"], msgs[1]["content"]
    assert system == SYSTEM_PROMPT_AI
    for secao in section_titles("ia"):
        assert f"## {secao}" in system
    assert "## Cenas para gravar" not in system
    for trecho in (
        "### Bloco N · inicio_s–fim_s s · nome do bloco",
        "**Imagem de partida:**", "**Imagem para vídeo:**", "**Modelo indicado:**",
        "**Fala:**", "**Texto na tela:**", "Kling", "Veo", "Seedance", "9:16",
        "Nunca peça para gerar o produto só por texto",
        "o produto do vídeo é o que o cliente vai receber",
        "Nada de rosto, pessoa, marca, frase ou número do anúncio original",
        "política de anúncios da Meta",
        "[preencher: como é o produto]",
    ):
        assert trecho in system, trecho
    assert "- Como é o produto: escova azul com cabo branco, caixa kraft" in user
    assert "- Foto real do produto para usar de referência: sim" in user
    assert "A estrutura tem 4 blocos: o kit tem 4 itens." in user
    # o link da foto não vai para a IA de texto, nem o texto original do anúncio
    assert FOTO not in user and FOTO not in system
    assert ORIGINAL_BODY not in user and ORIGINAL_HOOK.split()[-1] in user  # só via anatomia

    sem = build_messages(creative, ANATOMY, None, PRODUCT, "ia")[1]["content"]
    assert "- Como é o produto: (não informado)" in sem
    assert "o usuário ainda não informou o link" in sem


def test_validate_kit_um_item_por_bloco():
    assert structural_problems(AI_MD, "ia", 4) == []
    assert validate_brief_md(AI_MD, ANATOMY, mode="ia") == []

    curto = structural_problems(_ai_md(3), "ia", 4)
    assert curto == [
        "A seção '## Kit de vídeo com IA' tem 3 de 4 itens: escreva um item '### Bloco N' "
        "para cada bloco da estrutura original."
    ]
    sem_prompt = AI_MD.replace("- **Imagem para vídeo:** a mão passa a escova", "- a mão passa", 1)
    assert structural_problems(sem_prompt, "ia", 4) == [
        "Na seção '## Kit de vídeo com IA', cada item precisa da linha 'Imagem para vídeo'."
    ]
    # o roteiro de um modo não serve para o outro
    assert "Faltou a seção '## Kit de vídeo com IA'." in structural_problems(FULL_MD, "ia", 4)
    assert "Faltou a seção '## Cenas para gravar'." in structural_problems(AI_MD)
    # kit escrito como lista numerada também conta
    numerado = AI_MD
    for n in range(1, 5):
        numerado = numerado.replace(f"### Bloco {n} ·", f"{n}. Bloco {n} ·")
    assert structural_problems(numerado, "ia", 4) == []
    # anatomia sem estrutura: basta um item
    assert structural_problems(_ai_md(1), "ia", 0) == []


def test_generate_modo_ia_grava_o_modo_e_repete_quando_o_kit_vem_curto(db_session, ai_on):
    creative = make_analyzed(db_session)
    client = FakeClient(_ai_md(2), AI_MD)
    brief = generate_brief(db_session, creative.id, PRODUCT_IA, mode="ia", client=client)

    assert len(client.calls) == 2
    assert client.calls[0]["messages"][0]["content"] == SYSTEM_PROMPT_AI
    retry = client.calls[1]["messages"][-1]["content"]
    assert "tem 2 de 4 itens" in retry and "## Kit de vídeo com IA" in retry
    assert "## Cenas para gravar" not in retry
    assert brief.mode == "ia" and brief.output_md == AI_MD.strip()
    assert brief.my_product["appearance"].startswith("escova azul")
    assert brief.my_product["image_url"] == FOTO

    with pytest.raises(ValueError, match="Modo de roteiro desconhecido"):
        generate_brief(db_session, creative.id, PRODUCT, mode="filmar", client=client)


def test_generate_modo_gravar_grava_o_produto_como_antes(db_session, ai_on):
    creative = make_analyzed(db_session)
    brief = generate_brief(db_session, creative.id, PRODUCT, client=FakeClient(FULL_MD))
    assert brief.mode == "gravar"
    assert brief.my_product == PRODUCT


def test_tarefa_passa_o_modo(db_session, ai_on):
    creative = make_analyzed(db_session)
    db_session.commit()
    llm.set_client_factory(lambda: FakeClient(AI_MD))
    try:
        brief_tasks.modeling_brief(
            db_session, {"creative_id": creative.id, "my_product": PRODUCT_IA, "mode": "ia"}
        )
        llm.set_client_factory(lambda: FakeClient(FULL_MD))
        # tarefa antiga, enfileirada antes da E1: sem `mode`
        brief_tasks.modeling_brief(db_session, {"creative_id": creative.id, "my_product": PRODUCT})
    finally:
        llm.set_client_factory(None)
    db_session.commit()
    modos = [b.mode for b in db_session.query(ModelingBrief).order_by(ModelingBrief.id)]
    assert modos == ["ia", "gravar"]


def test_rota_brief_com_modo(client, db_session, ai_on):
    creative = make_analyzed(db_session)
    db_session.commit()
    url = f"/api/creatives/{creative.id}/brief"

    padrao = client.post(url, json={"my_product": PRODUCT})
    job = db_session.get(Job, padrao.json()["job_id"])
    assert job.payload["mode"] == "gravar"
    assert job.dedupe_key == f"brief:{creative.id}:{product_hash(PRODUCT)}"

    ia = client.post(url, json={"my_product": PRODUCT, "mode": "ia"})
    assert ia.json()["queued"] is True  # mesmo produto, outro modo: outra tarefa
    job_ia = db_session.get(Job, ia.json()["job_id"])
    assert job_ia.payload["mode"] == "ia"
    assert job_ia.dedupe_key == f"brief:{creative.id}:{product_hash(PRODUCT)}:ia"
    assert client.post(url, json={"my_product": PRODUCT, "mode": "ia"}).json()["queued"] is False

    assert client.post(url, json={"my_product": PRODUCT, "mode": "filmar"}).status_code == 422

    # produto salvo leva a aparência e o link para a tarefa
    salvo = client.post(url, json={"my_product": PRODUCT_IA, "save": True, "mode": "ia"})
    assert salvo.status_code == 200
    row = db_session.query(MyProduct).one()
    assert row.data["appearance"].startswith("escova azul") and row.data["image_url"] == FOTO
    por_id = client.post(url, json={"my_product_id": row.id, "mode": "gravar"})
    carga = db_session.get(Job, por_id.json()["job_id"]).payload
    assert carga["mode"] == "gravar" and carga["my_product"]["image_url"] == FOTO


def test_rota_lista_devolve_o_modo(client, db_session):
    creative = make_analyzed(db_session)
    db_session.add_all(
        [
            ModelingBrief(creative_id=creative.id, my_product={"name": "A"}, output_md="antigo",
                          created_at=datetime(2026, 10, 1, tzinfo=UTC)),
            ModelingBrief(creative_id=creative.id, my_product={"name": "A"}, output_md="kit",
                          mode="ia", created_at=datetime(2026, 10, 2, tzinfo=UTC)),
        ]
    )
    db_session.commit()
    itens = client.get(f"/api/creatives/{creative.id}/briefs").json()["items"]
    assert [(i["output_md"], i["mode"]) for i in itens] == [("kit", "ia"), ("antigo", "gravar")]
