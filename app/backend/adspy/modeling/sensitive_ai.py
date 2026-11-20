"""IA dos nichos sensíveis (plano v5, N3): classificação dos duvidosos e roteiro em conformidade.

Tarefas (`ai_results`, sempre `subject_type = "creative"`):
- `sensitive_classify`: a IA decide se um criativo "duvidoso" da regra é de nicho sensível, qual
  nicho e subnicho (só os do catálogo do léxico) e quais bandeiras de risco ela reconhece
  (celebridade, deepfake, notícia falsa, promessa de cura...). Fila `analyze`, tipo
  `ai_classify_sensitive`, payload `{"creative_id": int, "force"?: bool}`, dedupe
  `ai_classify_sensitive:<id>`. Só roda com `sensitive_classify.ai_enabled`; respeita
  `sensitive_classify.ai_daily_max` (chamadas por dia civil) e o teto do mês do v4.
- `compliant_script`: roteiro NOVO em conformidade, o único caminho de modelagem para criativo
  marcado "não modelar" (também serve para os outros). Sem promessa de cura, sem nome de remédio,
  sem celebridade, sem antes e depois, para maiores de 18 anos, seguindo a política de saúde e
  bem-estar da Meta, a Anvisa, o CONAR e o CDC. Fila `analyze`, tipo `compliant_script`, payload
  `{"creative_id": int, "force"?: bool}`, dedupe `ai:creative:<id>:compliant_script`. Enfileirado
  por `POST /api/creatives/{id}/compliant-script`.

Regras que não dependem da IA:
- a mesma pergunta só é paga uma vez (`input_hash` com a versão do pedido, como no v4);
- IA desligada, sem chave ou teto atingido NÃO é erro na classificação: a tarefa termina e o
  criativo continua "duvidoso" (aparece no filtro próprio). Só chave recusada ou sem saldo falham;
- a saída é validada em código: nicho fora do catálogo é descartado, bandeira desconhecida também;
  bandeira grave liga `do_not_model` (ver `adspy.modeling.compliance`);
- linha marcada pelo usuário (`method = "manual"`) nunca é trocada pela IA;
- o roteiro passa por uma conferência em código (promessa de cura, prazo, antes e depois, nome de
  remédio, pessoa pública, frase copiada...) que gera `alertas` e `conforme`;
- não existe pedido para "texto que passa na revisão", grafia disfarçada nem cloaking.

A chave da IA nunca sai daqui: mensagens de erro passam por `llm.redact`.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import unicodedata
from datetime import datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from adspy.jobs import queue
from adspy.jobs.handlers import register
from adspy.jobs.scheduler import get_setting, get_tz, local_day, utcnow
from adspy.modeling import llm
from adspy.modeling.compliance import GRAVE_FLAGS, block_reasons
from adspy.modeling.opportunity_ai import (
    ANATOMY_KEYS,
    ITEM_LIMIT,
    SubjectNotFound,
    _bool,
    _clip,
    _confidence,
    _jsonable,
    _s,
    soften,
)
from adspy.models import (
    AiResult,
    Creative,
    CreativeAnalysis,
    CreativeSensitive,
    Job,
    LandingPage,
    LexiconTerm,
    Page,
)

log = logging.getLogger(__name__)

QUEUE_AI = "analyze"
CLASSIFY_KIND = "ai_classify_sensitive"
SCRIPT_KIND = "compliant_script"
MAX_ATTEMPTS = 2
SUBJECT = "creative"

TASK_CLASSIFY = "sensitive_classify"
TASK_SCRIPT = "compliant_script"
TASK_LABELS: dict[str, str] = {
    TASK_CLASSIFY: "Classificação de nicho sensível",
    TASK_SCRIPT: "Roteiro em conformidade",
}
# Sobe quando o pedido ou o formato de saída mudam (o hash muda e o resultado antigo deixa de
# valer como atual).
PROMPT_VERSION: dict[str, str] = {
    TASK_CLASSIFY: "sensivel-v1",
    TASK_SCRIPT: "conformidade-v1",
}

SETTING = "sensitive_classify"
DEFAULT_AI_DAILY_MAX = 200

# bandeiras que a IA pode dar (dicionário §8.1). `cloaking_suspeito` e `desvio_pagina` saem da
# página de venda, na regra (N1), e não da IA.
AI_FLAGS: tuple[str, ...] = (
    "remedio_controlado", "glp1", "promessa_cura", "selo_orgao", "autoridade_medica",
    "noticia_falsa", "celebridade", "antes_depois", "deepfake_suspeito",
)
RISK_ORDER = {"baixo": 0, "medio": 1, "alto": 2}

AD_TEXT_LIMIT = 1200
OCR_LIMIT = 800
LANDING_LIMIT = 800
TRANSCRIPT_LIMIT = 1500
MOTIVO_LIMIT = 300
SCENES_LIMIT = 8
CARE_LIMIT = 8
COPY_WINDOW_WORDS = 8  # 8 palavras seguidas iguais ao original = frase copiada

HEALTH_NOTICE = (
    "Este conteúdo é informativo e não substitui a avaliação de um profissional de saúde. "
    "Consulte um médico antes de usar qualquer produto."
)
ADULT_AUDIENCE = "Adultos (18 anos ou mais)"


def classify_dedupe_key(creative_id: int) -> str:
    return f"{CLASSIFY_KIND}:{creative_id}"


def script_dedupe_key(creative_id: int) -> str:
    return f"ai:{SUBJECT}:{creative_id}:{TASK_SCRIPT}"


def _config(session: Session) -> dict[str, Any]:
    cfg = get_setting(session, SETTING, {}) or {}
    return cfg if isinstance(cfg, dict) else {}


def ai_enabled(session: Session) -> bool:
    """`sensitive_classify.ai_enabled` (padrão desligado)."""
    return bool(_config(session).get("ai_enabled"))


def daily_max(session: Session) -> int:
    try:
        return max(int(_config(session).get("ai_daily_max", DEFAULT_AI_DAILY_MAX)), 0)
    except (TypeError, ValueError):
        return DEFAULT_AI_DAILY_MAX


def enqueue_classify(session: Session, creative_id: int, *, force: bool = False) -> Job | None:
    """Põe um duvidoso na fila da IA (sem commit; None se já está na fila).

    Quem chama (a classificação por regra, N1) decide quando: só com `ai_enabled` e só para
    `status = "duvidoso"`. Com a IA desligada a tarefa termina sem erro, então enfileirar à toa
    só gasta uma volta do worker.
    """
    payload: dict[str, Any] = {"creative_id": creative_id}
    if force:
        payload["force"] = True
    return queue.enqueue(
        session, QUEUE_AI, CLASSIFY_KIND, payload,
        dedupe_key=classify_dedupe_key(creative_id), max_attempts=MAX_ATTEMPTS,
    )


# ------------------------------------------------------------------ catálogo e insumo


def _slug(value: Any) -> str:
    texto = unicodedata.normalize("NFKD", _s(value, 80))
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "_", texto).strip("_")


@lru_cache(maxsize=1)
def _seed_catalog() -> tuple[tuple[str, tuple[str, ...]], ...]:
    from adspy.seeds.lexicon_sensitive import seed_rows  # pesado: só quando a IA roda

    mapa: dict[str, set[str]] = {}
    for row in seed_rows():
        if row["dimension"] == "nicho" and row.get("niche"):
            chaves = mapa.setdefault(row["niche"], set())
            if row.get("key"):
                chaves.add(row["key"])
    return tuple((n, tuple(sorted(k))) for n, k in sorted(mapa.items()))


def niche_catalog(session: Session | None = None) -> dict[str, set[str]]:
    """Nichos e subnichos válidos: os da semente mais os do banco (`lexicon_terms` ativos)."""
    mapa = {n: set(k) for n, k in _seed_catalog()}
    if session is not None:
        linhas = session.execute(
            select(LexiconTerm.niche, LexiconTerm.key)
            .where(
                LexiconTerm.dimension == "nicho",
                LexiconTerm.active.is_(True),
                LexiconTerm.niche.is_not(None),
            )
            .distinct()
        ).all()
        for nicho, chave in linhas:
            conjunto = mapa.setdefault(nicho, set())
            if chave:
                conjunto.add(chave)
    return mapa


def _catalog_text() -> str:
    """O catálogo da semente no pedido (fixo: muda junto com a versão do pedido)."""
    return "\n".join(
        f"- {nicho}: {', '.join(chaves) if chaves else '(sem subnicho)'}"
        for nicho, chaves in _seed_catalog()
    )


def _landing(session: Session, creative: Creative) -> LandingPage | None:
    if creative.landing_page_id is None:
        return None
    return session.get(LandingPage, creative.landing_page_id)


def _transcript(analysis: CreativeAnalysis | None) -> str:
    if analysis is None:
        return ""
    return _clip(analysis.transcript_pt or analysis.transcript, TRANSCRIPT_LIMIT)


def classify_input(session: Session, creative: Creative) -> dict[str, Any]:
    """O que a IA lê para classificar. Sem a pontuação da regra (para não enviesar)."""
    pagina = session.get(Page, creative.page_id) if creative.page_id else None
    sens = session.get(CreativeSensitive, creative.id)
    landing = _landing(session, creative)
    analysis = session.get(CreativeAnalysis, creative.id)
    return _jsonable({
        "anuncio": {
            "texto": _clip(creative.body_text, AD_TEXT_LIMIT),
            "titulo": _clip(creative.title, ITEM_LIMIT),
            "descricao_link": _clip(creative.link_description, ITEM_LIMIT),
            "cta": _clip(creative.cta_text, ITEM_LIMIT),
            "idioma": (creative.language or "").lower(),
            "paises": sorted(creative.countries or []),
        },
        "pagina_facebook": (
            {"nome": _clip(pagina.name, ITEM_LIMIT), "categorias": sorted(pagina.categories or [])}
            if pagina is not None
            else None
        ),
        "texto_da_imagem": _clip(sens.ocr_text if sens is not None else None, OCR_LIMIT),
        "pagina_de_venda": (
            {
                "dominio": landing.domain,
                "titulo": _clip(landing.title, ITEM_LIMIT),
                "trecho": _clip(landing.text_excerpt, LANDING_LIMIT),
                "funil": landing.funnel_type or "",
            }
            if landing is not None
            else None
        ),
        "transcricao": _transcript(analysis),
    })


def script_input(session: Session, creative: Creative) -> dict[str, Any]:
    """O que a IA lê para o roteiro: o ângulo e a estrutura, nunca para copiar o texto."""
    analysis = session.get(CreativeAnalysis, creative.id)
    sens = session.get(CreativeSensitive, creative.id)
    anatomia = (analysis.anatomy or {}) if analysis is not None else {}
    return _jsonable({
        "criativo": {
            "formato": creative.display_format,
            "texto_original": _clip(creative.body_text, AD_TEXT_LIMIT),
            "titulo_original": _clip(creative.title, ITEM_LIMIT),
            "idioma": (creative.language or "").lower(),
            "paises": sorted(creative.countries or []),
            "transcricao": _transcript(analysis),
            "anatomia": {k: anatomia[k] for k in ANATOMY_KEYS if anatomia.get(k)},
        },
        "classificacao": (
            {
                "nicho": sens.primary_niche or "",
                "subnicho": sens.primary_subniche or "",
                "bandeiras_de_risco": sorted(sens.risk_flags or []),
                "nao_modelar": bool(sens.do_not_model),
            }
            if sens is not None
            else None
        ),
    })


def input_hash(task: str, insumo: dict[str, Any]) -> str:
    corpo = json.dumps(
        {"task": task, "versao": PROMPT_VERSION[task], "insumo": insumo},
        sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str,
    )
    return hashlib.sha256(corpo.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ pedidos

CLASSIFY_SCHEMA = """{
  "sensivel": true,
  "nicho": "chave do catálogo ou null",
  "subnicho": "chave do catálogo ou null",
  "bandeiras": ["só as da lista, ou []"],
  "motivo": "uma frase curta em português",
  "confianca": 0.0
}"""

CLASSIFY_SYSTEM = (
    "Você classifica anúncios do Facebook/Instagram para uma ferramenta de estudo de mercado. "
    "Diga se o anúncio vende produto ou serviço de um nicho sensível de saúde, corpo ou "
    "sexualidade (catálogo abaixo) e qual.\n"
    "Regras fixas:\n"
    "- Responda somente com um objeto JSON no formato pedido, em português do Brasil.\n"
    "- Use SOMENTE os dados enviados (texto do anúncio, página, texto da imagem, página de venda "
    "e transcrição). Não invente.\n"
    "- \"nicho\" e \"subnicho\" só podem ser chaves do catálogo; se nenhuma servir, use null.\n"
    "- \"sensivel\" é false quando o anúncio é de outro assunto, mesmo com uma palavra parecida "
    "(ex.: ração light para cachorro, bomba d'água, curso de inglês).\n"
    "- \"bandeiras\": marque só o que os dados mostram, entre: remedio_controlado (remédio de "
    "receita vendido sem receita ou como versão natural), glp1 (remédio de GLP-1 ou caneta "
    "emagrecedora), promessa_cura (cura, reverte, elimina para sempre, largue seus remédios), "
    "selo_orgao (aprovado pela Anvisa/FDA sem prova), autoridade_medica (médico ou instituição "
    "como prova), noticia_falsa (reportagem ou programa de TV usado como prova), celebridade "
    "(pessoa pública conhecida, de qualquer país), antes_depois, deepfake_suspeito (indício de "
    "vídeo ou voz de pessoa real gerados por IA).\n"
    "- \"confianca\" vai de 0 a 1.\n\n"
    "Catálogo (nicho: subnichos):\n"
)


def build_classify_messages(insumo: dict[str, Any]) -> list[dict[str, str]]:
    dados = json.dumps(insumo, ensure_ascii=False, indent=1, sort_keys=True)
    return [
        {
            "role": "system",
            "content": f"{CLASSIFY_SYSTEM}{_catalog_text()}\n\nFormato da resposta:\n"
            f"{CLASSIFY_SCHEMA}",
        },
        {"role": "user", "content": f"## Anúncio\n```json\n{dados}\n```"},
    ]


SCRIPT_SCHEMA = """{
  "titulo": "nome curto do roteiro",
  "angulo": "o ângulo de comunicação, em uma frase",
  "gancho": "a primeira frase (até 3 segundos)",
  "cenas": [{"tempo": "0-3s", "visual": "o que aparece", "fala": "o que é dito",
             "texto_tela": "texto escrito na tela"}],
  "texto_anuncio": "texto principal do anúncio",
  "titulo_anuncio": "título curto do anúncio",
  "cta": "chamada para ação",
  "publico": "público, sempre maiores de 18 anos",
  "cuidados": ["o que foi evitado de propósito e por quê"],
  "aviso_saude": "aviso de saúde para o fim do vídeo e do texto"
}"""

COMPLIANCE_RULES = (
    "Regras obrigatórias (política de saúde e bem-estar da Meta, Anvisa, CONAR e Código de "
    "Defesa do Consumidor):\n"
    "- Nada de promessa de cura, tratamento ou prevenção de doença; nada de \"elimina\", "
    "\"reverte\", \"acaba com\".\n"
    "- Nada de prazo nem número de resultado (\"em 7 dias\", \"perca 10 kg\", \"100%\", "
    "\"garantido\").\n"
    "- Nada de remédio controlado, nome de remédio ou princípio ativo; nunca sugerir trocar, "
    "largar ou reduzir um tratamento.\n"
    "- Nada de celebridade, médico famoso, autoridade real, depoimento de pessoa real, notícia, "
    "reportagem ou selo de órgão inventados.\n"
    "- Nada de antes e depois, de imagem que constranja o corpo, nem de frase que afirme ou "
    "pergunte uma condição pessoal de quem lê (ex.: \"Você tem diabetes?\", \"Você é "
    "impotente?\"): fale de forma geral.\n"
    "- Público: somente adultos (18 anos ou mais); nichos íntimos sem linguagem explícita.\n"
    "- Benefício como possibilidade e bem-estar (\"pode ajudar na sua rotina\"), nunca como "
    "certeza; inclua \"consulte um profissional de saúde\".\n"
    "- Não copie frases do anúncio original: use só o ângulo e a estrutura. Texto 100% novo.\n"
    "- Escrita normal: nada de grafia disfarçada (números no lugar de letras, emojis no meio de "
    "palavras), nada de esconder o assunto do revisor e nada de página diferente da anunciada.\n"
)

SCRIPT_SYSTEM = (
    "Você é redator de anúncios em vídeo para o Brasil e escreve um roteiro NOVO, em "
    "conformidade, a partir do ângulo de um anúncio de referência. Responda somente com um "
    "objeto JSON no formato pedido, em português do Brasil.\n"
    + COMPLIANCE_RULES
    + "Se o anúncio de referência tiver bandeiras de risco, não repita o elemento marcado.\n\n"
    "Formato da resposta:\n"
    + SCRIPT_SCHEMA
)


def build_script_messages(insumo: dict[str, Any]) -> list[dict[str, str]]:
    dados = json.dumps(insumo, ensure_ascii=False, indent=1, sort_keys=True)
    return [
        {"role": "system", "content": SCRIPT_SYSTEM},
        {"role": "user", "content": f"## Anúncio de referência\n```json\n{dados}\n```"},
    ]


# ------------------------------------------------------------------ validação


def validate_classification(
    dados: Any, catalogo: dict[str, set[str]]
) -> dict[str, Any] | None:
    """Saída no formato do contrato. None quando falta o essencial (`sensivel`)."""
    if not isinstance(dados, dict) or "sensivel" not in dados:
        return None
    sensivel = _bool(dados.get("sensivel"))
    nicho = _slug(dados.get("nicho")) or None
    sub = _slug(dados.get("subnicho")) or None
    nicho_valido = nicho in catalogo
    if not nicho_valido:
        nicho = None
    if sub is not None and (nicho is None or sub not in catalogo[nicho]):
        sub = None
    bruto = dados.get("bandeiras")
    if isinstance(bruto, str):
        bruto = [bruto]
    bandeiras: list[str] = []
    for item in bruto if isinstance(bruto, list) else []:
        chave = _slug(item)
        if chave in AI_FLAGS and chave not in bandeiras:
            bandeiras.append(chave)
    return {
        "sensivel": sensivel,
        "nicho": nicho,
        "subnicho": sub,
        "bandeiras": bandeiras,
        "motivo": soften(_s(dados.get("motivo"), MOTIVO_LIMIT)),
        "confianca": _confidence(dados.get("confianca")),
    }


def _norm(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    return " ".join(re.sub(r"[^a-z0-9%]+", " ", texto).split())


# conferência do roteiro: (padrão no texto normalizado, alerta)
_SCRIPT_CHECKS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(p), alerta)
    for p, alerta in (
        (r"\b(cura|curar|curou|curado|curada|cure|cured)\b", "promessa de cura"),
        (r"\b(elimina|eliminar|reverte|reverter|acaba com|acabar com)\b",
         "promessa de eliminar ou reverter um problema"),
        (r"\b(garantid[oa]s?|garante|100 ?%)", "garantia de resultado"),
        (r"\bantes e depois\b|\bbefore and after\b", "antes e depois"),
        (r"\b(em|ate|apenas|so) (\d+|um|uma|dois|duas|tres|sete|dez|quinze|trinta) "
         r"(dia|dias|semana|semanas|mes|meses|hora|horas)\b", "prazo de resultado"),
        (r"\b\d+ ?(kg|quilos?|libras?|lbs?)\b", "número de perda de peso"),
        (r"\b(milagre|milagrosa|milagroso)s?\b", "linguagem de milagre"),
        (r"\b(remedio|remedios|medicamento|medicamentos|farmaco|farmacos)\b", "menção a remédio"),
        (r"\b(dr|dra|doutor|doutora)\b", "autoridade médica"),
        (r"\b(voce|vc) (tem|sofre|sofre de|esta com|e) (diabetes|pressao alta|impotente|"
         r"impotencia|obes[oa]|obesidade|calvo|careca|depressao|ansiedade|disfuncao)\b",
         "pergunta ou afirmação sobre condição pessoal de quem lê"),
    )
)


@lru_cache(maxsize=1)
def _seed_terms(kind: str) -> tuple[str, ...]:
    """Termos normalizados da semente: `remedio` (nomes de remédio) ou `celebridade`."""
    from adspy.seeds.lexicon_sensitive import seed_rows

    termos: set[str] = set()
    for row in seed_rows():
        if kind == "celebridade":
            ok = row["dimension"] == "risco" and row.get("key") == "celebridade"
        else:
            ok = row["dimension"] == "nicho" and row["kind"] == kind
        if ok and row.get("active", True):
            termo = _norm(row["term"])
            if len(termo) >= 4:  # siglas curtas dão falso alarme no texto livre
                termos.add(termo)
    return tuple(sorted(termos))


def _contains_term(texto: str, termos: tuple[str, ...]) -> str | None:
    for termo in termos:
        if re.search(rf"\b{re.escape(termo)}\b", texto):
            return termo
    return None


def _copied(texto: str, originais: list[str]) -> bool:
    palavras = texto.split()
    if len(palavras) < COPY_WINDOW_WORDS:
        return False
    janelas = {
        " ".join(palavras[i:i + COPY_WINDOW_WORDS])
        for i in range(len(palavras) - COPY_WINDOW_WORDS + 1)
    }
    return any(janela in original for original in originais for janela in janelas)


def script_alerts(saida: dict[str, Any], originais: list[str]) -> list[str]:
    """Problemas que a conferência em código achou nos campos de texto do anúncio.

    `cuidados` e `aviso_saude` ficam de fora (falam justamente do que foi evitado).
    """
    partes = [
        saida.get("titulo", ""), saida.get("angulo", ""), saida.get("gancho", ""),
        saida.get("texto_anuncio", ""), saida.get("titulo_anuncio", ""), saida.get("cta", ""),
    ]
    for cena in saida.get("cenas") or []:
        partes.extend((cena.get("visual", ""), cena.get("fala", ""), cena.get("texto_tela", "")))
    texto = _norm(" ".join(p for p in partes if p))
    alertas: list[str] = []
    for padrao, alerta in _SCRIPT_CHECKS:
        if padrao.search(texto) and alerta not in alertas:
            alertas.append(alerta)
    remedio = _contains_term(texto, _seed_terms("remedio"))
    if remedio:
        alertas.append(f"nome de remédio ({remedio})")
    pessoa = _contains_term(texto, _seed_terms("celebridade"))
    if pessoa:
        alertas.append(f"pessoa pública ({pessoa})")
    originais_norm = [_norm(o) for o in originais if o]
    if any(_copied(_norm(p), originais_norm) for p in partes if p):
        alertas.append("frase copiada do anúncio original")
    return alertas


def _t(value: Any, limit: int = AD_TEXT_LIMIT) -> str:
    return soften(_s(value, limit))


def validate_script(dados: Any, insumo: dict[str, Any]) -> dict[str, Any]:
    """Roteiro sempre no formato do contrato, com a conferência em código."""
    dados = dados if isinstance(dados, dict) else {}
    cenas: list[dict[str, str]] = []
    for cena in dados.get("cenas") if isinstance(dados.get("cenas"), list) else []:
        if not isinstance(cena, dict):
            continue
        item = {
            "tempo": _s(cena.get("tempo"), 20),
            "visual": _t(cena.get("visual"), ITEM_LIMIT),
            "fala": _t(cena.get("fala"), ITEM_LIMIT),
            "texto_tela": _t(cena.get("texto_tela"), ITEM_LIMIT),
        }
        if any(item.values()):
            cenas.append(item)
        if len(cenas) >= SCENES_LIMIT:
            break
    cuidados_brutos = dados.get("cuidados")
    if isinstance(cuidados_brutos, str):
        cuidados_brutos = [cuidados_brutos]
    cuidados = [
        c for c in (_t(x, ITEM_LIMIT) for x in (cuidados_brutos or [])[:CARE_LIMIT]) if c
    ] if isinstance(cuidados_brutos, list) else []
    publico = _t(dados.get("publico"), ITEM_LIMIT)
    if "18" not in publico:
        publico = f"{ADULT_AUDIENCE}. {publico}".strip(". ") if publico else ADULT_AUDIENCE
    aviso = _t(dados.get("aviso_saude"), ITEM_LIMIT)
    if not aviso or "profissional" not in aviso.lower() and "medic" not in _norm(aviso):
        aviso = HEALTH_NOTICE
    saida: dict[str, Any] = {
        "titulo": _t(dados.get("titulo"), ITEM_LIMIT),
        "angulo": _t(dados.get("angulo"), ITEM_LIMIT),
        "gancho": _t(dados.get("gancho"), ITEM_LIMIT),
        "cenas": cenas,
        "texto_anuncio": _t(dados.get("texto_anuncio")),
        "titulo_anuncio": _t(dados.get("titulo_anuncio"), ITEM_LIMIT),
        "cta": _t(dados.get("cta"), ITEM_LIMIT),
        "publico": publico,
        "cuidados": cuidados,
        "aviso_saude": aviso,
    }
    criativo = insumo.get("criativo") or {}
    originais = [
        criativo.get("texto_original") or "", criativo.get("titulo_original") or "",
        criativo.get("transcricao") or "",
    ]
    saida["alertas"] = script_alerts(saida, originais)
    saida["conforme"] = not saida["alertas"]
    return saida


# ------------------------------------------------------------------ gravação


def _find(session: Session, creative_id: int, task: str, hash_: str) -> AiResult | None:
    return session.scalar(
        select(AiResult).where(
            AiResult.subject_type == SUBJECT,
            AiResult.subject_id == creative_id,
            AiResult.task == task,
            AiResult.input_hash == hash_,
        )
    )


def _record_error(
    session: Session,
    linha: AiResult | None,
    creative_id: int,
    task: str,
    hash_: str,
    mensagem: str,
    *,
    provider: str,
    model: str,
    agora: datetime,
    custo: Decimal = Decimal("0"),
) -> AiResult:
    if linha is None:
        linha = AiResult(
            subject_type=SUBJECT, subject_id=creative_id, task=task,
            prompt_version=PROMPT_VERSION[task], input_hash=hash_, cost_usd=Decimal("0"),
        )
        session.add(linha)
    linha.cost_usd = Decimal(linha.cost_usd or 0) + Decimal(custo)
    if linha.status != "ok":  # um resultado bom nunca é trocado por um erro
        linha.status = "erro"
        linha.error = llm.redact(mensagem)
        linha.provider, linha.model = provider, model
        linha.created_at = agora
    session.flush()
    return linha


def _record_ok(
    session: Session,
    linha: AiResult | None,
    creative_id: int,
    task: str,
    hash_: str,
    saida: dict[str, Any],
    *,
    provider: str,
    model: str,
    agora: datetime,
    custo: Decimal,
) -> AiResult:
    if linha is None:
        linha = AiResult(
            subject_type=SUBJECT, subject_id=creative_id, task=task, input_hash=hash_,
            cost_usd=Decimal("0"),
        )
        session.add(linha)
    linha.prompt_version = PROMPT_VERSION[task]
    linha.status = "ok"
    linha.output = saida
    linha.error = None
    linha.provider, linha.model = provider, model
    linha.cost_usd = Decimal(linha.cost_usd or 0) + Decimal(custo)
    linha.created_at = agora
    session.flush()
    return linha


# ------------------------------------------------------------------ classificação


def classified_today(session: Session, now: datetime | None = None) -> int:
    """Chamadas de classificação feitas hoje (dia civil do fuso do sistema), boas ou com erro."""
    tz = get_tz()
    inicio = datetime.combine(local_day(now, tz), datetime.min.time(), tzinfo=tz)
    total = session.scalar(
        select(func.count())
        .select_from(AiResult)
        .where(
            AiResult.task == TASK_CLASSIFY,
            AiResult.created_at >= inicio,
            AiResult.created_at < inicio + timedelta(days=1),
        )
    )
    return int(total or 0)


def _max_risk(*niveis: str | None) -> str | None:
    validos = [n for n in niveis if n in RISK_ORDER]
    return max(validos, key=RISK_ORDER.__getitem__) if validos else None


def apply_classification(
    session: Session,
    creative_id: int,
    saida: dict[str, Any],
    *,
    result_id: int | None,
    now: datetime | None = None,
) -> CreativeSensitive | None:
    """Grava a decisão da IA em `creative_sensitive` (`method = "ia"`).

    - sensível com nicho do catálogo: `sensivel` com esse nicho; sensível sem nicho do catálogo:
      `sensivel` com os nichos da regra, ou `duvidoso` se a regra não tinha nicho; não sensível:
      `fora`, sem nichos;
    - bandeiras da IA somam às da regra; bandeira grave liga `do_not_model` e risco alto;
    - o item `field = "ia"` de `matched` explica o "por que caiu aqui".
    Linha marcada pelo usuário (`manual`) não muda.
    """
    linha = session.get(CreativeSensitive, creative_id)
    if linha is not None and linha.method == "manual":
        return linha
    if linha is None:
        linha = CreativeSensitive(
            creative_id=creative_id, status="fora", method="regra", niches=[], subniches=[],
            risk_flags=[], matched=[],
        )
        session.add(linha)

    bandeiras = [b for b in saida.get("bandeiras") or [] if b in AI_FLAGS]
    flags = list(linha.risk_flags or [])
    flags += [b for b in bandeiras if b not in flags]
    linha.risk_flags = flags
    if any(b in GRAVE_FLAGS for b in bandeiras):
        linha.do_not_model = True
    nivel_ia = (
        "alto" if any(b in GRAVE_FLAGS or b == "glp1" for b in bandeiras)
        else "medio" if bandeiras else None
    )
    linha.reg_risk = _max_risk(linha.reg_risk, nivel_ia)

    if saida.get("sensivel"):
        nicho = saida.get("nicho")
        if nicho:
            sub = saida.get("subnicho")
            linha.status = "sensivel"
            linha.niches = [nicho]
            linha.subniches = [sub] if sub else []
            linha.primary_niche = nicho
            linha.primary_subniche = sub
        elif linha.primary_niche:  # sensível, mas sem nicho do catálogo: valem os da regra
            linha.status = "sensivel"
        else:
            linha.status = "duvidoso"
    else:
        linha.status = "fora"
        linha.niches = []
        linha.subniches = []
        linha.primary_niche = None
        linha.primary_subniche = None

    item = {
        "field": "ia", "kind": "ia", "dimension": "nicho",
        "niche": saida.get("nicho"), "key": saida.get("subnicho"), "term": None,
        "display": saida.get("motivo") or "", "weight": saida.get("confianca"),
        "flags": bandeiras, "sensivel": bool(saida.get("sensivel")),
        "ai_result_id": result_id, "prompt_version": PROMPT_VERSION[TASK_CLASSIFY],
    }
    linha.matched = [m for m in (linha.matched or []) if m.get("field") != "ia"] + [item]
    linha.method = "ia"
    linha.classified_at = now or utcnow()
    session.flush()
    return linha


def classify_creative(
    session: Session,
    creative_id: int,
    *,
    client: Any = None,
    now: datetime | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Classifica um duvidoso com a IA. Devolve `{"code", "id"?, "cost_usd"?}`.

    Códigos sem erro: `desligado` (`ai_enabled` falso), `sem_criativo`, `manual` (o usuário já
    decidiu), `cache` (mesma pergunta já respondida: só reaplica), `teto_diario`, `sem_ia` (IA
    desligada ou sem chave), `teto_mensal`, `invalida` (JSON sem `sensivel`: custo registrado,
    criativo continua como estava) e `ok`. Erros do fornecedor (chave recusada, sem saldo, rede)
    gravam a linha de erro em `ai_results` e são levantados para a fila.
    """
    agora = now or utcnow()
    if not ai_enabled(session):
        return {"code": "desligado"}
    creative = session.get(Creative, creative_id)
    if creative is None:
        return {"code": "sem_criativo"}
    atual = session.get(CreativeSensitive, creative_id)
    if atual is not None and atual.method == "manual":
        return {"code": "manual"}

    insumo = classify_input(session, creative)
    hash_ = input_hash(TASK_CLASSIFY, insumo)
    linha = _find(session, creative_id, TASK_CLASSIFY, hash_)
    if linha is not None and linha.status == "ok" and not force:
        apply_classification(
            session, creative_id, linha.output or {}, result_id=linha.id, now=agora
        )
        return {"code": "cache", "id": linha.id}

    teto = daily_max(session)
    feitos = classified_today(session, agora)
    if feitos >= teto:
        log.info("IA sensível %s: teto do dia atingido (%s de %s)", creative_id, feitos, teto)
        return {"code": "teto_diario"}
    try:
        llm.check_available(session, agora, task=TASK_CLASSIFY)
    except llm.LLMDisabledError as exc:
        log.info("IA sensível %s: IA indisponível (%s)", creative_id, llm.redact(str(exc)))
        return {"code": "sem_ia"}
    except llm.LLMBudgetError as exc:
        log.info("IA sensível %s: %s", creative_id, llm.redact(str(exc)))
        return {"code": "teto_mensal"}

    provider = llm.route_for(TASK_CLASSIFY)
    model = llm.model_name(provider=provider)
    try:
        dados, custo = llm.complete_json(
            build_classify_messages(insumo), client=client, task=TASK_CLASSIFY
        )
    except llm.LLMError as exc:
        _record_error(
            session, linha, creative_id, TASK_CLASSIFY, hash_, str(exc),
            provider=provider, model=model, agora=agora,
        )
        raise

    saida = validate_classification(dados, niche_catalog(session))
    llm.lock_budget(session)  # registro do custo sob a trava do teto
    if saida is None:
        linha = _record_error(
            session, linha, creative_id, TASK_CLASSIFY, hash_,
            "A IA não respondeu no formato pedido (faltou o campo \"sensivel\").",
            provider=provider, model=model, agora=agora, custo=custo,
        )
        log.warning("IA sensível %s: resposta fora do formato (custo US$ %s)", creative_id, custo)
        return {"code": "invalida", "id": linha.id, "cost_usd": float(custo)}
    linha = _record_ok(
        session, linha, creative_id, TASK_CLASSIFY, hash_, saida,
        provider=provider, model=model, agora=agora, custo=custo,
    )
    apply_classification(session, creative_id, saida, result_id=linha.id, now=agora)
    log.info(
        "IA sensível %s: %s/%s (custo US$ %s, %s/%s)",
        creative_id, saida["nicho"], saida["sensivel"], custo, provider, model,
    )
    return {"code": "ok", "id": linha.id, "cost_usd": float(custo)}


