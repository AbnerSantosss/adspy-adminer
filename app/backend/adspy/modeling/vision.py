"""IA que vê o vídeo (plano v6, E2): descreve o que aparece nos quadros do storyboard.

O que a IA recebe: uma imagem só, a "folha de contato", com os até 12 quadros parados do
storyboard lado a lado, cada um com o número e o tempo escritos em cima. Uma imagem = uma chamada
paga, em vez de doze.

O que ela NÃO recebe: movimento, som, fala. O aviso fixo (`LIMIT_NOTE`) acompanha toda resposta.

Este módulo não chama a IA nem grava nada: monta o insumo, a imagem e o pedido, e confere a
resposta. Quem roda é `adspy.modeling.opportunity_ai` (tarefa `vision`, guardada em `ai_results`,
custo somado ao teto mensal).
"""

from __future__ import annotations

import io
import json
import logging
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.media.paths import media_base
from adspy.modeling.providers.base import Messages, image_message
from adspy.models import AiResult, Creative, MediaAsset

log = logging.getLogger(__name__)

TASK = "vision"
MAX_FRAMES = 12
SHEET_COLUMNS = 4
CELL_WIDTH = 320
LABEL_HEIGHT = 34
GAP = 8
JPEG_QUALITY = 82

STYLES = ("ugc", "estudio", "animacao", "tela_gravada", "antes_depois", "misto", "outro")
STYLE_LABELS: dict[str, str] = {
    "ugc": "Pessoa comum gravando com o celular (UGC)",
    "estudio": "Gravação de estúdio",
    "animacao": "Animação ou motion",
    "tela_gravada": "Tela gravada",
    "antes_depois": "Antes e depois",
    "misto": "Mistura de estilos",
    "outro": "Outro",
}
NO_FRAMES_MESSAGE = (
    "Este anúncio ainda não tem storyboard (os quadros do vídeo). Baixe a mídia do criativo "
    "antes de pedir à IA para ver o vídeo."
)
LIMIT_NOTE = "A IA viu só quadros parados: não viu o movimento nem ouviu o som."

TEXT_LIMIT = 600
ITEM_LIMIT = 300
LIST_LIMIT = 8


class NoFrames(ValueError):
    """Criativo sem quadros de storyboard: não há o que mostrar à IA."""

    def __init__(self) -> None:
        super().__init__(NO_FRAMES_MESSAGE)


# ------------------------------------------------------------------ insumo


def frames(session: Session, creative_id: int) -> list[MediaAsset]:
    """Quadros do storyboard já baixados, em ordem (no máximo `MAX_FRAMES`)."""
    return list(
        session.scalars(
            select(MediaAsset)
            .where(
                MediaAsset.creative_id == creative_id,
                MediaAsset.kind == "storyboard",
                MediaAsset.status == "ok",
                MediaAsset.path.is_not(None),
            )
            .order_by(MediaAsset.position)
            .limit(MAX_FRAMES)
        )
    )


def has_frames(session: Session, creative_id: int) -> bool:
    return bool(frames(session, creative_id))


def vision_input(session: Session, creative: Creative) -> dict[str, Any]:
    """Insumo da tarefa: muda (e o resultado guardado deixa de valer) se os quadros mudarem."""
    quadros = [
        {
            "n": i,
            "tempo_s": round(float(a.time_s), 1) if a.time_s is not None else None,
            "arquivo": a.path,
            "bytes": int(a.bytes or 0),
        }
        for i, a in enumerate(frames(session, creative.id), start=1)
    ]
    return {
        "criativo": {"id": creative.id, "formato": creative.display_format or ""},
        "quadros": quadros,
    }


# ------------------------------------------------------------------ folha de contato


def _clock(seconds: Any) -> str:
    if seconds is None:
        return ""
    total = int(round(float(seconds)))
    return f"{total // 60}:{total % 60:02d}"


def _font(size: int) -> Any:
    from PIL import ImageFont

    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow antigo: fonte fixa pequena
        return ImageFont.load_default()


