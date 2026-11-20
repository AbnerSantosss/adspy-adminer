"""Roteiro modelado (plano-backend §11.3): estrutura do campeão + produto do usuário.

`generate_brief` pede à IA um roteiro novo em Markdown que copia a ESTRUTURA do criativo
(blocos e tempos da anatomia) e nunca o conteúdo (frases, marca, prova). A resposta passa por
`validate_brief_md`; se faltarem seções ou itens, a IA é chamada UMA vez mais para completar.
Avisos de frase copiada não repetem a chamada: ficam no log.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import unicodedata
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from adspy.modeling import llm
from adspy.modeling.compliance import ensure_can_model
from adspy.models import Creative, CreativeAnalysis, LandingPage, ModelingBrief

log = logging.getLogger(__name__)

NO_ANATOMY_MESSAGE = "Analise o criativo antes de modelar."
COPY_WINDOW_WORDS = 8

SECTION_TITLES = (
    "Roteiro bloco a bloco",
    "5 ganchos alternativos",
    "3 variações de texto do anúncio",
    "3 títulos",
    "Cenas para gravar",
)
# trecho normalizado que identifica cada seção no título que a IA escreveu
_SECTION_KEYS = ("roteiro bloco a bloco", "5 ganchos", "3 variacoes", "3 titulos", "cenas para")
# seções com contagem mínima de itens: índice -> (mínimo, nome para o aviso)
_MIN_ITEMS = {1: (5, "ganchos"), 2: (3, "textos do anúncio"), 3: (3, "títulos")}

PRODUCT_KEYS = ("name", "audience", "promise", "price", "proof", "notes")

_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,3})\s+(.+?)\s*#*\s*$")


# ------------------------------------------------------------------ produto do usuário


def normalize_product(my_product: dict[str, Any]) -> dict[str, str]:
    """Só os campos conhecidos, como texto sem espaços sobrando. `name` é obrigatório."""
    out: dict[str, str] = {}
    for key in PRODUCT_KEYS:
        value = my_product.get(key)
        out[key] = "" if value is None else str(value).strip()
    if not out["name"]:
        raise ValueError("Informe o nome do seu produto.")
    return out


def product_hash(my_product: dict[str, Any]) -> str:
    """Hash curto do produto (para a chave de dedupe da tarefa)."""
    dados = json.dumps(
        {k: str(my_product.get(k) or "").strip() for k in PRODUCT_KEYS},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha1(dados.encode("utf-8")).hexdigest()[:10]


# ------------------------------------------------------------------ prompt

SYSTEM_PROMPT = (
    "Você é um redator de respostas diretas para anúncios de vídeo em português do Brasil. "
    "Recebe a anatomia de um anúncio que funciona (feita por outra análise, sem ver o vídeo) e "
    "os dados do produto do usuário. Escreva um roteiro NOVO para o produto do usuário.\n"
    "Regras:\n"
    "- Copie a ESTRUTURA do anúncio original (os blocos e os tempos da lista `estrutura`), "
    "não o conteúdo.\n"
    "- Não reutilize frases, marca, nome de pessoa, números nem prova do original. Cada frase "
    "tem de ser escrita do zero para o produto do usuário.\n"
    "- Use só o que o usuário informou sobre o produto. Não invente prova, resultado, preço, "
    "garantia nem depoimento; se faltar dado, escreva [preencher: o que falta].\n"
    "- Evite promessas que violem a política de anúncios da Meta (cura, ganho garantido, "
    "antes e depois exagerado).\n"
    "- Responda em português do Brasil, em Markdown, sem texto antes ou depois, com EXATAMENTE "
    "estas seções, nesta ordem:\n"
    "## Roteiro bloco a bloco\n"
    "Uma linha por bloco da estrutura original, com os mesmos tempos e o mesmo nome de bloco, "
    "neste formato: `- inicio_s–fim_s s · bloco: fala e ação nova` "
    "(ex.: `- 0–3 s · gancho: ...`).\n"
    "## 5 ganchos alternativos\n"
    "Lista numerada com 5 ganchos diferentes para os primeiros segundos.\n"
    "## 3 variações de texto do anúncio\n"
    "Lista numerada com 3 textos curtos para o campo de texto do anúncio.\n"
    "## 3 títulos\n"
    "Lista numerada com 3 títulos curtos.\n"
    "## Cenas para gravar\n"
    "Lista com as cenas a gravar (o que aparece, onde, quanto dura)."
)

RETRY_PROMPT = (
    "Faltou o seguinte na resposta anterior:\n{problems}\n"
    "Responda de novo com o documento COMPLETO, com as 5 seções na ordem pedida "
    "(## Roteiro bloco a bloco, ## 5 ganchos alternativos, ## 3 variações de texto do anúncio, "
    "## 3 títulos, ## Cenas para gravar), sem texto antes ou depois."
)


def _get(obj: Any, name: str) -> Any:
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def build_messages(
    creative: Any, anatomy: dict[str, Any], landing: Any, my_product: dict[str, Any]
) -> list[dict[str, str]]:
    """Mensagens para a IA. Não envia o texto original do anúncio: só a anatomia."""
    produto = {k: str(my_product.get(k) or "").strip() for k in PRODUCT_KEYS}
    partes = [
        "## Anatomia do anúncio que funciona (JSON)",
        json.dumps(anatomy, ensure_ascii=False, indent=2),
    ]
    contexto: list[str] = []
    formato = _get(creative, "display_format")
    if formato:
        contexto.append(f"- Formato: {formato}")
    titulo_lp = _get(landing, "title") if landing is not None else None
    if titulo_lp:
        contexto.append(f"- Título da página de venda original: {titulo_lp}")
    if contexto:
        partes += ["", "## Contexto do original", *contexto]
    partes += [
        "",
        "## Produto do usuário",
        f"- Nome: {produto['name']}",
        f"- Público: {produto['audience'] or '(não informado)'}",
        f"- Promessa: {produto['promise'] or '(não informada)'}",
        f"- Preço: {produto['price'] or '(não informado)'}",
        f"- Prova: {produto['proof'] or '(não informada)'}",
        f"- Observações: {produto['notes'] or '(nenhuma)'}",
        "",
        "Escreva o roteiro modelado para este produto.",
    ]
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(partes)},
    ]


# ------------------------------------------------------------------ validação


def _norm(text: str) -> str:
    """Minúsculas, sem acento e sem pontuação (só letras, números e espaços simples)."""
    sem_acento = unicodedata.normalize("NFKD", text.lower())
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", sem_acento).strip()


def _words(text: str) -> list[str]:
    return _norm(text).split()


def _split_sections(md: str) -> list[tuple[str, int, list[str]]]:
    """Cada título `##`/`###` com a posição e as linhas até o próximo título de nível 2."""
    linhas = md.splitlines()
    achados: list[tuple[str, int, int]] = []  # (título normalizado, nível, índice da linha)
    for i, linha in enumerate(linhas):
        m = _HEADING_RE.match(linha)
        if m:
            achados.append((_norm(m.group(2)), len(m.group(1)), i))
    secoes: list[tuple[str, int, list[str]]] = []
    for n, (titulo, nivel, i) in enumerate(achados):
        if nivel != 2:
            continue
        fim = len(linhas)
        for _t, nv, j in achados[n + 1 :]:
            if nv <= 2:
                fim = j
                break
        secoes.append((titulo, i, linhas[i + 1 : fim]))
    return secoes


def _count_items(lines: list[str]) -> int:
    itens = sum(1 for ln in lines if _ITEM_RE.match(ln))
    if itens:
        return itens
    # variações escritas como subtítulos (### Variação 1)
    return sum(1 for ln in lines if re.match(r"^\s{0,3}#{3,4}\s+\S", ln))


def _original_texts(anatomy: dict[str, Any] | None, originals: list[str] | None) -> list[str]:
    textos = [t for t in (originals or []) if t]
    if isinstance(anatomy, dict):
        gancho = anatomy.get("gancho")
        if isinstance(gancho, dict) and gancho.get("texto"):
            textos.append(str(gancho["texto"]))
        if anatomy.get("chamada"):
            textos.append(str(anatomy["chamada"]))
        for item in anatomy.get("prova") or []:
            textos.append(str(item))
    return textos


def _structure_blocks(anatomy: dict[str, Any] | None) -> list[dict[str, Any]]:
    estrutura = (anatomy or {}).get("estrutura") if isinstance(anatomy, dict) else None
    return [b for b in estrutura if isinstance(b, dict)] if isinstance(estrutura, list) else []


def structural_problems(md: str) -> list[str]:
    """Seção faltando ou com poucos itens (é o que faz a IA ser chamada de novo)."""
    secoes = _split_sections(md)
    problemas: list[str] = []
    ultimo = -1
    for idx, (chave, titulo) in enumerate(zip(_SECTION_KEYS, SECTION_TITLES, strict=True)):
        achada = next(
            ((n, s) for n, s in enumerate(secoes) if chave in s[0]),
            None,
        )
        if achada is None:
            problemas.append(f"Faltou a seção '## {titulo}'.")
            continue
        n, (_t, _pos, corpo) = achada
        if not "".join(corpo).strip():
            problemas.append(f"A seção '## {titulo}' está vazia.")
            continue
        if idx in _MIN_ITEMS:
            minimo, nome = _MIN_ITEMS[idx]
            if _count_items(corpo) < minimo:
                problemas.append(f"A seção '## {titulo}' tem menos de {minimo} {nome}.")
        if n < ultimo:
            problemas.append(f"A seção '## {titulo}' está fora de ordem.")
        ultimo = max(ultimo, n)
    return problemas


def validate_brief_md(
    md: str, anatomy: dict[str, Any] | None, *, originals: list[str] | None = None
) -> list[str]:
    """Avisos sobre o roteiro: seções, contagens, blocos da estrutura e frases copiadas.

    `originals`: textos do criativo original (transcrição, texto do anúncio, título...).
    Lista vazia = sem avisos.
    """
    avisos = structural_problems(md)

    # blocos da estrutura original aparecem no roteiro?
    secoes = _split_sections(md)
    roteiro = next((s for s in secoes if _SECTION_KEYS[0] in s[0]), None)
    if roteiro is not None:
        corpo_norm = _norm("\n".join(roteiro[2]))
        for bloco in _structure_blocks(anatomy):
            nome = str(bloco.get("bloco") or "").strip()
            if nome and _norm(nome) not in corpo_norm:
                ini, fim = bloco.get("inicio_s"), bloco.get("fim_s")
                tempo = f" ({ini}–{fim} s)" if ini is not None and fim is not None else ""
                avisos.append(f"O roteiro não traz o bloco '{nome}'{tempo} da estrutura original.")

    # frases de 8 palavras ou mais copiadas do original
    janela = COPY_WINDOW_WORDS
    vistos: set[tuple[str, ...]] = set()
    for texto in _original_texts(anatomy, originals):
        palavras = _words(texto)
        for i in range(len(palavras) - janela + 1):
            vistos.add(tuple(palavras[i : i + janela]))
    if vistos:
        palavras_md = _words(md)
        copiadas: list[str] = []
        i = 0
        while i <= len(palavras_md) - janela:
            if tuple(palavras_md[i : i + janela]) in vistos:
                fim = i + janela
                while fim < len(palavras_md) and (
                    tuple(palavras_md[fim - janela + 1 : fim + 1]) in vistos
                ):
                    fim += 1
                copiadas.append(" ".join(palavras_md[i:fim]))
                i = fim
            else:
                i += 1
        for trecho in copiadas[:3]:
            avisos.append(f"Frase copiada do original: \"{trecho}\".")
    return avisos


# ------------------------------------------------------------------ geração


def _originals(creative: Creative, analysis: CreativeAnalysis | None) -> list[str]:
    textos = [creative.body_text, creative.title, creative.link_description]
    if analysis is not None:
        textos += [analysis.transcript, analysis.transcript_pt]
    return [t for t in textos if t]


def generate_brief(
    session: Session,
    creative_id: int,
    my_product: dict[str, Any],
    *,
    client: Any = None,
    now: datetime | None = None,
) -> ModelingBrief:
    """Gera e grava o roteiro modelado. Não faz commit (quem chama decide).

    Levanta `LLMDisabledError`/`LLMBudgetError` (IA indisponível) e `ValueError` com mensagem em
    português quando faltam dados (criativo, anatomia ou nome do produto) ou quando o criativo
    está marcado "não modelar" (`ModelingBlocked`, plano v5: o caminho é o roteiro em
    conformidade de `adspy.modeling.sensitive_ai`).
    """
    ensure_can_model(session, creative_id)  # antes da IA: bloqueado não gasta nada
    llm.check_available(session, now)

    creative = session.get(Creative, creative_id)
    if creative is None:
        raise ValueError("Criativo não encontrado.")
    analysis = session.get(CreativeAnalysis, creative_id)
    anatomy = analysis.anatomy if analysis is not None else None
    if not anatomy:
        raise ValueError(NO_ANATOMY_MESSAGE)
    produto = normalize_product(my_product)
    landing = (
        session.get(LandingPage, creative.landing_page_id)
        if creative.landing_page_id is not None
        else None
    )

    messages = build_messages(creative, anatomy, landing, produto)
    md, cost = llm.complete(messages, client=client)
    originais = _originals(creative, analysis)

    faltas = structural_problems(md)
    if faltas:
        log.info(
            "Roteiro do criativo %s incompleto %s; pedindo para completar", creative_id, faltas
        )
        retry = [
            *messages,
            {"role": "assistant", "content": md},
            {"role": "user", "content": RETRY_PROMPT.format(problems="\n".join(faltas))},
        ]
        md2, cost2 = llm.complete(retry, client=client)
        cost += cost2
        if len(structural_problems(md2)) <= len(faltas):
            md = md2

    for aviso in validate_brief_md(md, anatomy, originals=originais):
        log.warning("Roteiro do criativo %s: %s", creative_id, aviso)

    llm.lock_budget(session)  # registro do custo sob a trava do teto
    brief = ModelingBrief(
        creative_id=creative_id,
        my_product=produto,
        output_md=md,
        model=llm.model_name(),
        cost_usd=cost,
    )
    if now is not None:
        brief.created_at = now
    session.add(brief)
    session.flush()
    return brief
