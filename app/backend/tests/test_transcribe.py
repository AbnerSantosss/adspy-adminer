"""Transcrição local (`adspy.modeling.transcribe`): modelo falso, sem ffmpeg e sem rede."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from adspy.jobs import handlers, queue, worker
from adspy.media import tasks as mt
from adspy.modeling import transcribe as tr
from adspy.models import Creative, CreativeAnalysis, Job, MediaAsset, Page
from adspy.scoring.tasks import enqueue_transcriptions

FALA = (
    "Você já tentou de tudo para acabar com a dor nas costas e nada funcionou? "
    "Conheça o método que mudou a vida de milhares de pessoas em apenas sete dias."
)


class FakeWhisper:
    """Imita `faster_whisper.WhisperModel.transcribe`: (gerador de segmentos, info)."""

    def __init__(self, segmentos, language="pt", duration=30.0):
        self.segmentos = segmentos
        self.language = language
        self.duration = duration
        self.chamadas: list[str] = []

    def transcribe(self, path, **kwargs):
        self.chamadas.append(path)
        gerador = (SimpleNamespace(start=a, end=b, text=t) for a, b, t in self.segmentos)
        return gerador, SimpleNamespace(language=self.language, duration=self.duration)


def modelo_com_fala():
    return FakeWhisper(
        [
            (0.0, 4.2, " Você já tentou de tudo para acabar com a dor nas costas "),
            (4.2, 9.84, "e nada funcionou? Conheça o método que mudou a vida de milhares"),
            (9.84, 14.0, "de pessoas em apenas sete dias."),
        ]
    )


@pytest.fixture
def sem_ffmpeg(monkeypatch):
    chamadas = []
    monkeypatch.setattr(tr, "has_audio_stream", lambda video: True)  # sem ffprobe

    def falso(video, wav):
        chamadas.append((str(video), str(wav)))
        Path(wav).write_bytes(b"RIFF")

    monkeypatch.setattr(tr, "extract_audio", falso)
    return chamadas


@pytest.fixture
def midia(tmp_path, monkeypatch):
    monkeypatch.setattr(tr.settings, "media_dir", str(tmp_path))
    return tmp_path


def _criativo(db, chave="k1", **kw) -> Creative:
    page = Page(page_id=f"pg-{chave}", name="Loja")
    db.add(page)
    db.flush()
    kw.setdefault("qualified", True)
    c = Creative(creative_key=chave, page_id=page.id, destination="site",
                 display_format="video", **kw)
    db.add(c)
    db.flush()
    return c


def _video(db, base: Path, creative: Creative, status="ok", arquivo=True) -> MediaAsset:
    rel = f"{creative.id % 1000}/{creative.id}/video-0.mp4"
    if arquivo:
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        (base / rel).write_bytes(b"VIDEO")
    asset = MediaAsset(creative_id=creative.id, kind="video", position=0, path=rel,
                       status=status, duration_s=14.0)
    db.add(asset)
    db.flush()
    return asset


def _jobs(db, kind="transcribe") -> list[Job]:
    return list(db.execute(select(Job).where(Job.kind == kind).order_by(Job.id)).scalars())


# ------------------------------------------------------------------ transcribe_file


def test_transcribe_file_devolve_texto_segmentos_e_tempos(sem_ffmpeg, tmp_path):
    res = tr.transcribe_file(tmp_path / "v.mp4", model=modelo_com_fala())
    assert res.language == "pt"
    assert res.duration_s == 30.0
    assert res.text.startswith("Você já tentou de tudo") and res.text.endswith("sete dias.")
    assert res.segments[0] == {
        "start": 0.0, "end": 4.2, "text": "Você já tentou de tudo para acabar com a dor nas costas",
    }
    assert [s["start"] for s in res.segments] == [0.0, 4.2, 9.84]
    assert res.elapsed_s >= 0 and res.words > 10
    assert len(sem_ffmpeg) == 1  # o áudio foi extraído uma vez (arquivo temporário)


def test_transcribe_file_sem_fala_nao_da_erro(sem_ffmpeg, tmp_path):
    modelo = FakeWhisper([(1.0, 2.0, "música"), (3.0, 4.0, "ah")], language="en")
    res = tr.transcribe_file(tmp_path / "v.mp4", model=modelo)
    assert res.text == "" and res.segments == []


def test_adaptador_entrega_o_audio_como_vetor_sem_passar_pelo_pyav(tmp_path):
    import struct
    import wave

    wav = tmp_path / "a.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(struct.pack("<3h", 0, 16384, -16384))  # 0, +0,5, -0,5
    audio = tr.read_wav(wav)
    assert audio.dtype.name == "float32" and list(audio) == [0.0, 0.5, -0.5]

    recebido = {}

    class Falso:
        def transcribe(self, entrada, **kw):
            recebido["entrada"] = entrada
            return iter([]), SimpleNamespace(language="pt", duration=0.0)

    tr._WhisperAdapter(Falso()).transcribe(str(wav), beam_size=5)
    assert len(recebido["entrada"]) == 3  # vetor, não caminho


# ------------------------------------------------------------------ transcribe_creative


def test_transcribe_creative_grava_texto_segmentos_e_idioma(db_session, midia, sem_ffmpeg):
    c = _criativo(db_session)
    _video(db_session, midia, c)
    agora = datetime(2026, 10, 4, 12, 0, tzinfo=UTC)

    assert tr.transcribe_creative(db_session, c.id, model=modelo_com_fala(), now=agora) == "ok"
    db_session.commit()

    a = db_session.get(CreativeAnalysis, c.id)
    assert a.transcript.startswith("Você já tentou") and a.language == "pt"
    assert [s["start"] for s in a.segments] == [0.0, 4.2, 9.84]
    assert a.segments[1]["end"] == 9.84
    assert a.segments[2]["text"] == "de pessoas em apenas sete dias."
    assert a.transcribed_at == agora
    assert a.anatomy is None and float(a.cost_usd) == 0


def test_transcribe_creative_sem_fala_grava_texto_vazio(db_session, midia, sem_ffmpeg):
    c = _criativo(db_session)
    _video(db_session, midia, c)
    modelo = FakeWhisper([(0.0, 2.0, "oi tudo bem")])  # 3 palavras: abaixo de 10

    assert tr.transcribe_creative(db_session, c.id, model=modelo) == "no_speech"
    a = db_session.get(CreativeAnalysis, c.id)
    assert a.transcript == "" and a.segments == [] and a.transcribed_at is not None


def test_transcribe_creative_sem_video_nao_da_erro(db_session, midia, sem_ffmpeg):
    c = _criativo(db_session)
    assert tr.transcribe_creative(db_session, c.id, model=modelo_com_fala()) == "no_video"
    assert db_session.get(CreativeAnalysis, c.id) is None
    # vídeo não baixado (status) ou arquivo sumido do disco também não contam
    _video(db_session, midia, c, status="expired")
    assert tr.transcribe_creative(db_session, c.id, model=modelo_com_fala()) == "no_video"


def test_transcribe_creative_arquivo_sumido_do_disco(db_session, midia, sem_ffmpeg):
    c = _criativo(db_session)
    _video(db_session, midia, c, arquivo=False)
    assert tr.transcribe_creative(db_session, c.id, model=modelo_com_fala()) == "no_video"


def test_transcribe_creative_inexistente(db_session, midia):
    assert tr.transcribe_creative(db_session, 999, model=modelo_com_fala()) == "missing"


def test_transcribe_creative_mantem_anatomia_e_atualiza_linha(db_session, midia, sem_ffmpeg):
    c = _criativo(db_session)
    _video(db_session, midia, c)
    db_session.add(CreativeAnalysis(creative_id=c.id, anatomy={"resumo": "x"}, cost_usd=0.5,
                                    transcript="antigo", transcript_pt="velho"))
    db_session.flush()

    tr.transcribe_creative(db_session, c.id, model=modelo_com_fala())
    db_session.commit()
    a = db_session.get(CreativeAnalysis, c.id)
    # texto novo: a anatomia continua, marcada como desatualizada
    assert a.anatomy == {"resumo": "x", "desatualizada": True} and float(a.cost_usd) == 0.5
    assert a.transcript.startswith("Você já") and a.transcript_pt is None


# ------------------------------------------------------------------ tarefa


def test_handler_transcribe_roda_pela_fila(db_session, test_sessionmaker, midia, sem_ffmpeg,
                                           monkeypatch):
    monkeypatch.setattr(worker, "SessionLocal", test_sessionmaker)
    monkeypatch.setattr(tr, "get_model", modelo_com_fala)
    handlers.load_all()
    assert "transcribe" in handlers.HANDLERS and "analyze_creative" in handlers.HANDLERS

    c = _criativo(db_session)
    _video(db_session, midia, c)
    job = queue.enqueue(db_session, "analyze", "transcribe", {"creative_id": c.id},
                        dedupe_key=f"transcribe:{c.id}")
    assert queue.enqueue(db_session, "analyze", "transcribe", {"creative_id": c.id},
                         dedupe_key=f"transcribe:{c.id}") is None  # dedupe
    db_session.commit()
    job_id = job.id

    assert worker.process_one(["analyze"]) is True

    db_session.expire_all()
    assert db_session.get(Job, job_id).status == "done"
    assert db_session.get(CreativeAnalysis, c.id).transcript.startswith("Você já")


def test_handler_transcribe_sem_video_termina_sem_erro(db_session, test_sessionmaker, monkeypatch):
    monkeypatch.setattr(worker, "SessionLocal", test_sessionmaker)
    handlers.load_all()
    c = _criativo(db_session)
    job = queue.enqueue(db_session, "analyze", "transcribe", {"creative_id": c.id},
                        dedupe_key=f"transcribe:{c.id}")
    db_session.commit()
    job_id = job.id
    worker.process_one(["analyze"])
    db_session.expire_all()
    assert db_session.get(Job, job_id).status == "done"


# ------------------------------------------------------------------ disparo automático


@pytest.fixture
def baixa_video(tmp_path, monkeypatch):
    """`fetch_media` com download e ffprobe falsos."""
    monkeypatch.setattr(mt.settings, "media_dir", str(tmp_path))

    def baixa(url, dest, **kw):
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(b"VIDEO" * 100)
        return 500

    monkeypatch.setattr(mt, "probe_video", lambda p: (12.5, 720, 1280))
    mt.set_file_downloader(baixa)
    yield
    mt.set_file_downloader(None)


RAW_VIDEO = {"snapshot": {"videos": [{"video_hd_url": "https://cdn/hd.mp4",
                                       "video_sd_url": "https://cdn/sd.mp4"}]}}


def _com_anuncio(db, c: Creative) -> None:
    from adspy.models import Ad

    db.add(Ad(ad_archive_id=f"ad-{c.creative_key}", creative_id=c.id, page_id=c.page_id,
              raw=RAW_VIDEO))
    db.flush()


@pytest.mark.parametrize("selo", ["validado", "ascensao", "campeao"])
def test_fetch_media_enfileira_transcricao_para_selo_validado_ou_mais(
    db_session, baixa_video, selo
):
    c = _criativo(db_session, badge=selo, media_status="thumb")
    _com_anuncio(db_session, c)
    assert mt.fetch_media_creative(db_session, c.id) == "full"
    db_session.commit()
    (job,) = _jobs(db_session)
    assert job.queue == "analyze" and job.payload == {"creative_id": c.id}
    assert job.dedupe_key == f"transcribe:{c.id}"


def test_fetch_media_nao_enfileira_transcricao_para_selo_teste(db_session, baixa_video):
    c = _criativo(db_session, badge="teste", media_status="thumb")
    _com_anuncio(db_session, c)
    mt.fetch_media_creative(db_session, c.id)
    assert _jobs(db_session) == []


def test_fetch_media_nao_repete_transcricao_ja_feita(db_session, baixa_video):
    c = _criativo(db_session, badge="campeao", media_status="thumb")
    _com_anuncio(db_session, c)
    db_session.add(
        CreativeAnalysis(creative_id=c.id, transcript="", transcribed_at=datetime.now(UTC))
    )
    db_session.flush()
    mt.fetch_media_creative(db_session, c.id)
    assert _jobs(db_session) == []


def test_enqueue_transcriptions_so_selo_validado_com_video_e_sem_transcricao(
    db_session, midia
):
    ok = _criativo(db_session, "ok", badge="validado")
    _video(db_session, midia, ok)
    teste = _criativo(db_session, "teste", badge="teste")
    _video(db_session, midia, teste)
    sem_video = _criativo(db_session, "sv", badge="campeao")
    feito = _criativo(db_session, "feito", badge="campeao")
    _video(db_session, midia, feito)
    db_session.add(CreativeAnalysis(creative_id=feito.id, transcribed_at=datetime.now(UTC)))
    expirado = _criativo(db_session, "exp", badge="campeao")
    _video(db_session, midia, expirado, status="expired")
    assert sem_video.id  # sem mídia nenhuma
    db_session.flush()

    assert enqueue_transcriptions(db_session) == 1
    db_session.commit()
    (job,) = _jobs(db_session)
    assert job.payload == {"creative_id": ok.id} and job.queue == "analyze"
    assert enqueue_transcriptions(db_session) == 0  # dedupe: já está na fila
    assert enqueue_transcriptions(db_session, [teste.id]) == 0
    assert enqueue_transcriptions(db_session, []) == 0


# ------------------------------------------------------------------ vídeo sem áudio

SEM_STREAM = (
    "[out#0/wav @ 0x5581] Output file does not contain any stream\n"
    "Error opening output file /tmp/adspy-audio-x/audio.wav."
)


def _proc(returncode=0, stdout="", stderr=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


def test_has_audio_stream_le_a_resposta_do_ffprobe(monkeypatch):
    comandos = []

    def roda(saida):
        def falso(cmd, **kw):
            comandos.append(cmd)
            if isinstance(saida, Exception):
                raise saida
            return saida

        return falso

    monkeypatch.setattr(tr.subprocess, "run", roda(_proc(stdout="1\n")))
    assert tr.has_audio_stream("v.mp4") is True
    assert comandos[0][0] == "ffprobe" and "-select_streams" in comandos[0]
    monkeypatch.setattr(tr.subprocess, "run", roda(_proc(stdout="")))
    assert tr.has_audio_stream("v.mp4") is False  # leu o vídeo e não achou faixa de áudio
    monkeypatch.setattr(tr.subprocess, "run", roda(_proc(returncode=1, stderr="Invalid data")))
    assert tr.has_audio_stream("v.mp4") is None  # não deu para saber
    monkeypatch.setattr(tr.subprocess, "run", roda(FileNotFoundError("ffprobe")))
    assert tr.has_audio_stream("v.mp4") is None


def test_extract_audio_reconhece_video_sem_audio_pela_mensagem(monkeypatch, tmp_path):
    monkeypatch.setattr(tr.subprocess, "run", lambda cmd, **kw: _proc(234, stderr=SEM_STREAM))
    with pytest.raises(tr.NoAudioError):
        tr.extract_audio(tmp_path / "v.mp4", tmp_path / "a.wav")

    monkeypatch.setattr(tr.subprocess, "run", lambda cmd, **kw: _proc(1, stderr="moov atom"))
    with pytest.raises(tr.TranscribeError) as erro:
        tr.extract_audio(tmp_path / "v.mp4", tmp_path / "a.wav")
    assert not isinstance(erro.value, tr.NoAudioError)  # outras falhas continuam sendo erro


def test_transcribe_file_sem_audio_pelo_ffprobe_nem_chama_o_whisper(monkeypatch, tmp_path):
    monkeypatch.setattr(tr, "has_audio_stream", lambda video: False)

    def nao_pode(*a, **kw):
        raise AssertionError("não devia extrair áudio de vídeo mudo")

    monkeypatch.setattr(tr, "extract_audio", nao_pode)
    modelo = modelo_com_fala()
    res = tr.transcribe_file(tmp_path / "v.mp4", model=modelo)
    assert res.no_audio is True and res.text == "" and res.segments == []
    assert res.language is None and modelo.chamadas == []


def test_transcribe_file_sem_audio_pela_mensagem_do_ffmpeg(monkeypatch, tmp_path):
    monkeypatch.setattr(tr, "has_audio_stream", lambda video: None)  # ffprobe não respondeu
    monkeypatch.setattr(tr.subprocess, "run", lambda cmd, **kw: _proc(234, stderr=SEM_STREAM))
    modelo = modelo_com_fala()
    res = tr.transcribe_file(tmp_path / "v.mp4", model=modelo)
    assert res.no_audio is True and res.text == "" and modelo.chamadas == []


def test_transcribe_creative_sem_audio_grava_vazio_e_marca(db_session, midia, monkeypatch):
    monkeypatch.setattr(tr, "has_audio_stream", lambda video: False)
    c = _criativo(db_session)
    _video(db_session, midia, c)

    assert tr.transcribe_creative(db_session, c.id, model=modelo_com_fala()) == "no_audio"
    db_session.commit()
    a = db_session.get(CreativeAnalysis, c.id)
    assert a.no_audio is True and a.transcript == "" and a.segments == []
    assert a.language is None and a.transcribed_at is not None
    assert tr.already_transcribed(db_session, c.id)  # não volta para a fila automática

    # se o arquivo for trocado por um com áudio, a marca sai
    monkeypatch.setattr(tr, "has_audio_stream", lambda video: True)
    monkeypatch.setattr(tr, "extract_audio", lambda v, w: Path(w).write_bytes(b"RIFF"))
    assert tr.transcribe_creative(db_session, c.id, model=modelo_com_fala()) == "ok"
    assert db_session.get(CreativeAnalysis, c.id).no_audio is False


def test_handler_transcribe_video_sem_audio_termina_com_sucesso(
    db_session, test_sessionmaker, midia, monkeypatch
):
    monkeypatch.setattr(worker, "SessionLocal", test_sessionmaker)
    monkeypatch.setattr(tr, "has_audio_stream", lambda video: None)
    monkeypatch.setattr(tr.subprocess, "run", lambda cmd, **kw: _proc(234, stderr=SEM_STREAM))
    monkeypatch.setattr(tr, "get_model", modelo_com_fala)
    handlers.load_all()
    c = _criativo(db_session)
    _video(db_session, midia, c)
    job = queue.enqueue(db_session, "analyze", "transcribe", {"creative_id": c.id},
                        dedupe_key=f"transcribe:{c.id}")
    db_session.commit()
    job_id = job.id

    assert worker.process_one(["analyze"]) is True

    db_session.expire_all()
    feito = db_session.get(Job, job_id)
    assert feito.status == "done" and not feito.last_error
    assert db_session.get(CreativeAnalysis, c.id).no_audio is True


def test_api_expoe_no_audio_no_dossie(client, db_session):
    c = _criativo(db_session)
    db_session.add(CreativeAnalysis(creative_id=c.id, transcript="", segments=[],
                                    no_audio=True, transcribed_at=datetime.now(UTC)))
    db_session.commit()
    d = client.get(f"/api/creatives/{c.id}").json()
    assert d["analysis"]["no_audio"] is True and d["analysis"]["transcript"] == ""
