"""Roteiro modelado (plano-backend §11.3): estrutura do campeão + produto do usuário.

`generate_brief` pede à IA um roteiro novo em Markdown que copia a ESTRUTURA do criativo
(blocos e tempos da anatomia) e nunca o conteúdo (frases, marca, prova). A resposta passa por
`validate_brief_md`; se faltarem seções ou itens, a IA é chamada UMA vez mais para completar.
Avisos de frase copiada não repetem a chamada: ficam no log.

Dois modos (plano v6, E1). `gravar` é o de sempre: a quinta seção é "Cenas para gravar".
`ia` troca essa seção por "Kit de vídeo com IA": um item por bloco da estrutura, com o prompt
da imagem de partida (sempre a partir da foto real do produto), o prompt de imagem para vídeo,
o modelo indicado, a fala e o texto na tela. O kit é só texto: nenhum clipe é gerado aqui.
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

from adspy.modeling import llm, vision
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

MODE_RECORD = "gravar"
MODE_AI = "ia"
MODES = (MODE_RECORD, MODE_AI)

AI_KIT_TITLE = "Kit de vídeo com IA"
SECTION_TITLES_AI = (*SECTION_TITLES[:4], AI_KIT_TITLE)
_SECTION_KEYS_AI = (*_SECTION_KEYS[:4], "kit de video")
# rótulos que todo item do kit precisa trazer (normalizados) -> nome para o aviso
_KIT_LABELS = (
    ("imagem de partida", "Imagem de partida"),
    ("imagem para video", "Imagem para vídeo"),
)

_BASE_PRODUCT_KEYS = ("name", "audience", "promise", "price", "proof", "notes")
# campos da E1: como é o produto (cor, formato, embalagem) e o link da foto real. Só entram no
# produto gravado e no hash quando preenchidos, para o que já existia continuar igual
_EXTRA_PRODUCT_KEYS = ("appearance", "image_url")
PRODUCT_KEYS = (*_BASE_PRODUCT_KEYS, *_EXTRA_PRODUCT_KEYS)

_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,3})\s+(.+?)\s*#*\s*$")
_SUBHEADING_RE = re.compile(r"^\s{0,3}#{3,4}\s+\S")
_TOP_NUMBERED_RE = re.compile(r"^\d+[.)]\s+\S")


def normalize_mode(mode: Any) -> str:
    """`gravar` (padrão) ou `ia`. Valor desconhecido levanta `ValueError` em português."""
    valor = str(mode or MODE_RECORD).strip().lower()
    if valor not in MODES:
        raise ValueError("Modo de roteiro desconhecido. Use 'gravar' ou 'ia'.")
    return valor


def section_titles(mode: str = MODE_RECORD) -> tuple[str, ...]:
    return SECTION_TITLES_AI if mode == MODE_AI else SECTION_TITLES


def _section_keys(mode: str) -> tuple[str, ...]:
    return _SECTION_KEYS_AI if mode == MODE_AI else _SECTION_KEYS


# ------------------------------------------------------------------ produto do usuário


def normalize_product(my_product: dict[str, Any]) -> dict[str, str]:
    """Só os campos conhecidos, como texto sem espaços sobrando. `name` é obrigatório."""
    out: dict[str, str] = {}
    for key in _BASE_PRODUCT_KEYS:
        value = my_product.get(key)
        out[key] = "" if value is None else str(value).strip()
    if not out["name"]:
        raise ValueError("Informe o nome do seu produto.")
    for key in _EXTRA_PRODUCT_KEYS:
        value = str(my_product.get(key) or "").strip()
        if value:
            out[key] = value
    return out


def product_hash(my_product: dict[str, Any]) -> str:
    """Hash curto do produto (para a chave de dedupe da tarefa)."""
    campos = {k: str(my_product.get(k) or "").strip() for k in _BASE_PRODUCT_KEYS}
    for k in _EXTRA_PRODUCT_KEYS:
        valor = str(my_product.get(k) or "").strip()
        if valor:
            campos[k] = valor
    dados = json.dumps(campos, sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(dados.encode("utf-8")).hexdigest()[:10]


# ------------------------------------------------------------------ prompt

_PROMPT_BASE = (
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
)

_RECORD_TAIL = (
    "## Cenas para gravar\n"
    "Lista com as cenas a gravar (o que aparece, onde, quanto dura)."
)

# modo `ia`: o usuário não grava nada; cada bloco vira um clipe gerado a partir da foto real
_AI_TAIL = (
    "## Kit de vídeo com IA\n"
    "O usuário não vai gravar: vai gerar cada trecho do vídeo com IA, a partir da foto real "
    "do produto dele. Escreva um item para CADA bloco da estrutura original, na mesma ordem "
    "e com os mesmos tempos, exatamente neste formato:\n"
    "### Bloco N · inicio_s–fim_s s · nome do bloco\n"
    "- **Função:** o papel deste bloco no anúncio (gancho, problema, demonstração, prova, "
    "oferta ou chamada).\n"
    "- **Imagem de partida:** prompt para gerar a primeira imagem do clipe, usando a foto "
    "real do produto como imagem de referência. Diga o cenário, a luz, o enquadramento "
    "vertical 9:16 e onde o produto aparece.\n"
    "- **Imagem para vídeo:** prompt para animar essa imagem: a ação, o movimento de câmera "
    "e a duração em segundos.\n"
    "- **Modelo indicado:** Kling (giro e detalhe do produto), Veo (produto em uso e cena "
    "com som) ou Seedance (estilo UGC, mão ou pessoa com o produto), com o motivo em poucas "
    "palavras.\n"
    "- **Fala:** a narração deste bloco em português do Brasil, a mesma do roteiro.\n"
    "- **Texto na tela:** a frase curta que aparece escrita.\n"
    "Regras do kit:\n"
    "- Nunca peça para gerar o produto só por texto. Todo prompt de imagem parte da foto "
    "real do produto como referência e manda manter cor, formato, embalagem e rótulo iguais "
    "aos da foto: o produto do vídeo é o que o cliente vai receber.\n"
    "- Use o campo 'Como é o produto' para dizer o que precisa ficar igual. Se ele não foi "
    "informado, escreva [preencher: como é o produto] no lugar e não invente a aparência.\n"
    "- Nada de rosto, pessoa, marca, frase ou número do anúncio original. Pessoa em cena é "
    "genérica, sem nome e sem semelhança com gente real.\n"
    "- As promessas ficam dentro da política de anúncios da Meta: sem cura, sem resultado "
    "garantido, sem antes e depois.\n"
    "- A duração de cada clipe é a do bloco. Bloco com mais de 8 segundos vira dois clipes "
    "dentro do mesmo item (parte A e parte B), porque os geradores fazem clipes curtos.\n"
    "- Escreva os prompts em português, em texto corrido, sem bloco de código."
)

SYSTEM_PROMPT = _PROMPT_BASE + _RECORD_TAIL
SYSTEM_PROMPT_AI = _PROMPT_BASE + _AI_TAIL

RETRY_PROMPT = (
    "Faltou o seguinte na resposta anterior:\n{problems}\n"
    "Responda de novo com o documento COMPLETO, com as 5 seções na ordem pedida "
    "({sections}), sem texto antes ou depois."
)


def system_prompt(mode: str = MODE_RECORD) -> str:
    return SYSTEM_PROMPT_AI if mode == MODE_AI else SYSTEM_PROMPT


def retry_message(problems: list[str], mode: str = MODE_RECORD) -> str:
    """Pedido para a IA completar o documento, com as seções do modo."""
    return RETRY_PROMPT.format(
        problems="\n".join(problems),
        sections=", ".join(f"## {t}" for t in section_titles(mode)),
    )


def _get(obj: Any, name: str) -> Any:
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def build_messages(
    creative: Any,
    anatomy: dict[str, Any],
    landing: Any,
    my_product: dict[str, Any],
    mode: str = MODE_RECORD,
    visual: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Mensagens para a IA. Não envia o texto original do anúncio: só a anatomia.

    No modo `ia` vai também a aparência do produto e se há foto de referência. O link da foto
    não é enviado: a IA de texto não abre imagem."""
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
    if visual:
        partes += [
            "",
            "## O que aparece no vídeo original (outra IA viu quadros parados; JSON)",
            vision.brief_block(visual),
            "Use isto para copiar o JEITO de filmar (enquadramento, cenário, como o produto "
            "é mostrado, texto na tela), trocando o produto pelo do usuário. Não copie o "
            "texto escrito na tela.",
        ]
    partes += [
        "",
        "## Produto do usuário",
        f"- Nome: {produto['name']}",
        f"- Público: {produto['audience'] or '(não informado)'}",
        f"- Promessa: {produto['promise'] or '(não informada)'}",
        f"- Preço: {produto['price'] or '(não informado)'}",
        f"- Prova: {produto['proof'] or '(não informada)'}",
        f"- Observações: {produto['notes'] or '(nenhuma)'}",
    ]
    if mode == MODE_AI:
        tem_foto = "sim" if produto["image_url"] else "o usuário ainda não informou o link"
        n_blocos = len(_structure_blocks(anatomy))
        pedido = "Escreva o roteiro modelado e o kit de vídeo com IA para este produto."
        if n_blocos:
            pedido += f" A estrutura tem {n_blocos} blocos: o kit tem {n_blocos} itens."
        partes += [
            f"- Como é o produto: {produto['appearance'] or '(não informado)'}",
            f"- Foto real do produto para usar de referência: {tem_foto}",
            "",
            pedido,
        ]
    else:
        if produto["appearance"]:
            partes.append(f"- Como é o produto: {produto['appearance']}")
        partes += ["", "Escreva o roteiro modelado para este produto."]
    return [
        {"role": "system", "content": system_prompt(mode)},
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


def _kit_items(lines: list[str]) -> int:
    """Itens do kit: um subtítulo `###` por bloco (ou lista numerada sem recuo)."""
    titulos = sum(1 for ln in lines if _SUBHEADING_RE.match(ln))
    return titulos or sum(1 for ln in lines if _TOP_NUMBERED_RE.match(ln))


def _kit_problems(corpo: list[str], n_blocks: int) -> list[str]:
    """Kit com menos itens que blocos, ou sem os dois prompts em cada item."""
    minimo = max(n_blocks, 1)
    titulo = f"'## {AI_KIT_TITLE}'"
    itens = _kit_items(corpo)
    if itens < minimo:
        return [
            f"A seção {titulo} tem {itens} de {minimo} itens: escreva um item '### Bloco N' "
            "para cada bloco da estrutura original."
        ]
    texto = _norm("\n".join(corpo))
    return [
        f"Na seção {titulo}, cada item precisa da linha '{nome}'."
        for chave, nome in _KIT_LABELS
        if texto.count(chave) < minimo
    ]


def structural_problems(md: str, mode: str = MODE_RECORD, n_blocks: int = 0) -> list[str]:
    """Seção faltando ou com poucos itens (é o que faz a IA ser chamada de novo).

    No modo `ia`, a seção do kit precisa de um item por bloco da estrutura (`n_blocks`)."""
    secoes = _split_sections(md)
    problemas: list[str] = []
    ultimo = -1
    pares = zip(_section_keys(mode), section_titles(mode), strict=True)
    for idx, (chave, titulo) in enumerate(pares):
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
        if mode == MODE_AI and idx == 4:
            problemas += _kit_problems(corpo, n_blocks)
        if n < ultimo:
            problemas.append(f"A seção '## {titulo}' está fora de ordem.")
        ultimo = max(ultimo, n)
    return problemas


def validate_brief_md(
    md: str,
    anatomy: dict[str, Any] | None,
    *,
    originals: list[str] | None = None,
    mode: str = MODE_RECORD,
) -> list[str]:
    """Avisos sobre o roteiro: seções, contagens, blocos da estrutura e frases copiadas.

    `originals`: textos do criativo original (transcrição, texto do anúncio, título...).
    Lista vazia = sem avisos.
    """
    avisos = structural_problems(md, mode, len(_structure_blocks(anatomy)))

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
    mode: str = MODE_RECORD,
    client: Any = None,
    now: datetime | None = None,
) -> ModelingBrief:
    """Gera e grava o roteiro modelado. Não faz commit (quem chama decide).

    `mode`: `gravar` (cenas para gravar) ou `ia` (kit de vídeo com IA, só prompts).

    Levanta `LLMDisabledError`/`LLMBudgetError` (IA indisponível) e `ValueError` com mensagem em
    português quando faltam dados (criativo, anatomia ou nome do produto) ou quando o criativo
    está marcado "não modelar" (`ModelingBlocked`, plano v5: o caminho é o roteiro em
    conformidade de `adspy.modeling.sensitive_ai`).
    """
    modo = normalize_mode(mode)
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

    visual = vision.latest_visual(session, creative_id)  # None se a IA não viu o vídeo
    messages = build_messages(creative, anatomy, landing, produto, modo, visual)
    md, cost = llm.complete(messages, client=client)
    originais = _originals(creative, analysis)
    n_blocos = len(_structure_blocks(anatomy))

    faltas = structural_problems(md, modo, n_blocos)
    if faltas:
        log.info(
            "Roteiro do criativo %s incompleto %s; pedindo para completar", creative_id, faltas
        )
        retry = [
            *messages,
            {"role": "assistant", "content": md},
            {"role": "user", "content": retry_message(faltas, modo)},
        ]
        md2, cost2 = llm.complete(retry, client=client)
        cost += cost2
        if len(structural_problems(md2, modo, n_blocos)) <= len(faltas):
            md = md2

    for aviso in validate_brief_md(md, anatomy, originals=originais, mode=modo):
        log.warning("Roteiro do criativo %s: %s", creative_id, aviso)

    llm.lock_budget(session)  # registro do custo sob a trava do teto
    brief = ModelingBrief(
        creative_id=creative_id,
        my_product=produto,
        mode=modo,
        output_md=md,
        model=llm.model_name(),
        cost_usd=cost,
    )
    if now is not None:
        brief.created_at = now
    session.add(brief)
    session.flush()
    return brief