def contact_sheet(quadros: list[dict[str, Any]], media_dir: Path | str | None = None) -> bytes:
    """JPEG com os quadros numerados lado a lado. Levanta `NoFrames` se nenhum arquivo abrir."""
    from PIL import Image, ImageDraw

    base = media_base(media_dir)
    celulas: list[tuple[dict[str, Any], Any]] = []
    for q in quadros[:MAX_FRAMES]:
        try:
            with Image.open(base / str(q["arquivo"])) as img:
                img = img.convert("RGB")
                altura = max(1, round(img.height * CELL_WIDTH / img.width))
                celulas.append((q, img.resize((CELL_WIDTH, altura))))
        except (OSError, ValueError, ZeroDivisionError) as exc:
            log.warning("Quadro %s não abriu: %s", q.get("arquivo"), exc)
    if not celulas:
        raise NoFrames()

    colunas = min(SHEET_COLUMNS, len(celulas))
    linhas = -(-len(celulas) // colunas)
    alto_quadro = max(img.height for _q, img in celulas)
    alto_celula = LABEL_HEIGHT + alto_quadro
    folha = Image.new(
        "RGB",
        (GAP + colunas * (CELL_WIDTH + GAP), GAP + linhas * (alto_celula + GAP)),
        (18, 18, 18),
    )
    desenho = ImageDraw.Draw(folha)
    fonte = _font(24)
    for i, (q, img) in enumerate(celulas):
        x = GAP + (i % colunas) * (CELL_WIDTH + GAP)
        y = GAP + (i // colunas) * (alto_celula + GAP)
        desenho.rectangle((x, y, x + CELL_WIDTH, y + LABEL_HEIGHT), fill=(255, 255, 255))
        tempo = _clock(q.get("tempo_s"))
        rotulo = f"Quadro {q['n']}" + (f" - {tempo}" if tempo else "")
        desenho.text((x + 8, y + 3), rotulo, fill=(0, 0, 0), font=fonte)
        folha.paste(img, (x, y + LABEL_HEIGHT))
    saida = io.BytesIO()
    folha.save(saida, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return saida.getvalue()


# ------------------------------------------------------------------ pedido

SCHEMA = """{
  "resumo_visual": "o que se vê no vídeo, em 2 ou 3 frases",
  "estilo": "ugc | estudio | animacao | tela_gravada | antes_depois | misto | outro",
  "cenario": "onde se passa (casa, banheiro, rua, fundo liso...)",
  "pessoas": "quem aparece (idade aparente, gênero, roupa) ou vazio se ninguém aparece",
  "produto_visivel": "como o produto aparece (na mão, em uso, embalagem, close) ou vazio",
  "gancho_visual": "o que aparece nos primeiros quadros para prender a atenção",
  "cenas": [
    {
      "quadro": 1,
      "enquadramento": "close, plano médio, plano aberto, tela dividida...",
      "o_que_aparece": "o que se vê neste quadro",
      "produto": "como o produto aparece neste quadro, ou vazio",
      "texto_na_tela": "texto escrito na imagem, copiado como está, ou vazio"
    }
  ],
  "como_filmar": ["instrução concreta para gravar um vídeo novo com o mesmo jeito visual"]
}"""

SYSTEM = (
    "Você descreve o que aparece em um anúncio em vídeo para alguém que vai gravar um vídeo novo, "
    "com outro produto, copiando o jeito de filmar.\n"
    "Você recebe UMA imagem com vários quadros parados do vídeo, em ordem. Cada quadro tem em "
    "cima o número e o tempo (minuto:segundo).\n"
    "Regras fixas:\n"
    "- Responda em português do Brasil, somente com um objeto JSON no formato pedido.\n"
    "- Descreva SÓ o que dá para ver. Não invente fala, som, música nem movimento.\n"
    "- Uma entrada em \"cenas\" para cada quadro, na ordem, com o número do quadro.\n"
    "- Texto na tela: copie como está escrito, no idioma original. Ilegível fica vazio.\n"
    "- Não identifique pessoas pelo nome. Descreva só a aparência geral.\n"
    "- Sem opinião sobre se o anúncio é bom. Só descrição e como regravar.\n"
    "- Campo sem material fica vazio (\"\" ou []).\n"
    f"Formato:\n{SCHEMA}"
)


def build_messages(insumo: dict[str, Any], media_dir: Path | str | None = None) -> Messages:
    quadros = insumo.get("quadros") or []
    if not quadros:
        raise NoFrames()
    folha = contact_sheet(quadros, media_dir)
    lista = "\n".join(
        f"- Quadro {q['n']}: {_clock(q.get('tempo_s')) or 'tempo não informado'}" for q in quadros
    )
    formato = (insumo.get("criativo") or {}).get("formato") or "vídeo"
    texto = (
        f"Anúncio em formato {formato}. A imagem tem {len(quadros)} quadros do vídeo:\n{lista}\n\n"
        "Descreva o que aparece, quadro a quadro, no formato pedido."
    )
    return [
        {"role": "system", "content": SYSTEM},
        image_message(texto, folha, "image/jpeg"),
    ]


# ------------------------------------------------------------------ validação da saída


def _s(value: Any, limit: int = TEXT_LIMIT) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str):
        return ""
    texto = " ".join(value.split())
    return texto if len(texto) <= limit else texto[: limit - 1].rstrip() + "…"


def _items(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    saida = [t for t in (_s(v, ITEM_LIMIT) for v in value) if t]
    return saida[:LIST_LIMIT]


def _int(value: Any) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def validate_output(dados: Any, insumo: dict[str, Any]) -> dict[str, Any]:
    """Saída sempre no formato do contrato. O tempo de cada cena vem do storyboard, não da IA."""
    dados = dados if isinstance(dados, dict) else {}
    tempos = {int(q["n"]): q.get("tempo_s") for q in insumo.get("quadros") or []}
    cenas: list[dict[str, Any]] = []
    vistos: set[int] = set()
    brutas = dados.get("cenas") if isinstance(dados.get("cenas"), list) else []
    for i, cena in enumerate(brutas, start=1):
        if not isinstance(cena, dict):
            continue
        n = _int(cena.get("quadro")) or i
        if n not in tempos or n in vistos:
            continue  # quadro que não existe ou repetido: fora
        item = {
            "quadro": n,
            "tempo_s": tempos[n],
            "enquadramento": _s(cena.get("enquadramento"), ITEM_LIMIT),
            "o_que_aparece": _s(cena.get("o_que_aparece")),
            "produto": _s(cena.get("produto"), ITEM_LIMIT),
            "texto_na_tela": _s(cena.get("texto_na_tela"), ITEM_LIMIT),
        }
        if any(item[k] for k in ("enquadramento", "o_que_aparece", "produto", "texto_na_tela")):
            vistos.add(n)
            cenas.append(item)
    cenas.sort(key=lambda c: c["quadro"])
    estilo = _s(dados.get("estilo"), 40).lower().replace(" ", "_").replace("ú", "u")
    estilo = estilo.replace("ç", "c").replace("ã", "a")
    if estilo not in STYLES:
        estilo = "outro"
    return {
        "resumo_visual": _s(dados.get("resumo_visual")),
        "estilo": estilo,
        "estilo_label": STYLE_LABELS[estilo],
        "cenario": _s(dados.get("cenario"), TEXT_LIMIT),
        "pessoas": _s(dados.get("pessoas"), TEXT_LIMIT),
        "produto_visivel": _s(dados.get("produto_visivel"), TEXT_LIMIT),
        "gancho_visual": _s(dados.get("gancho_visual"), TEXT_LIMIT),
        "cenas": cenas,
        "como_filmar": _items(dados.get("como_filmar")),
        "quadros_vistos": len(tempos),
        "aviso": LIMIT_NOTE,
    }


def is_empty(saida: dict[str, Any]) -> bool:
    """A IA não descreveu nada (modelo que não enxerga imagem costuma devolver tudo vazio)."""
    return not saida.get("cenas") and not saida.get("resumo_visual")


# ------------------------------------------------------------------ uso pelo roteiro


def latest_visual(session: Session, creative_id: int) -> dict[str, Any] | None:
    """A última descrição visual boa do criativo (None se nunca foi feita)."""
    linha = session.scalar(
        select(AiResult)
        .where(
            AiResult.subject_type == "creative",
            AiResult.subject_id == creative_id,
            AiResult.task == TASK,
            AiResult.status == "ok",
        )
        .order_by(AiResult.created_at.desc(), AiResult.id.desc())
        .limit(1)
    )
    saida = linha.output if linha is not None else None
    return saida if isinstance(saida, dict) and not is_empty(saida) else None


def brief_block(visual: dict[str, Any]) -> str:
    """Trecho em texto para o pedido do roteiro: só o que serve para regravar."""
    enxuto = {
        k: visual[k]
        for k in ("estilo_label", "cenario", "pessoas", "produto_visivel", "gancho_visual")
        if visual.get(k)
    }
    enxuto["cenas"] = [
        {k: v for k, v in c.items() if v not in ("", None)} for c in visual.get("cenas") or []
    ]
    if visual.get("como_filmar"):
        enxuto["como_filmar"] = visual["como_filmar"]
    return json.dumps(enxuto, ensure_ascii=False, indent=2)
