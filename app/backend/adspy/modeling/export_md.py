"""Ficha do criativo em Markdown para o Obsidian (plano-backend §11.5).

`export_creative` grava `EXPORT_DIR/<produto>/<id>-<título>.md` e copia a mídia para
`.../arquivos/` (nomes `c<id>-<tipo>-<n>.<ext>`). A ficha traz frontmatter, mídia embutida com
`![[arquivos/...]]` e as seções em português. Dado ausente some da ficha; nada é inventado.
"""

from __future__ import annotations

import json
import re
import shutil
import unicodedata
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.config import settings
from adspy.media.paths import media_base
from adspy.models import (
    Ad,
    Creative,
    CreativeAnalysis,
    LandingPage,
    MediaAsset,
    ModelingBrief,
    Page,
    Product,
)
from adspy.scoring.creative import BADGE_NAMES

SLUG_MAX = 60
FILES_DIR = "arquivos"
LIBRARY_URL = "https://www.facebook.com/ads/library/?id={ad_archive_id}"

FORMAT_NAMES = {
    "video": "vídeo",
    "image": "imagem",
    "carousel": "carrossel",
    "multi_images": "várias imagens",
    "dco": "anúncio dinâmico",
    "dpa": "catálogo",
    "mixed": "misto",
}
LANGUAGE_NAMES = {
    "pt": "português",
    "en": "inglês",
    "es": "espanhol",
    "fr": "francês",
    "it": "italiano",
    "de": "alemão",
}
# chave da anatomia -> rótulo em português
ANATOMY_LABELS = {
    "idioma_original": "Idioma original",
    "resumo": "Resumo",
    "formato": "Formato",
    "gancho": "Gancho",
    "texto": "Texto",
    "tipo": "Tipo",
    "por_que_funciona": "Por que funciona",
    "angulo": "Ângulo",
    "publico": "Público",
    "nivel_consciencia": "Nível de consciência",
    "dor_principal": "Dor principal",
    "promessa": "Promessa",
    "prova": "Prova",
    "oferta": "Oferta",
    "preco": "Preço",
    "bonus": "Bônus",
    "garantia": "Garantia",
    "urgencia": "Urgência",
    "objecoes_tratadas": "Objeções tratadas",
    "chamada": "Chamada para ação",
    "estrutura": "Estrutura",
    "o_que_modelar": "O que modelar",
    "alertas": "Alertas",
    "o_que_acontece": "O que acontece",
    "bloco": "Bloco",
}
MEDIA_ORDER = ("video", "thumb", "image", "card", "storyboard")
MEDIA_TITLES = {
    "video": "Vídeo",
    "thumb": "Miniatura",
    "image": "Imagens",
    "card": "Cartões do carrossel",
    "storyboard": "Quadros do vídeo",
    "landing": "Captura da página de venda",
}


@dataclass
class ExportResult:
    path: Path
    files_copied: list[str] = field(default_factory=list)


# ------------------------------------------------------------------ utilidades


def slugify(text: str | None, max_len: int = SLUG_MAX) -> str:
    """Sem acentos, minúsculas, hífens no lugar de tudo que não é letra ou número."""
    if not text:
        return ""
    base = unicodedata.normalize("NFKD", text)
    base = "".join(c for c in base if not unicodedata.combining(c)).lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    return base[:max_len].strip("-")


def _tz() -> ZoneInfo | Any:
    try:
        return ZoneInfo(settings.tz)
    except Exception:
        return UTC


def _local_date(value: datetime | None) -> date | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(_tz()).date()


