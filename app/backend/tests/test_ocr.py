"""OCR da miniatura (`adspy.media.ocr`) e tarefa `ocr_thumb` (`adspy.media.tasks`), plano v5.

O motor é sempre falso: nenhum teste precisa do RapidOCR instalado nem de internet.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta

import pytest
from PIL import Image
from sqlalchemy import select

from adspy.jobs import handlers
from adspy.jobs.scheduler import set_setting
from adspy.media import ocr
from adspy.media import tasks as mt
from adspy.models import Creative, CreativeSensitive, Job, MediaAsset, Page

AGORA = datetime(2026, 10, 23, 15, 0, tzinfo=UTC)
CAIXA = [[0, 0], [10, 0], [10, 10], [0, 10]]


class MotorFalso:
    """Imita o `RapidOCR`: devolve `(linhas, tempos)` e guarda as imagens recebidas."""

    def __init__(self, linhas):
        self.linhas = linhas
        self.imagens: list = []

    def __call__(self, imagem):
        self.imagens.append(imagem)
        return self.linhas, [0.1, 0.1, 0.1]


@pytest.fixture(autouse=True)
def _motor_limpo():
    ocr.set_engine(None)
    yield
    ocr.set_engine(None)


@pytest.fixture
def sem_biblioteca(monkeypatch):
    """`import rapidocr_onnxruntime` falha (como no contêiner sem o extra `ocr`)."""
    monkeypatch.setitem(sys.modules, "rapidocr_onnxruntime", None)
    ocr.set_engine(None)


def _imagem(caminho, tamanho=(480, 600)):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", tamanho, (240, 240, 240)).save(caminho, "WEBP")
    return caminho


def _criativo(db, chave="c1") -> Creative:
    page = db.scalar(select(Page).where(Page.page_id == "pg")) or Page(page_id="pg", name="Loja")
    db.add(page)
    db.flush()
    c = Creative(creative_key=chave, page_id=page.id, destination="site", display_format="image",
                 body_text="Chá para o inchaço")
    db.add(c)
    db.flush()
    return c


def _com_miniatura(db, tmp_path, chave="c1", arquivo=True) -> Creative:
    c = _criativo(db, chave)
    rel = f"thumbs/{c.id}.webp"
    db.add(MediaAsset(creative_id=c.id, kind="thumb", position=0, status="ok", path=rel))
    db.flush()
    if arquivo:
        _imagem(tmp_path / rel)
    return c


def _ligar(db, **extra):
    set_setting(db, mt.SENSITIVE_SETTING, {"ocr_enabled": True, **extra})
    db.flush()


def _classificacoes(db) -> list[Job]:
    return list(db.scalars(select(Job).where(Job.kind == mt.CLASSIFY_SENSITIVE_KIND)))


# ------------------------------------------------------------------ módulo de OCR


def test_extract_text_filtra_confianca_e_junta_na_ordem():
    linhas = [
        [CAIXA, "Como ter", 0.93],
        [CAIXA, "ruído", 0.31],
        [CAIXA, "  cabelos   novos? ", 0.88],
        ["quebrado"],
        [CAIXA, "sem número", "x"],
        [CAIXA, "", 0.99],
    ]
    assert ocr.extract_text((linhas, [0.1])) == "Como ter cabelos novos?"
    assert ocr.extract_text(linhas) == "Como ter cabelos novos?"
    assert ocr.extract_text((None, None)) == ""
    assert ocr.extract_text(None) == ""
    longo = [[CAIXA, "a" * 1500, 0.9], [CAIXA, "b" * 1500, 0.9]]
    assert len(ocr.extract_text(longo)) == ocr.MAX_CHARS


def test_sem_biblioteca_levanta_ocr_unavailable_e_nao_quebra(sem_biblioteca, tmp_path):
    assert ocr.available() is False
    caminho = _imagem(tmp_path / "a.webp")
    with pytest.raises(ocr.OcrUnavailable, match="extra `ocr`"):
        ocr.ocr_image(caminho)
    with pytest.raises(ocr.OcrUnavailable):  # o motivo fica guardado: não tenta importar de novo
        ocr.ocr_image(caminho)


def test_ocr_image_reduz_imagem_grande_e_entrega_bgr(tmp_path):
    motor = MotorFalso([[CAIXA, "SÓ HOJE", 0.97]])
    ocr.set_engine(motor)
    assert ocr.available() is True
    caminho = tmp_path / "grande.png"
    Image.new("RGB", (2560, 1280), (255, 0, 0)).save(caminho)
    assert ocr.ocr_image(caminho) == "SÓ HOJE"
    (imagem,) = motor.imagens
    assert imagem.shape == (640, 1280, 3)
    assert tuple(imagem[0, 0]) == (0, 0, 255)  # vermelho em BGR


def test_imagem_ilegivel_levanta_ocr_image_error(tmp_path):
    ocr.set_engine(MotorFalso([]))
    caminho = tmp_path / "quebrada.webp"
    caminho.write_bytes(b"isto nao e imagem")
    with pytest.raises(ocr.OcrImageError, match="quebrada.webp"):
        ocr.ocr_image(caminho)


def test_modelo_em_ingles_sem_rede_usa_o_do_pacote(tmp_path, monkeypatch):
    import httpx

    def sem_rede(*a, **k):
        raise httpx.ConnectError("sem rede")

    monkeypatch.setattr(ocr.httpx, "stream", sem_rede)
    assert ocr.rec_model_path(tmp_path) is None
    # arquivo já baixado mas diferente do esperado: tenta baixar de novo (e cai no do pacote)
    pasta = tmp_path / "rapidocr"
    pasta.mkdir(exist_ok=True)
    (pasta / ocr.REC_MODEL_FILE).write_bytes(b"outro arquivo")
    assert ocr.rec_model_path(tmp_path) is None


def test_handlers_registrados():
    handlers.load_all()
    assert mt.OCR_KIND in handlers.HANDLERS


# ------------------------------------------------------------------ tarefa ocr_thumb


def test_desligado_por_padrao_nao_le_nada(db_session, tmp_path):
    motor = MotorFalso([[CAIXA, "texto", 0.9]])
    ocr.set_engine(motor)
    c = _com_miniatura(db_session, tmp_path)
    assert mt.ocr_thumb_creative(db_session, c.id, now=AGORA, media_dir=tmp_path) == "desligado"
    assert motor.imagens == []
    assert db_session.get(CreativeSensitive, c.id) is None
    assert _classificacoes(db_session) == []


def test_le_grava_e_pede_reclassificacao(db_session, tmp_path):
    ocr.set_engine(MotorFalso([[CAIXA, "ELE SÓ TINHA 30 DIAS", 0.91]]))
    _ligar(db_session)
    c = _com_miniatura(db_session, tmp_path)
    assert mt.ocr_thumb_creative(db_session, c.id, now=AGORA, media_dir=tmp_path) == "ok"
    linha = db_session.get(CreativeSensitive, c.id)
    assert linha.ocr_text == "ELE SÓ TINHA 30 DIAS" and linha.ocr_at == AGORA
    assert linha.status == "fora" and linha.method == "regra"  # a regra completa depois
    (job,) = _classificacoes(db_session)
    assert job.queue == mt.QUEUE_COMPUTE and job.payload == {"creative_ids": [c.id]}
    assert job.dedupe_key == f"classify_sensitive:{c.id}"
    # de novo antes de a regra rodar: não duplica a reclassificação
    assert mt.ocr_thumb_creative(db_session, c.id, now=AGORA, media_dir=tmp_path) == "ok"
    assert len(_classificacoes(db_session)) == 1


def test_linha_existente_so_ganha_o_texto(db_session, tmp_path):
    ocr.set_engine(MotorFalso([[CAIXA, "Tinnitus relief", 0.8]]))
    _ligar(db_session)
    c = _com_miniatura(db_session, tmp_path)
    db_session.add(CreativeSensitive(
        creative_id=c.id, status="sensivel", method="manual", niches=["audicao_zumbido"],
        primary_niche="audicao_zumbido", user_verdict="certo", do_not_model=True,
    ))
    db_session.flush()
    assert mt.ocr_thumb_creative(db_session, c.id, now=AGORA, media_dir=tmp_path) == "ok"
    linha = db_session.get(CreativeSensitive, c.id)
    assert linha.ocr_text == "Tinnitus relief"
    assert (linha.status, linha.method, linha.niches, linha.user_verdict, linha.do_not_model) == (
        "sensivel", "manual", ["audicao_zumbido"], "certo", True
    )


def test_sem_criativo_e_sem_miniatura(db_session, tmp_path):
    ocr.set_engine(MotorFalso([]))
    _ligar(db_session)
    assert mt.ocr_thumb_creative(db_session, 999, now=AGORA, media_dir=tmp_path) == "sem_criativo"
    c = _criativo(db_session)
    assert mt.ocr_thumb_creative(db_session, c.id, now=AGORA, media_dir=tmp_path) == (
        "sem_miniatura"
    )
    # registro da miniatura existe, mas o arquivo foi limpo do disco
    d = _com_miniatura(db_session, tmp_path, "c2", arquivo=False)
    assert mt.ocr_thumb_creative(db_session, d.id, now=AGORA, media_dir=tmp_path) == (
        "sem_miniatura"
    )
    assert _classificacoes(db_session) == []


def test_sem_biblioteca_termina_sem_erro_e_sem_gravar(db_session, tmp_path, sem_biblioteca):
    _ligar(db_session)
    c = _com_miniatura(db_session, tmp_path)
    assert mt.ocr_thumb_creative(db_session, c.id, now=AGORA, media_dir=tmp_path) == "sem_lib"
    assert db_session.get(CreativeSensitive, c.id) is None
    assert _classificacoes(db_session) == []


def test_imagem_quebrada_grava_vazio_para_nao_repetir(db_session, tmp_path):
    ocr.set_engine(MotorFalso([[CAIXA, "nunca", 0.9]]))
    _ligar(db_session)
    c = _com_miniatura(db_session, tmp_path)
    (tmp_path / f"thumbs/{c.id}.webp").write_bytes(b"corrompida")
    assert mt.ocr_thumb_creative(db_session, c.id, now=AGORA, media_dir=tmp_path) == (
        "erro_imagem"
    )
    linha = db_session.get(CreativeSensitive, c.id)
    assert linha.ocr_text == "" and linha.ocr_at == AGORA
    assert len(_classificacoes(db_session)) == 1


def test_teto_do_dia(db_session, tmp_path):
    ocr.set_engine(MotorFalso([[CAIXA, "x", 0.9]]))
    _ligar(db_session, ocr_daily_max=1)
    lido = _criativo(db_session, "lido")
    db_session.add(CreativeSensitive(creative_id=lido.id, ocr_text="a", ocr_at=AGORA))
    c = _com_miniatura(db_session, tmp_path)
    assert mt.ocr_thumb_creative(db_session, c.id, now=AGORA, media_dir=tmp_path) == "teto"
    assert mt.ocr_done_today(db_session, AGORA) == 1
    # no dia seguinte o teto zera
    amanha = AGORA + timedelta(days=1)
    assert mt.ocr_done_today(db_session, amanha) == 0
    assert mt.ocr_thumb_creative(db_session, c.id, now=amanha, media_dir=tmp_path) == "ok"


def test_teto_invalido_usa_o_padrao(db_session, tmp_path):
    ocr.set_engine(MotorFalso([[CAIXA, "x", 0.9]]))
    _ligar(db_session, ocr_daily_max="muitos")
    c = _com_miniatura(db_session, tmp_path)
    assert mt.ocr_thumb_creative(db_session, c.id, now=AGORA, media_dir=tmp_path) == "ok"
