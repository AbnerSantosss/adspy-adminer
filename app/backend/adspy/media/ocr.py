"""Texto gravado na miniatura do anúncio (OCR), plano v5 (N3).

Muitas ofertas de nicho sensível escrevem a promessa só na imagem. O motor é o RapidOCR
(`rapidocr-onnxruntime` 1.x: onnxruntime, só CPU), instalado pelo extra opcional `ocr`
(`pip install .[ocr]`). Sem ele, `ocr_image` levanta `OcrUnavailable` e a tarefa `ocr_thumb`
(`adspy.media.tasks`) termina sem erro, só registrando o motivo no log.

Regras:
- o import do RapidOCR é preguiçoso (nunca no topo): este módulo carrega com ou sem a biblioteca;
- o motor fica em cache de módulo (carrega uma vez por processo, ~110 MB);
- o reconhecedor de texto padrão do pacote é o chinês, que lê letras latinas mas come os espaços
  ("Comotertantoscabelinhos"); por isso, na primeira vez, baixa para `MODELS_DIR/rapidocr/` o
  reconhecedor em inglês (`en_PP-OCRv3`, 9 MB, conferido por sha256), que separa as palavras.
  Sem rede ou com arquivo diferente, segue com o do pacote (mesmo precedente do Whisper);
- só entram trechos com confiança >= `MIN_CONFIDENCE`, na ordem de leitura, até `MAX_CHARS`.

`set_engine()` troca o motor (testes).
"""

from __future__ import annotations

import hashlib
import logging
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from adspy.config import settings

log = logging.getLogger(__name__)

MIN_CONFIDENCE = 0.5
MAX_CHARS = 2000
MAX_SIDE = 1280  # miniaturas têm 480 px de largura; imagens maiores são reduzidas antes
OCR_THREADS = 2  # o worker-geral divide a CPU com mídia, nota e IA

REC_MODEL_FILE = "en_PP-OCRv3_rec_infer.onnx"
REC_MODEL_URL = f"https://huggingface.co/SWHL/RapidOCR/resolve/main/PP-OCRv3/{REC_MODEL_FILE}"
REC_MODEL_SHA256 = "ef7abd8bd3629ae57ea2c28b425c1bd258a871b93fd2fe7c433946ade9b5d9ea"
REC_MODEL_TIMEOUT_S = 60

Engine = Callable[[Any], Any]


class OcrUnavailable(RuntimeError):
    """A biblioteca de OCR não está instalada ou não carregou."""


class OcrImageError(ValueError):
    """O arquivo não abre como imagem."""


_engine: Engine | None = None
_engine_error: str | None = None
_lock = threading.Lock()


def set_engine(engine: Engine | None) -> None:
    """Troca o motor (testes). `None` volta ao RapidOCR, carregado no próximo uso."""
    global _engine, _engine_error
    _engine = engine
    _engine_error = None


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def rec_model_path(models_dir: str | Path | None = None) -> Path | None:
    """O reconhecedor em inglês (baixado na primeira vez). None: usar o que vem no pacote."""
    pasta = Path(models_dir or settings.models_dir) / "rapidocr"
    destino = pasta / REC_MODEL_FILE
    try:
        if destino.is_file() and _sha256(destino) == REC_MODEL_SHA256:
            return destino
        pasta.mkdir(parents=True, exist_ok=True)
        log.info("OCR: baixando o reconhecedor %s (uma vez só)", REC_MODEL_FILE)
        parcial = destino.with_suffix(".part")
        with httpx.stream(
            "GET", REC_MODEL_URL, follow_redirects=True, timeout=REC_MODEL_TIMEOUT_S
        ) as resp:
            resp.raise_for_status()
            with parcial.open("wb") as f:
                for bloco in resp.iter_bytes():
                    f.write(bloco)
        if _sha256(parcial) != REC_MODEL_SHA256:
            parcial.unlink(missing_ok=True)
            log.warning("OCR: %s baixado não confere (sha256); usando o do pacote", REC_MODEL_FILE)
            return None
        parcial.replace(destino)
        return destino
    except (OSError, httpx.HTTPError) as exc:
        log.warning("OCR: sem o reconhecedor %s (%s); usando o do pacote", REC_MODEL_FILE, exc)
        return None


def _load_engine() -> Engine:
    global _engine, _engine_error
    if _engine is not None:
        return _engine
    if _engine_error:
        raise OcrUnavailable(_engine_error)
    with _lock:
        if _engine is not None:
            return _engine
        try:
            from rapidocr_onnxruntime import RapidOCR  # import tardio: extra opcional `ocr`
        except Exception as exc:  # ImportError, ou biblioteca nativa do OpenCV ausente
            _engine_error = (
                f"biblioteca de OCR indisponível ({type(exc).__name__}: {exc}). "
                "Instale o extra `ocr` (rapidocr-onnxruntime) no worker-geral."
            )
            raise OcrUnavailable(_engine_error) from None
        opcoes: dict[str, Any] = {
            "intra_op_num_threads": OCR_THREADS, "inter_op_num_threads": 1,
        }
        modelo = rec_model_path()
        if modelo is not None:
            opcoes["rec_model_path"] = str(modelo)
        try:
            _engine = RapidOCR(**opcoes)
        except TypeError:  # versão que não aceita as opções: segue com o padrão
            _engine = RapidOCR()
        log.info("OCR pronto (reconhecedor: %s)", modelo.name if modelo else "padrão do pacote")
    return _engine


def available() -> bool:
    """A biblioteca de OCR está instalada e carrega?"""
    try:
        _load_engine()
    except OcrUnavailable:
        return False
    return True


def _load_bgr(path: str | Path) -> Any:
    """A imagem como matriz BGR (o formato que o RapidOCR espera), lado maior até `MAX_SIDE`."""
    import numpy as np  # vem com o onnxruntime; tardio para a API não depender dele
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(path) as im:
            im = im.convert("RGB")
            if max(im.size) > MAX_SIDE:
                im.thumbnail((MAX_SIDE, MAX_SIDE))
            return np.asarray(im)[:, :, ::-1].copy()
    except (OSError, UnidentifiedImageError, ValueError) as exc:
        raise OcrImageError(f"imagem ilegível: {Path(path).name} ({exc})") from None


def extract_text(resultado: Any) -> str:
    """Junta os trechos lidos (`[caixa, texto, confiança]`) com confiança suficiente."""
    linhas = resultado[0] if isinstance(resultado, tuple) else resultado
    partes: list[str] = []
    for item in linhas or []:
        try:
            texto, confianca = item[1], float(item[2])
        except (IndexError, KeyError, TypeError, ValueError):
            continue
        texto = " ".join(str(texto or "").split())
        if texto and confianca >= MIN_CONFIDENCE:
            partes.append(texto)
    return " ".join(partes)[:MAX_CHARS].strip()


def ocr_image(path: str | Path) -> str:
    """Texto da imagem (pode ser ""). Levanta `OcrUnavailable` ou `OcrImageError`."""
    engine = _load_engine()
    imagem = _load_bgr(path)
    return extract_text(engine(imagem))
