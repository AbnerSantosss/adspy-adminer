"""Transcrição local de vídeos (plano-backend §11.1). Não usa IA paga nem internet.

Fluxo: `ffmpeg` extrai o áudio (mono, 16 kHz) -> `faster-whisper` (CPU, int8) transcreve com
tempos -> grava em `creative_analyses` (transcript, segments, language, transcribed_at).

O modelo é baixado na primeira vez para `MODELS_DIR` (volume `/data/models`) e fica em cache no
processo. Vídeo sem fala (menos de 10 palavras no total) grava `transcript = ''` e segue.

Vídeo sem faixa de áudio (anúncio mudo, só texto na tela) é caso normal: antes de extrair, o
`ffprobe` confere se há áudio; se não houver (ou se o ffmpeg disser que a saída "does not contain
any stream"), grava `transcript = ''`, `no_audio = true` e a tarefa termina com sucesso.

Testes passam `model=` (objeto com `.transcribe(path, ...)`) e trocam `extract_audio`.
"""

from __future__ import annotations

import logging
import subprocess
import tempfile
import time
import wave
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.jobs import queue
from adspy.jobs.scheduler import utcnow
from adspy.media.paths import media_base
from adspy.models import Creative, CreativeAnalysis, Job, MediaAsset

log = logging.getLogger(__name__)

QUEUE_ANALYZE = "analyze"
MIN_WORDS = 10  # abaixo disto o vídeo é tratado como sem fala
FFMPEG_TIMEOUT_S = 600
FFPROBE_TIMEOUT_S = 60
# como o ffmpeg avisa que o vídeo não tem faixa de áudio para extrair
NO_AUDIO_MARKERS = ("does not contain any stream", "matches no streams")
AUTO_PRIORITY = 120  # abaixo das tarefas pedidas pelo usuário (prioridade 10)


class TranscribeError(RuntimeError):
    """Falha ao preparar ou transcrever o áudio (ffmpeg ausente, arquivo ilegível...)."""


class NoAudioError(TranscribeError):
    """O vídeo não tem faixa de áudio. Não é falha: quem chama grava a transcrição vazia."""


@dataclass
class TranscriptResult:
    text: str
    segments: list[dict[str, Any]] = field(default_factory=list)
    language: str | None = None
    duration_s: float = 0.0
    elapsed_s: float = 0.0
    no_audio: bool = False  # o vídeo não tem faixa de áudio (anúncio mudo)

    @property
    def words(self) -> int:
        return len(self.text.split())


_model: Any = None
_model_name: str | None = None


def read_wav(path: Path | str):
    """Lê o WAV mono 16 kHz (16 bits) gerado pelo ffmpeg como vetor float32 em [-1, 1]."""
    import numpy as np

    with wave.open(str(path), "rb") as w:
        quadros = w.readframes(w.getnframes())
    return np.frombuffer(quadros, dtype=np.int16).astype(np.float32) / 32768.0


class _WhisperAdapter:
    """Passa o áudio já decodificado (vetor) ao faster-whisper.

    O `faster-whisper` 1.2.x decodifica caminhos com `av.open(..., metadata_errors=...)`, argumento
    que o PyAV instalado não aceita. Como o ffmpeg já entrega o WAV, evitamos o PyAV por completo.
    """

    def __init__(self, model: Any) -> None:
        self._model = model

    def transcribe(self, wav_path: str, **kwargs: Any):
        return self._model.transcribe(read_wav(wav_path), **kwargs)


def get_model() -> Any:
    """Modelo Whisper em cache de módulo. Baixa para `MODELS_DIR` na primeira vez."""
    global _model, _model_name
    nome = settings.whisper_model
    if _model is None or _model_name != nome:
        from faster_whisper import WhisperModel  # import tardio: pesado e só usado aqui

        Path(settings.models_dir).mkdir(parents=True, exist_ok=True)
        log.info("Carregando o modelo de transcrição '%s' (o primeiro uso baixa o arquivo)", nome)
        inicio = time.monotonic()
        _model = _WhisperAdapter(
            WhisperModel(nome, device="cpu", compute_type="int8", download_root=settings.models_dir)
        )
        _model_name = nome
        log.info("Modelo '%s' pronto em %.1fs", nome, time.monotonic() - inicio)
    return _model