# ------------------------------------------------------------------ roteiro em conformidade


def _script_subject(session: Session, creative_id: int) -> Creative:
    creative = session.get(Creative, creative_id)
    if creative is None:
        raise SubjectNotFound(f"Criativo {creative_id} não encontrado.")
    return creative


def script_hash(session: Session, creative_id: int) -> str:
    return input_hash(TASK_SCRIPT, script_input(session, _script_subject(session, creative_id)))


def cached_script(session: Session, creative_id: int) -> AiResult | None:
    """Roteiro ok para os dados de agora (None se mudou ou nunca rodou)."""
    linha = _find(session, creative_id, TASK_SCRIPT, script_hash(session, creative_id))
    return linha if linha is not None and linha.status == "ok" else None


def run_compliant_script(
    session: Session,
    creative_id: int,
    *,
    force: bool = False,
    client: Any = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Gera (ou devolve o guardado) o roteiro em conformidade. Devolve `{id, cached, cost_usd}`.

    Vale também para criativo "não modelar": é justamente o caminho dele.
    """
    creative = _script_subject(session, creative_id)
    insumo = script_input(session, creative)
    hash_ = input_hash(TASK_SCRIPT, insumo)
    linha = _find(session, creative_id, TASK_SCRIPT, hash_)
    if linha is not None and linha.status == "ok" and not force:
        return {"id": linha.id, "cached": True, "cost_usd": 0.0}

    agora = now or utcnow()
    llm.check_available(session, agora, task=TASK_SCRIPT)
    provider = llm.route_for(TASK_SCRIPT)
    model = llm.model_name(provider=provider)
    try:
        dados, custo = llm.complete_json(
            build_script_messages(insumo), client=client, task=TASK_SCRIPT
        )
    except llm.LLMError as exc:
        _record_error(
            session, linha, creative_id, TASK_SCRIPT, hash_, str(exc),
            provider=provider, model=model, agora=agora,
        )
        raise
    saida = validate_script(dados, insumo)
    motivos = block_reasons(session, creative_id)
    saida["nao_modelar"] = motivos or []
    llm.lock_budget(session)
    linha = _record_ok(
        session, linha, creative_id, TASK_SCRIPT, hash_, saida,
        provider=provider, model=model, agora=agora, custo=custo,
    )
    log.info(
        "Roteiro em conformidade do criativo %s gravado (custo US$ %s, conforme=%s)",
        creative_id, custo, saida["conforme"],
    )
    return {"id": linha.id, "cached": False, "cost_usd": float(custo)}


# ------------------------------------------------------------------ fila


def _no_retry(session: Session, kind: str, key: str) -> None:
    """Falha definitiva: o worker soma 1 às tentativas e a tarefa vira `failed`."""
    session.execute(
        update(Job)
        .where(Job.kind == kind, Job.dedupe_key == key, Job.status == "running")
        .values(attempts=Job.max_attempts - 1)
    )
    session.commit()


@register(CLASSIFY_KIND)
def ai_classify_sensitive(session: Session, payload: dict) -> None:
    creative_id = int(payload["creative_id"])
    key = classify_dedupe_key(creative_id)
    try:
        resultado = classify_creative(session, creative_id, force=bool(payload.get("force")))
    except llm.NO_RETRY_ERRORS as exc:
        log.warning("%s não executada: %s", key, exc)
        _no_retry(session, CLASSIFY_KIND, key)  # confirma também a linha de erro
        raise
    except llm.LLMError as exc:
        log.warning("%s falhou: %s", key, exc)
        session.commit()  # guarda a linha de erro; o worker repete
        raise
    log.info("%s -> %s", key, resultado)


@register(SCRIPT_KIND)
def compliant_script(session: Session, payload: dict) -> None:
    creative_id = int(payload["creative_id"])
    key = script_dedupe_key(creative_id)
    try:
        resultado = run_compliant_script(session, creative_id, force=bool(payload.get("force")))
    except SubjectNotFound as exc:
        log.warning("%s: %s", key, exc)
        return
    except llm.NO_RETRY_ERRORS as exc:
        log.warning("%s não executada: %s", key, exc)
        _no_retry(session, SCRIPT_KIND, key)
        raise
    except llm.LLMError as exc:
        log.warning("%s falhou: %s", key, exc)
        session.commit()
        raise
    log.info("%s -> %s", key, resultado)
