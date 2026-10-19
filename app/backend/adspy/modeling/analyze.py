"""Anatomia do criativo (plano-backend §11.2): monta o pedido à IA e grava o JSON no esquema.

A IA recebe só texto (transcrição com tempos, texto do anúncio, página de venda, preço): ela não
viu o vídeo. Campo sem informação fica vazio, nunca inventado. `normalize_anatomy` garante que
o JSON gravado sempre tenha todas as chaves do esquema, mesmo quando a resposta vem incompleta.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from adspy.jobs.scheduler import utcnow
from adspy.modeling import llm
from adspy.modeling.transcribe import has_archived_video, transcribe_creative
from adspy.models import Creative, CreativeAnalysis, LandingPage, MediaAsset, Product

log = logging.getLogger(__name__)

LANDING_TEXT_LIMIT = 1500

FORMATOS = (
    "depoimento", "demonstracao", "antes_depois", "unboxing", "problema_solucao", "lista",
    "historia", "vsl_curta", "imagem_oferta", "outro",
)
TIPOS_GANCHO = ("pergunta", "choque", "promessa", "curiosidade", "prova", "dor", "oferta")
NIVEIS_CONSCIENCIA = ("inconsciente", "problema", "solucao", "produto", "muito_consciente")
POTENCIAIS_BR = ("alto", "medio", "baixo")
_PAIS_RE = re.compile(r"^[A-Z]{2}$")

# Versão do pedido da anatomia: sobe quando o esquema ou as regras mudam (fica gravada em
# `anatomy.versao_prompt`; anatomias antigas não têm a chave e continuam válidas).
ANATOMY_PROMPT_VERSION = "anatomia-v2"
# Chaves opcionais da v2 (plano v4 T2); a tela as mostra só quando preenchidas.
CHAVES_V2 = (
    "elementos_visuais", "audio", "texto_na_tela", "pais_alvo", "avaliacao_cultural_br",
    "potencial_br",
)

# Esquema de saída exigido (plano-backend §11.2). Chaves em português.
SCHEMA_EXAMPLE = """{
  "idioma_original": "pt",
  "resumo": "uma frase",
  "formato": "depoimento | demonstracao | antes_depois | unboxing | problema_solucao | lista | historia | vsl_curta | imagem_oferta | outro",
  "gancho": {"texto": "", "tipo": "pergunta | choque | promessa | curiosidade | prova | dor | oferta", "por_que_funciona": ""},
  "angulo": "",
  "publico": "",
  "nivel_consciencia": "inconsciente | problema | solucao | produto | muito_consciente",
  "dor_principal": "",
  "promessa": "",
  "prova": [""],
  "oferta": {"preco": "", "bonus": [""], "garantia": "", "urgencia": ""},
  "objecoes_tratadas": [""],
  "chamada": "",
  "estrutura": [{"inicio_s": 0, "fim_s": 3, "bloco": "gancho", "o_que_acontece": ""}],
  "o_que_modelar": [""],
  "alertas": ["promessas que podem violar política de anúncios"],
  "elementos_visuais": ["só o que o texto ou a transcrição mencionar"],
  "audio": {"trilha": "", "narracao": ""},
  "texto_na_tela": [""],
  "pais_alvo": "código do país para onde o anúncio fala (ex.: US, BR, MX)",
  "avaliacao_cultural_br": "o que funciona ou não para o público brasileiro",
  "potencial_br": "alto | medio | baixo"
}"""  # noqa: E501

SYSTEM_PROMPT = (
    "Você analisa anúncios de venda online para um profissional de marketing de resposta direta.\n"
    "Regras fixas:\n"
    "- Responda em português do Brasil, somente com um objeto JSON no esquema pedido.\n"
    "- Use SOMENTE o que está no material enviado. Não invente nada.\n"
    "- Campo sem informação no material fica vazio (\"\" ou []). Nunca preencha por suposição.\n"
    "- Você NÃO viu o vídeo nem a imagem: só recebeu texto. Não descreva cenas, pessoas ou "
    "imagens que o texto não mencione.\n"
    "- Em \"estrutura\", use os tempos da transcrição; sem transcrição, deixe a lista vazia.\n"
    "- Em \"alertas\", liste só promessas do material que podem violar a política de anúncios "
    "(ex.: cura, resultado garantido, antes e depois enganoso). Sem nenhuma, deixe vazio.\n"
    "- Em \"elementos_visuais\", \"audio\" e \"texto_na_tela\", registre só o que o material "
    "cita (ex.: \"mostra o produto na mão\", \"música animada\"); sem menção, deixe vazio.\n"
    "- Em \"pais_alvo\", use o país para onde o anúncio fala (idioma, moeda, países informados).\n"
    "- Em \"avaliacao_cultural_br\" e \"potencial_br\", avalie se a ideia funcionaria no Brasil "
    "(idioma, costumes, poder de compra, regras de anúncio). Seja honesto: não prometa resultado."
)


def _is_pt(language: str | None) -> bool:
    return (language or "").strip().lower().startswith("pt")


def _clip(text: str | None, limit: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _fmt_time(value: Any) -> str:
    try:
        return f"{float(value):.1f}s"
    except (TypeError, ValueError):
        return "?"


def format_transcript(analysis: CreativeAnalysis | None) -> str:
    """Transcrição com tempos (`[12.0s–15.5s] texto`); sem segmentos, o texto corrido."""
    if analysis is None or not (analysis.transcript or "").strip():
        return ""
    linhas = []
    for seg in analysis.segments or []:
        if not isinstance(seg, dict) or not str(seg.get("text") or "").strip():
            continue
        linhas.append(
            f"[{_fmt_time(seg.get('start'))}–{_fmt_time(seg.get('end'))}] "
            f"{str(seg['text']).strip()}"
        )
    return "\n".join(linhas) if linhas else analysis.transcript.strip()


def build_messages(
    creative: Creative,
    analysis: CreativeAnalysis | None,
    landing: LandingPage | None,
    product: Product | None,
    *,
    video_duration_s: float | None = None,
) -> list[dict[str, str]]:
    """Mensagens (system + user) para a IA, com o esquema de saída dentro do pedido."""
    partes: list[str] = ["# Material do anúncio"]
    anuncio = []
    for rotulo, valor in (
        ("Texto do anúncio", creative.body_text),
        ("Título", creative.title),
        ("Chamada (botão)", creative.cta_text),
        ("Descrição do link", creative.link_description),
    ):
        if (valor or "").strip():
            anuncio.append(f"- {rotulo}: {valor.strip()}")
    partes.append("## Anúncio\n" + ("\n".join(anuncio) if anuncio else "(sem texto)"))
    dados = [f"- Formato: {creative.display_format}"]
    if video_duration_s:
        dados.append(f"- Duração do vídeo: {video_duration_s:.1f} s")
    paises = [p for p in (creative.countries or []) if p]
    if not paises and product is not None:
        paises = [p for p in (product.countries or []) if p]
    if paises:
        dados.append("- Países onde o anúncio roda: " + ", ".join(paises[:8]))
    if (creative.language or "").strip():
        dados.append(f"- Idioma do anúncio: {creative.language.strip()}")
    partes.append("## Dados\n" + "\n".join(dados))

    transcricao = format_transcript(analysis)
    idioma = (analysis.language if analysis is not None else None) or ""
    if transcricao:
        cab = "## Transcrição do vídeo (com tempos)"
        if idioma:
            cab += f" — idioma detectado: {idioma}"
        partes.append(cab + "\n" + transcricao)
    elif analysis is not None and analysis.no_audio:
        partes.append(
            "## Transcrição do vídeo\n(o vídeo não tem áudio: a mensagem está no texto do anúncio "
            "e no texto mostrado na tela, que você não vê; baseie-se no texto do anúncio)"
        )
    else:
        partes.append("## Transcrição do vídeo\n(não há transcrição: sem vídeo ou sem fala)")

    pagina = []
    if landing is not None:
        if (landing.title or "").strip():
            pagina.append(f"- Título da página: {landing.title.strip()}")
        trecho = _clip(landing.text_excerpt, LANDING_TEXT_LIMIT)
        if trecho:
            pagina.append(f"- Trecho do texto da página: {trecho}")
    partes.append("## Página de venda\n" + ("\n".join(pagina) if pagina else "(sem dados)"))

    preco = None
    if product is not None and product.price is not None:
        preco = f"{product.price} {product.currency or ''}".strip()
    elif landing is not None and landing.price is not None:
        preco = f"{landing.price} {landing.currency or ''}".strip()
    partes.append("## Preço\n" + (preco or "(não informado)"))

    pedir_traducao = bool(transcricao) and bool(idioma) and not _is_pt(idioma)
    instrucoes = (
        "# O que entregar\n"
        "Responda SOMENTE com um objeto JSON neste esquema (todas as chaves, na mesma ordem; "
        "o que o material não informa fica vazio):\n"
        f"{SCHEMA_EXAMPLE}\n"
        "Em \"idioma_original\", use o código do idioma da transcrição (ex.: pt, en, es)."
    )
    if pedir_traducao:
        instrucoes += (
            "\nComo a transcrição não está em português, inclua também a chave extra "
            "\"transcricao_pt\" (texto): a tradução fiel da transcrição inteira para o "
            "português do Brasil, sem os tempos e sem acrescentar nada."
        )
    partes.append(instrucoes)
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n\n".join(partes)},
    ]


# --------------------------------------------------------------------------- normalização


def _s(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, bool) or value is None:
        return ""
    if isinstance(value, (int, float)):
        return str(value)
    return ""


def _list_s(value: Any) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    saida = [_s(v) for v in value]
    return [v for v in saida if v]


def _num(value: Any) -> float:
    if isinstance(value, bool):
        return 0.0
    try:
        n = float(value)
    except (TypeError, ValueError):
        return 0.0
    if n != n or n in (float("inf"), float("-inf")):
        return 0.0
    return round(n, 2)


def _enum(value: Any, allowed: tuple[str, ...], fallback: str = "") -> str:
    v = _s(value).lower()
    if not v:
        return ""
    return v if v in allowed else fallback


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _pais(value: Any) -> str:
    """Código de país com 2 letras (US, BR...); qualquer outra coisa vira vazio."""
    codigo = _s(value).upper()
    return codigo if _PAIS_RE.match(codigo) else ""


def normalize_anatomy(data: Any) -> dict[str, Any]:
    """Esquema completo: chaves faltantes viram vazias, desconhecidas são descartadas e os
    tipos são forçados. Nunca inventa valor."""
    d = _dict(data)
    gancho = _dict(d.get("gancho"))
    oferta = _dict(d.get("oferta"))
    audio = _dict(d.get("audio"))
    estrutura = []
    for item in d.get("estrutura") if isinstance(d.get("estrutura"), list) else []:
        if not isinstance(item, dict):
            continue
        estrutura.append(
            {
                "inicio_s": _num(item.get("inicio_s")),
                "fim_s": _num(item.get("fim_s")),
                "bloco": _s(item.get("bloco")),
                "o_que_acontece": _s(item.get("o_que_acontece")),
            }
        )
    return {
        "idioma_original": _s(d.get("idioma_original")).lower(),
        "resumo": _s(d.get("resumo")),
        "formato": _enum(d.get("formato"), FORMATOS, fallback="outro"),
        "gancho": {
            "texto": _s(gancho.get("texto")),
            "tipo": _enum(gancho.get("tipo"), TIPOS_GANCHO),
            "por_que_funciona": _s(gancho.get("por_que_funciona")),
        },
        "angulo": _s(d.get("angulo")),
        "publico": _s(d.get("publico")),
        "nivel_consciencia": _enum(d.get("nivel_consciencia"), NIVEIS_CONSCIENCIA),
        "dor_principal": _s(d.get("dor_principal")),
        "promessa": _s(d.get("promessa")),
        "prova": _list_s(d.get("prova")),
        "oferta": {
            "preco": _s(oferta.get("preco")),
            "bonus": _list_s(oferta.get("bonus")),
            "garantia": _s(oferta.get("garantia")),
            "urgencia": _s(oferta.get("urgencia")),
        },
        "objecoes_tratadas": _list_s(d.get("objecoes_tratadas")),
        "chamada": _s(d.get("chamada")),
        "estrutura": estrutura,
        "o_que_modelar": _list_s(d.get("o_que_modelar")),
        "alertas": _list_s(d.get("alertas")),
        # v2 (opcionais; anatomias antigas não têm estas chaves)
        "elementos_visuais": _list_s(d.get("elementos_visuais")),
        "audio": {
            "trilha": _s(audio.get("trilha")),
            "narracao": _s(audio.get("narracao")),
        },
        "texto_na_tela": _list_s(d.get("texto_na_tela")),
        "pais_alvo": _pais(d.get("pais_alvo")),
        "avaliacao_cultural_br": _s(d.get("avaliacao_cultural_br")),
        "potencial_br": _enum(d.get("potencial_br"), POTENCIAIS_BR),
        "versao_prompt": ANATOMY_PROMPT_VERSION,
        "desatualizada": False,
    }


def is_outdated(anatomy: Any) -> bool:
    """Anatomia feita antes da transcrição atual (refazer para usar a fala nova)."""
    return isinstance(anatomy, dict) and bool(anatomy.get("desatualizada"))


def mark_outdated(analysis: CreativeAnalysis | None) -> None:
    """Marca a anatomia como desatualizada (a transcrição mudou depois dela)."""
    if analysis is None or not isinstance(analysis.anatomy, dict) or not analysis.anatomy:
        return
    analysis.anatomy = {**analysis.anatomy, "desatualizada": True}  # novo dict: o JSONB grava


# --------------------------------------------------------------------------- análise


def analyze_creative(
    session: Session,
    creative_id: int,
    *,
    client: Any = None,
    now: datetime | None = None,
    force: bool = False,
) -> str:
    """Analisa o criativo com IA e grava `creative_analyses.anatomy`.

    Devolve "ok", "skipped" (já analisado e sem `force`) ou "missing" (criativo não existe).
    Levanta `LLMDisabledError`/`LLMBudgetError` (IA desligada ou teto atingido) e
    `LLMResponseError` (JSON quebrado mesmo após repetir). Não faz commit.
    """
    creative = session.get(Creative, creative_id)
    if creative is None:
        log.warning("analyze: criativo %s não existe mais; ignorado", creative_id)
        return "missing"
    llm.check_available(session, now, task="anatomy")
    analysis = session.get(CreativeAnalysis, creative_id)
    if analysis is not None and analysis.anatomy and not force:
        return "skipped"

    video_duration = None
    if has_archived_video(session, creative_id):
        if analysis is None or analysis.transcribed_at is None:
            transcribe_creative(session, creative_id, now=now)
            analysis = session.get(CreativeAnalysis, creative_id)
        duracao = session.execute(
            select(MediaAsset.duration_s)
            .where(
                MediaAsset.creative_id == creative_id,
                MediaAsset.kind == "video",
                MediaAsset.status == "ok",
            )
            .limit(1)
        ).scalar_one_or_none()
        video_duration = float(duracao) if duracao is not None else None

    landing = (
        session.get(LandingPage, creative.landing_page_id) if creative.landing_page_id else None
    )
    product = session.get(Product, creative.product_id) if creative.product_id else None
    mensagens = build_messages(
        creative, analysis, landing, product, video_duration_s=video_duration
    )
    dados, custo = llm.complete_json(mensagens, client=client, task="anatomy")

    anatomia = normalize_anatomy(dados)
    if not anatomia["idioma_original"] and analysis is not None and analysis.language:
        anatomia["idioma_original"] = analysis.language.lower()  # medido pelo Whisper
    traducao = _s(dados.get("transcricao_pt")) if isinstance(dados, dict) else ""

    llm.lock_budget(session)  # registro do custo sob a trava do teto
    if analysis is None:
        analysis = CreativeAnalysis(creative_id=creative_id, cost_usd=0)
        session.add(analysis)
    analysis.anatomy = anatomia
    if traducao and not _is_pt(analysis.language):
        analysis.transcript_pt = traducao
    analysis.model = llm.model_name(provider=llm.route_for("anatomy"))
    analysis.cost_usd = (analysis.cost_usd or 0) + custo
    analysis.analyzed_at = now or utcnow()
    session.flush()
    log.info(
        "Anatomia do criativo %s gravada (custo US$ %s, modelo %s)",
        creative_id, custo, analysis.model,
    )
    return "ok"