def has_audio_stream(video_path: Path | str) -> bool | None:
    """O vídeo tem faixa de áudio? Pergunta ao `ffprobe`.

    Devolve None quando não dá para saber (ffprobe ausente, demorou ou não leu o arquivo): aí
    quem chama tenta a extração mesmo assim e reconhece o "sem áudio" pela mensagem do ffmpeg.
    """
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "a",
        "-show_entries", "stream=index", "-of", "csv=p=0", str(video_path),
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=FFPROBE_TIMEOUT_S, check=False
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        log.info("ffprobe indisponível para conferir o áudio (%s); seguindo com o ffmpeg", exc)
        return None
    if proc.returncode != 0:
        return None
    return bool((proc.stdout or "").strip())


def extract_audio(video_path: Path | str, out_wav: Path | str) -> None:
    """Extrai o áudio do vídeo em WAV mono 16 kHz com `ffmpeg`.

    Levanta `NoAudioError` se o vídeo não tiver faixa de áudio e `TranscribeError` nas demais
    falhas.
    """
    cmd = [
        "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
        "-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000", str(out_wav),
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=FFMPEG_TIMEOUT_S, check=False
        )
    except FileNotFoundError as exc:
        raise TranscribeError("O ffmpeg não está instalado neste contêiner.") from exc
    except subprocess.TimeoutExpired as exc:
        raise TranscribeError("O ffmpeg demorou demais para extrair o áudio.") from exc
    if proc.returncode != 0 or not Path(out_wav).is_file():
        saida = proc.stderr or ""
        if any(m in saida for m in NO_AUDIO_MARKERS):
            raise NoAudioError("O vídeo não tem faixa de áudio.")
        raise TranscribeError(
            "Não foi possível extrair o áudio do vídeo: " + (proc.stderr or "").strip()[-300:]
        )


def transcribe_file(video_path: Path | str, *, model: Any = None) -> TranscriptResult:
    """Transcreve um arquivo de vídeo. Sem fala (< 10 palavras) devolve texto e segmentos vazios.

    Sem faixa de áudio devolve texto vazio com `no_audio=True` (sem rodar o Whisper).
    """
    inicio = time.monotonic()
    if has_audio_stream(video_path) is False:
        return _sem_audio(inicio)
    with tempfile.TemporaryDirectory(prefix="adspy-audio-") as tmp:
        wav = Path(tmp) / "audio.wav"
        try:
            extract_audio(video_path, wav)
        except NoAudioError:
            return _sem_audio(inicio)
        modelo = model if model is not None else get_model()
        brutos, info = modelo.transcribe(str(wav), beam_size=5, vad_filter=True)
        segmentos: list[dict[str, Any]] = []
        for seg in brutos:  # é um gerador: a transcrição de fato acontece aqui
            texto = (getattr(seg, "text", "") or "").strip()
            if not texto:
                continue
            segmentos.append(
                {
                    "start": round(float(seg.start), 2),
                    "end": round(float(seg.end), 2),
                    "text": texto,
                }
            )
    texto_total = " ".join(s["text"] for s in segmentos).strip()
    duracao = float(getattr(info, "duration", 0) or 0)
    if not duracao and segmentos:
        duracao = segmentos[-1]["end"]
    idioma = getattr(info, "language", None)
    if len(texto_total.split()) < MIN_WORDS:
        texto_total, segmentos = "", []
    return TranscriptResult(
        text=texto_total,
        segments=segmentos,
        language=idioma,
        duration_s=round(duracao, 2),
        elapsed_s=round(time.monotonic() - inicio, 2),
    )


def _sem_audio(inicio: float) -> TranscriptResult:
    return TranscriptResult(
        text="", segments=[], language=None, no_audio=True,
        elapsed_s=round(time.monotonic() - inicio, 2),
    )