def _local_stamp(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(_tz()).strftime("%d/%m/%Y %H:%M")


def _clock(seconds: Any) -> str:
    try:
        total = int(float(seconds))
    except (TypeError, ValueError):
        return "?"
    return f"{total // 60}:{total % 60:02d}"


def _yaml(value: Any) -> str:
    """JSON é YAML válido; datas ficam sem aspas para o Obsidian reconhecer."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return value.isoformat()
    return json.dumps(value, ensure_ascii=False)


def _frontmatter(items: list[tuple[str, Any]]) -> str:
    linhas = ["---"]
    for chave, valor in items:
        if valor is None or valor == "" or valor == []:
            continue
        linhas.append(f"{chave}: {_yaml(valor)}")
    linhas.append("---")
    return "\n".join(linhas)


def _money(price: Any, currency: str | None) -> str | None:
    if price is None:
        return None
    valor = f"{float(price):.2f}".replace(".", ",")
    return f"{currency} {valor}" if currency else valor


def _quote(text: str) -> str:
    """Texto de várias linhas como citação do Markdown."""
    return "\n".join(f"> {ln}" if ln.strip() else ">" for ln in text.strip().splitlines())


# ------------------------------------------------------------------ anatomia


def _label(key: str) -> str:
    if key in ANATOMY_LABELS:
        return ANATOMY_LABELS[key]
    return key.replace("_", " ").strip().capitalize()


def _empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, dict):
        return all(_empty(v) for v in value.values())
    if isinstance(value, list):
        return all(_empty(v) for v in value)
    return False


def _scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "sim" if value else "não"
    return str(value).strip()


def _render_value(key: str, value: Any, indent: int = 0) -> list[str]:
    pad = "  " * indent
    rotulo = _label(key)
    if _empty(value):
        return []
    if isinstance(value, dict):
        linhas = [f"{pad}- **{rotulo}:**"]
        for k, v in value.items():
            linhas += _render_value(k, v, indent + 1)
        return linhas
    if isinstance(value, list):
        if key == "estrutura":
            return [f"{pad}- **{rotulo}:**", *_render_structure(value, indent + 1)]
        linhas = [f"{pad}- **{rotulo}:**"]
        for item in value:
            if _empty(item):
                continue
            if isinstance(item, dict):
                partes = [f"{_label(k)}: {_scalar(v)}" for k, v in item.items() if not _empty(v)]
                linhas.append(f"{pad}  - " + " · ".join(partes))
            else:
                linhas.append(f"{pad}  - {_scalar(item)}")
        return linhas
    return [f"{pad}- **{rotulo}:** {_scalar(value)}"]


def _render_structure(blocks: list[Any], indent: int) -> list[str]:
    pad = "  " * indent
    linhas: list[str] = []
    for bloco in blocks:
        if not isinstance(bloco, dict) or _empty(bloco):
            continue
        ini, fim = bloco.get("inicio_s"), bloco.get("fim_s")
        tempo = f"{ini}–{fim} s" if ini is not None and fim is not None else ""
        nome = _scalar(bloco.get("bloco") or "")
        resto = _scalar(bloco.get("o_que_acontece") or "")
        cabeca = " · ".join(p for p in (tempo, nome) if p)
        linhas.append(f"{pad}- {cabeca}: {resto}" if resto else f"{pad}- {cabeca}")
    return linhas


def render_anatomy(anatomy: dict[str, Any]) -> list[str]:
    linhas: list[str] = []
    for key, value in anatomy.items():
        linhas += _render_value(key, value)
    return linhas


# ------------------------------------------------------------------ seções


def _transcript_section(analysis: CreativeAnalysis | None) -> list[str]:
    if analysis is None:
        return []
    texto = (analysis.transcript or "").strip()
    texto_pt = (analysis.transcript_pt or "").strip()
    if not texto and not texto_pt:
        if analysis.transcript == "" and analysis.transcribed_at is not None:
            if analysis.no_audio:
                return ["## Transcrição", "", "Vídeo sem áudio (só imagem e texto na tela)."]
            return ["## Transcrição", "", "Nenhuma fala detectada no vídeo."]
        return []
    linhas = ["## Transcrição", ""]
    idioma = (analysis.language or "").lower()
    nome_idioma = LANGUAGE_NAMES.get(idioma, idioma)
    if texto:
        if texto_pt:
            linhas += [f"### Original ({nome_idioma})" if nome_idioma else "### Original", ""]
        linhas += _segments_lines(analysis.segments, texto)
    if texto_pt:
        if texto:
            linhas += ["", "### Português", ""]
        linhas += [texto_pt]
    return linhas


def _segments_lines(segments: Any, fallback: str) -> list[str]:
    linhas: list[str] = []
    for seg in segments or []:
        if not isinstance(seg, dict):
            continue
        fala = str(seg.get("text") or seg.get("texto") or "").strip()
        if not fala:
            continue
        ini = seg.get("start", seg.get("inicio_s"))
        fim = seg.get("end", seg.get("fim_s"))
        linhas.append(f"- [{_clock(ini)}–{_clock(fim)}] {fala}")
    return linhas or [fallback]


def _shift_headings(md: str, levels: int = 2) -> str:
    return "\n".join(
        ("#" * levels + ln) if re.match(r"^\s{0,3}#{1,4}\s", ln) else ln for ln in md.splitlines()
    )


def _briefs_section(briefs: list[ModelingBrief]) -> list[str]:
    if not briefs:
        return []
    linhas = ["## Roteiros modelados", ""]
    for n, brief in enumerate(briefs, 1):
        nome = (brief.my_product or {}).get("name")
        titulo = f"### Roteiro {n} · {_local_stamp(brief.created_at)}"
        if nome:
            titulo += f" · produto: {nome}"
        if brief.mode == "ia":
            titulo += " · vídeo com IA"
        linhas += [titulo, "", _shift_headings(brief.output_md.strip()), ""]
    return linhas


def _pixels_text(pixels: Any) -> str | None:
    if not pixels:
        return None
    if isinstance(pixels, dict):
        partes = []
        for nome, valor in pixels.items():
            if valor in (None, False, "", [], {}):
                continue
            if valor is True:
                partes.append(str(nome))
            elif isinstance(valor, list):
                partes.append(f"{nome} ({', '.join(str(v) for v in valor)})")
            else:
                partes.append(f"{nome} ({valor})")
        return ", ".join(partes) or None
    if isinstance(pixels, list):
        return ", ".join(str(p) for p in pixels) or None
    return str(pixels)


def _funnel_section(creative: Creative, landing: LandingPage | None) -> list[str]:
    if landing is None:
        return []
    itens: list[tuple[str, str | None]] = [
        ("Checkout", landing.checkout),
        ("Plataforma de infoproduto", landing.info_platform),
        ("Plataforma da loja", landing.store_platform),
        ("Player de vídeo", landing.vsl_player),
        ("Pixels", _pixels_text(landing.pixels)),
        ("Preço", _money(landing.price, landing.currency)),
        ("Link final", landing.final_url or landing.first_url),
        ("Suspeita de cloaker", "sim" if landing.cloaker_suspect else "não"),
    ]
    linhas = [f"- **{r}:** {v}" for r, v in itens if v]
    return ["## Funil", "", *linhas] if linhas else []


def _evidence_section(creative: Creative) -> list[str]:
    breakdown = creative.score_breakdown or {}
    linhas: list[str] = []
    selo = BADGE_NAMES.get(creative.badge, creative.badge)
    if breakdown.get("badge_rule"):
        linhas.append(f"- **Regra do selo ({selo}):** {breakdown['badge_rule']}")
    if breakdown.get("confidence_reason"):
        linhas.append(f"- **Confiança ({creative.confidence}):** {breakdown['confidence_reason']}")
    sinais = [s for s in breakdown.get("signals") or [] if isinstance(s, dict)]
    if sinais:
        linhas.append(f"- **Decomposição da nota ({float(creative.score):.1f} de 100):**")
        for s in sinais:
            rotulo = s.get("label") or s.get("key") or "Sinal"
            if s.get("available"):
                medida = f" ({s['raw_label']})" if s.get("raw_label") else ""
                pontos = float(s.get("points") or 0)
                peso = float(s.get("weight") or 0)
                linhas.append(f"  - {rotulo}{medida}: {pontos:g} pontos, peso {peso:g}%")
            else:
                linhas.append(f"  - {rotulo}: sem dados")
    return ["## Evidências", "", *linhas] if linhas else []


# ------------------------------------------------------------------ mídia


@dataclass
class _Copied:
    kind: str
    position: int
    name: str
    time_s: Any = None


def _copy_media(
    session: Session,
    creative: Creative,
    landing: LandingPage | None,
    dest_dir: Path,
    media_root: Path,
) -> list[_Copied]:
    fontes: list[tuple[str, int, str, Any]] = []
    assets = session.execute(
        select(MediaAsset)
        .where(
            MediaAsset.creative_id == creative.id,
            MediaAsset.status == "ok",
            MediaAsset.path.is_not(None),
        )
        .order_by(MediaAsset.kind, MediaAsset.position)
    ).scalars()
    for a in assets:
        fontes.append((a.kind, a.position, a.path, a.time_s))
    if landing is not None and landing.screenshot_path:
        fontes.append(("landing", 0, landing.screenshot_path, None))

    raiz = media_root.resolve()
    copiados: list[_Copied] = []
    for kind, pos, rel, time_s in fontes:
        origem = (media_root / rel).resolve()
        if raiz not in origem.parents or not origem.is_file():
            continue
        nome = f"c{creative.id}-{kind}-{pos}{origem.suffix.lower()}"
        dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origem, dest_dir / nome)
        copiados.append(_Copied(kind, pos, nome, time_s))
    return copiados


def _media_section(copied: list[_Copied]) -> list[str]:
    if not copied:
        return []
    linhas = ["## Mídia", ""]
    for kind in (*MEDIA_ORDER, "landing"):
        grupo = [c for c in copied if c.kind == kind]
        if not grupo:
            continue
        linhas += [f"### {MEDIA_TITLES[kind]}", ""]
        for c in grupo:
            if kind == "storyboard":
                quando = f" ({_clock(c.time_s)})" if c.time_s is not None else ""
                linhas += [f"**Quadro {c.position + 1}{quando}**", ""]
            linhas += [f"![[{FILES_DIR}/{c.name}]]", ""]
    return linhas


# ------------------------------------------------------------------ ficha


def _heading_title(creative: Creative) -> str:
    if creative.title:
        return creative.title.strip()
    if creative.body_text:
        corpo = " ".join(creative.body_text.split())
        return corpo[:80] + ("…" if len(corpo) > 80 else "")
    return f"Criativo {creative.id}"


def _days_active(creative: Creative, today: date) -> int | None:
    if creative.start_date is None:
        return None
    parado = not creative.is_active and creative.inactive_since is not None
    fim = creative.inactive_since if parado else today
    return max((fim - creative.start_date).days, 0)


def export_creative(
    session: Session,
    creative_id: int,
    *,
    export_dir: Path | str | None = None,
    media_dir: Path | str | None = None,
    now: datetime | None = None,
) -> ExportResult:
    """Gera a ficha `.md` e copia a mídia. Levanta `LookupError` se o criativo não existe."""
    creative = session.get(Creative, creative_id)
    if creative is None:
        raise LookupError("Criativo não encontrado.")
    page = session.get(Page, creative.page_id)
    product = session.get(Product, creative.product_id) if creative.product_id else None
    landing = (
        session.get(LandingPage, creative.landing_page_id) if creative.landing_page_id else None
    )
    analysis = session.get(CreativeAnalysis, creative.id)
    briefs = list(
        session.execute(
            select(ModelingBrief)
            .where(ModelingBrief.creative_id == creative.id)
            .order_by(ModelingBrief.created_at, ModelingBrief.id)
        ).scalars()
    )
    first_ad = session.execute(
        select(Ad)
        .where(Ad.creative_id == creative.id)
        .order_by(Ad.start_date.asc().nulls_last(), Ad.id)
        .limit(1)
    ).scalar_one_or_none()

    agora = now or datetime.now(UTC)
    hoje = _local_date(agora) or date.today()

    produto_nome = (product.title or product.domain) if product is not None else None
    pasta_nome = (
        slugify(produto_nome)
        or slugify(page.name if page is not None else None)
        or "sem-produto"
    )
    arquivo_nome = f"{creative.id}-{slugify(creative.title) or 'sem-titulo'}.md"
    pasta = Path(export_dir or settings.export_dir) / pasta_nome
    pasta.mkdir(parents=True, exist_ok=True)
    copied = _copy_media(session, creative, landing, pasta / FILES_DIR, media_base(media_dir))

    final_url = (
        (landing.final_url or landing.first_url) if landing is not None else None
    ) or creative.link_url
    formato = FORMAT_NAMES.get(creative.display_format.lower(), creative.display_format)
    front = _frontmatter(
        [
            ("tipo", formato),
            ("selo", BADGE_NAMES.get(creative.badge, creative.badge)),
            ("nota", float(creative.score)),
            ("pagina", page.name if page is not None else None),
            ("produto", produto_nome),
            ("paises", list(creative.countries or [])),
            ("status", "ativo" if creative.is_active else "pausado"),
            ("dias_ativo", _days_active(creative, hoje)),
            ("variacoes_ativas", creative.active_ads),
            ("pico_variacoes", creative.peak_active_ads),
            ("primeira_vez_visto", _local_date(creative.first_seen_at)),
            ("ultima_vez_visto", _local_date(creative.last_seen_at)),
            (
                "biblioteca_oficial",
                LIBRARY_URL.format(ad_archive_id=first_ad.ad_archive_id) if first_ad else None,
            ),
            ("pagina_de_venda", final_url),
            ("exportado_em", hoje),
        ]
    )

    corpo: list[str] = [front, "", f"# {_heading_title(creative)}", ""]
    corpo += _media_section(copied)

    bloco_texto: list[str] = []
    if creative.title and creative.title.strip():
        bloco_texto.append(f"- **Título:** {creative.title.strip()}")
    if creative.body_text and creative.body_text.strip():
        bloco_texto += ["- **Texto:**", "", _quote(creative.body_text), ""]
    if creative.link_description and creative.link_description.strip():
        bloco_texto.append(f"- **Descrição:** {creative.link_description.strip()}")
    if creative.cta_text and creative.cta_text.strip():
        bloco_texto.append(f"- **Botão:** {creative.cta_text.strip()}")
    if bloco_texto:
        corpo += ["## Texto do anúncio", "", *bloco_texto, ""]

    secao = _transcript_section(analysis)
    if secao:
        corpo += [*secao, ""]
    if analysis is not None and analysis.anatomy:
        linhas = render_anatomy(analysis.anatomy)
        if linhas:
            corpo += ["## Anatomia", "", *linhas, ""]
    corpo += _briefs_section(briefs)
    for secao in (_funnel_section(creative, landing), _evidence_section(creative)):
        if secao:
            corpo += [*secao, ""]

    caminho = pasta / arquivo_nome
    caminho.write_text("\n".join(corpo).rstrip() + "\n", encoding="utf-8")
    return ExportResult(path=caminho, files_copied=[f"{FILES_DIR}/{c.name}" for c in copied])