def find_video(session: Session, creative_id: int, media_dir: Path | str | None = None):
    """`MediaAsset` do vídeo arquivado (status ok e arquivo no disco), ou None."""
    asset = session.execute(
        select(MediaAsset)
        .where(
            MediaAsset.creative_id == creative_id,
            MediaAsset.kind == "video",
            MediaAsset.status == "ok",
            MediaAsset.path.is_not(None),
        )
        .order_by(MediaAsset.position)
        .limit(1)
    ).scalar_one_or_none()
    if asset is None:
        return None, None
    caminho = media_base(media_dir) / asset.path
    return asset, caminho if caminho.is_file() else None


def has_archived_video(session: Session, creative_id: int) -> bool:
    return (
        session.execute(
            select(MediaAsset.id)
            .where(
                MediaAsset.creative_id == creative_id,
                MediaAsset.kind == "video",
                MediaAsset.status == "ok",
            )
            .limit(1)
        ).first()
        is not None
    )


def transcribe_creative(
    session: Session,
    creative_id: int,
    *,
    model: Any = None,
    now: datetime | None = None,
    media_dir: Path | str | None = None,
) -> str:
    """Transcreve o vídeo arquivado do criativo e grava em `creative_analyses`.

    Devolve "ok", "no_speech" (gravou texto vazio), "no_audio" (vídeo sem faixa de áudio: gravou
    texto vazio e `no_audio = true`), "no_video" ou "missing" (criativo não existe).
    Não faz commit e não apaga a `anatomy` que já exista.
    """
    if session.get(Creative, creative_id) is None:
        log.warning("transcribe: criativo %s não existe mais; ignorado", creative_id)
        return "missing"
    asset, caminho = find_video(session, creative_id, media_dir)
    if asset is None or caminho is None:
        log.info("transcribe: criativo %s sem vídeo arquivado; nada a fazer", creative_id)
        return "no_video"

    res = transcribe_file(caminho, model=model)
    if res.no_audio:
        log.info("Transcrição do criativo %s: o vídeo não tem áudio; gravada vazia", creative_id)
    else:
        razao = res.elapsed_s / res.duration_s if res.duration_s else 0.0
        log.info(
            "Transcrição do criativo %s: vídeo de %.1fs transcrito em %.1fs (%.2f vezes a "
            "duração), idioma %s, %s palavras",
            creative_id, res.duration_s, res.elapsed_s, razao, res.language or "?", res.words,
        )

    analysis = session.get(CreativeAnalysis, creative_id)
    if analysis is None:
        analysis = CreativeAnalysis(creative_id=creative_id, cost_usd=0)
        session.add(analysis)
    if (analysis.transcript or "") != res.text:
        analysis.transcript_pt = None  # a tradução antiga não vale para o texto novo
        if isinstance(analysis.anatomy, dict) and analysis.anatomy:
            # a anatomia foi feita com a fala antiga: a tela oferece refazer
            # (mesma marca de `analyze.mark_outdated`; importar daqui criaria ciclo)
            analysis.anatomy = {**analysis.anatomy, "desatualizada": True}
    analysis.transcript = res.text
    analysis.segments = res.segments
    analysis.language = res.language if res.text else None
    analysis.no_audio = res.no_audio
    analysis.transcribed_at = now or utcnow()
    session.flush()
    if res.no_audio:
        return "no_audio"
    return "ok" if res.text else "no_speech"


def enqueue_transcribe(session: Session, creative_id: int, *, priority: int = AUTO_PRIORITY):
    """Enfileira `transcribe` (dedupe `transcribe:<id>`). Sem commit. Devolve a tarefa ou None."""
    job: Job | None = queue.enqueue(
        session, QUEUE_ANALYZE, "transcribe", {"creative_id": int(creative_id)},
        dedupe_key=f"transcribe:{int(creative_id)}", priority=priority,
    )
    return job


def already_transcribed(session: Session, creative_id: int) -> bool:
    return (
        session.execute(
            select(CreativeAnalysis.creative_id).where(
                CreativeAnalysis.creative_id == creative_id,
                CreativeAnalysis.transcribed_at.is_not(None),
            )
        ).first()
        is not None
    )
