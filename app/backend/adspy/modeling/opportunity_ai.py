"""Tarefas de IA sobre oportunidades (plano v4 T2): veredito, resumo executivo e tradução.

Tarefas (`ai_results.task`):
- `opportunity_verdict` (produto): modelar, validar ou descartar, com motivos e riscos;
- `executive_summary` (produto): potencial, por que funciona, riscos, preço e CPA máximo;
- `translate_adapt` (criativo): tradução do anúncio para o português e adaptação ao Brasil.

Regras que não dependem da IA:
- a mesma pergunta só é paga uma vez: o resultado fica em `ai_results`, identificado pelo
  `input_hash` (sha256 do insumo normalizado, com a versão do pedido dentro). Só `force` refaz;
- preço recomendado e CPA máximo são sempre copiados da conta em código (`adspy.pricing.calc`),
  nunca da resposta da IA;
- risco regulatório alto nunca sai como "Recomendado para modelar": cai para "validar" com o risco
  escrito, ou fica "descartar";
- frases de garantia ("lucro garantido", "com certeza", "sem risco"...) são suavizadas;
- criativo marcado "não modelar" (`creative_sensitive.do_not_model`, plano v5) não é traduzido:
  `run_task` levanta `ModelingBlocked` antes de olhar o cache ou chamar a IA (ver
  `adspy.modeling.compliance`); o caminho é o roteiro em conformidade.

Fila `analyze`, tipo `ai_task`, payload `{"subject_type", "subject_id", "task", "force"?}`, chave de
dedupe `ai:<subject_type>:<id>:<task>`. IA desligada, teto atingido, chave recusada ou sem saldo
falham sem repetir; a mensagem em português fica em `jobs.last_error`.

Importar este módulo registra o handler (`adspy.jobs.handlers.HANDLER_MODULES` já o lista).
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from adspy.jobs.handlers import register
from adspy.jobs.scheduler import get_setting, utcnow
from adspy.modeling import llm
from adspy.modeling.compliance import ModelingBlocked, ensure_can_model
from adspy.models import AiResult, Creative, CreativeAnalysis, Job, Product
from adspy.pricing import calc

log = logging.getLogger(__name__)

QUEUE_AI = "analyze"
AI_TASK_KIND = "ai_task"
AI_TASK_MAX_ATTEMPTS = 2

TASK_VERDICT = "opportunity_verdict"
TASK_SUMMARY = "executive_summary"
TASK_TRANSLATE = "translate_adapt"
PRODUCT_TASKS = (TASK_VERDICT, TASK_SUMMARY)
CREATIVE_TASKS = (TASK_TRANSLATE,)
SUBJECT_TASKS: dict[str, tuple[str, ...]] = {"product": PRODUCT_TASKS, "creative": CREATIVE_TASKS}

# Sobe quando o pedido ou o formato de saída mudam: o hash muda e o resultado antigo deixa de
# valer como atual (continua guardado).
PROMPT_VERSION: dict[str, str] = {
    TASK_VERDICT: "veredito-v1",
    TASK_SUMMARY: "resumo-v1",
    TASK_TRANSLATE: "traducao-v1",
}

VERDICTS = ("modelar", "validar", "descartar")
VERDICT_LABELS: dict[str, str] = {
    "modelar": "Recomendado para modelar",
    "validar": "Interessante, mas exige validação",
    "descartar": "Não recomendado",
}
POTENTIALS = ("alto", "medio", "baixo")
REG_RISK_ALERT = (
    "Risco regulatório alto: promessas de saúde, dinheiro ou resultado podem ser barradas pelo "
    "Meta e pela Anvisa/Procon. Valide a oferta e o texto antes de investir."
)
PT_NOTE = (
    "O anúncio original já está em português; o foco aqui é a adaptação ao público brasileiro."
)

TEXT_LIMIT = 1500
TRANSCRIPT_LIMIT = 4000
ITEM_LIMIT = 300
LIST_LIMIT = 8

PRICING_KEYS = (
    "sale_price", "min_price", "recommended_price", "price_range", "cpa_max", "break_even_cpa",
    "expected_cpa", "profit", "margin_pct", "total_cost", "viable", "reason", "estimated_fields",
)
ANATOMY_KEYS = (
    "resumo", "formato", "gancho", "angulo", "publico", "nivel_consciencia", "dor_principal",
    "promessa", "prova", "oferta", "chamada", "o_que_modelar", "alertas", "pais_alvo",
    "avaliacao_cultural_br", "potencial_br",
)


class SubjectNotFound(LookupError):
    """Produto ou criativo inexistente."""


def dedupe_key(subject_type: str, subject_id: int, task: str) -> str:
    return f"ai:{subject_type}:{subject_id}:{task}"


def normalize_task(task: str) -> str:
    """Aceita `opportunity-verdict` ou `opportunity_verdict`."""
    return (task or "").strip().lower().replace("-", "_")


# ------------------------------------------------------------------ insumo


def _clip(text_: str | None, limit: int) -> str:
    text_ = " ".join((text_ or "").split())
    return text_ if len(text_) <= limit else text_[: limit - 1].rstrip() + "…"


def _num(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def _jsonable(value: Any) -> Any:
    """Decimal, datas e tuplas viram tipos de JSON (o hash e o pedido usam a mesma forma)."""
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def _is_pt(language: str | None) -> bool:
    return (language or "").strip().lower().startswith("pt")


def product_pricing(session: Session, product: Product) -> dict[str, Any]:
    """A conta gravada no produto; sem ela, calcula agora com os custos e os padrões."""
    if product.pricing:
        return dict(product.pricing)
    defaults = get_setting(session, "pricing_defaults", {}) or {}
    return calc.compute(product.price_brl, product.pricing_input or {}, defaults)


def main_creative(session: Session, product_id: int) -> Creative | None:
    """O criativo de maior nota do produto."""
    return session.scalar(
        select(Creative)
        .where(Creative.product_id == product_id)
        .order_by(Creative.score.desc(), Creative.id)
        .limit(1)
    )


def _creative_block(creative: Creative, analysis: CreativeAnalysis | None) -> dict[str, Any]:
    anatomia = (analysis.anatomy or {}) if analysis is not None else {}
    return {
        "id": creative.id,
        "formato": creative.display_format,
        "texto": _clip(creative.body_text, TEXT_LIMIT),
        "titulo": _clip(creative.title, ITEM_LIMIT),
        "descricao_link": _clip(creative.link_description, ITEM_LIMIT),
        "cta": _clip(creative.cta_text, ITEM_LIMIT),
        "paises": sorted(creative.countries or []),
        "idioma": (
            (analysis.language if analysis is not None and analysis.language else None)
            or creative.language
            or ""
        ).lower(),
        "transcricao": _clip(analysis.transcript if analysis else None, TRANSCRIPT_LIMIT),
        "transcricao_pt": _clip(analysis.transcript_pt if analysis else None, TRANSCRIPT_LIMIT),
        "anatomia": {k: anatomia[k] for k in ANATOMY_KEYS if anatomia.get(k)},
    }


def product_input(session: Session, product: Product) -> dict[str, Any]:
    pricing = product_pricing(session, product)
    principal = main_creative(session, product.id)
    analysis = session.get(CreativeAnalysis, principal.id) if principal is not None else None
    return _jsonable({
        "produto": {
            "id": product.id,
            "nome": _clip(product.title, ITEM_LIMIT),
            "dominio": product.domain,
            "categoria": product.category or "",
            "nicho": product.niche or "",
            "tags": sorted(product.niche_tags or []),
            "paises": sorted(product.countries or []),
            "preco_brl": _num(product.price_brl),
            "preco_original": _num(product.price),
            "moeda": product.currency or "",
        },
        "oportunidade": {
            "nota": _num(product.opportunity),
            "detalhe": product.opp_breakdown or {},
            "confianca": _num(product.opp_confidence),
            "evidencia": product.evidence_level or "",
            "adequacao_br": _num(product.br_fit),
            "saturacao_br": _num(product.saturation),
            "risco_regulatorio": product.reg_risk or "",
        },
        "precificacao": {k: pricing.get(k) for k in PRICING_KEYS if k in pricing},
        "criativo_principal": (
            _creative_block(principal, analysis) if principal is not None else None
        ),
    })


def creative_input(session: Session, creative: Creative) -> dict[str, Any]:
    analysis = session.get(CreativeAnalysis, creative.id)
    product = session.get(Product, creative.product_id) if creative.product_id else None
    return _jsonable({
        "criativo": _creative_block(creative, analysis),
        "produto": (
            {
                "nome": _clip(product.title, ITEM_LIMIT),
                "categoria": product.category or "",
                "preco_brl": _num(product.price_brl),
                "risco_regulatorio": product.reg_risk or "",
            }
            if product is not None
            else None
        ),
    })


def build_input(
    session: Session, subject_type: str, subject_id: int, task: str
) -> dict[str, Any]:
    if task not in SUBJECT_TASKS.get(subject_type, ()):
        raise ValueError(f"Tarefa '{task}' não existe para {subject_type}.")
    if subject_type == "product":
        product = session.get(Product, subject_id)
        if product is None:
            raise SubjectNotFound(f"Produto {subject_id} não encontrado.")
        return product_input(session, product)
    creative = session.get(Creative, subject_id)
    if creative is None:
        raise SubjectNotFound(f"Criativo {subject_id} não encontrado.")
    return creative_input(session, creative)


def input_hash(task: str, insumo: dict[str, Any]) -> str:
    corpo = json.dumps(
        {"task": task, "versao": PROMPT_VERSION[task], "insumo": insumo},
        sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str,
    )
    return hashlib.sha256(corpo.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ pedido

_COMMON_RULES = (
    "Regras fixas:\n"
    "- Responda em português do Brasil, somente com um objeto JSON no formato pedido.\n"
    "- Use SOMENTE os dados enviados. Não invente números, vendas, avaliações nem fatos.\n"
    "- Nunca prometa resultado: nada de \"garantido\", \"com certeza\", \"sem risco\", "
    "\"100%\" ou \"lucro certo\". Fale em sinais, chances e hipóteses a validar.\n"
    "- Preço, CPA e margem vêm da conta enviada em \"precificacao\": não recalcule nem troque.\n"
    "- Considere o público brasileiro (cultura, poder de compra, regras do Meta e da Anvisa).\n"
)

VERDICT_SCHEMA = """{
  "verdict": "modelar | validar | descartar",
  "reasons": ["motivo curto, baseado nos dados"],
  "risks": ["risco curto"],
  "br_potential": "alto | medio | baixo",
  "br_adaptation": "o que mudar para vender no Brasil",
  "confidence": 0.0
}"""

SUMMARY_SCHEMA = """{
  "potencial": "alto | medio | baixo",
  "por_que_funciona": ["motivo curto"],
  "riscos": ["risco curto"],
  "veredito": "modelar | validar | descartar",
  "texto": "resumo executivo em 3 a 5 frases, linguagem simples"
}"""

TRANSLATE_SCHEMA = """{
  "idioma_original": "código do idioma do anúncio (en, es, pt...)",
  "transcricao_pt": "transcrição traduzida para o português do Brasil",
  "copy_pt": "texto do anúncio traduzido e adaptado",
  "gancho_pt": "gancho (primeira frase) em português",
  "cta_pt": "chamada para ação em português",
  "adaptacao_cultural": "o que muda para o público brasileiro",
  "pode_modelar_br": true,
  "ajustes": ["ajuste concreto"],
  "riscos_culturais": ["risco cultural ou de política de anúncios"]
}"""

SYSTEM_PROMPTS: dict[str, str] = {
    TASK_VERDICT: (
        "Você avalia produtos de dropshipping para quem vai modelar a oferta no Brasil.\n"
        + _COMMON_RULES
        + "- \"modelar\" só com sinais fortes e conta viável; na dúvida, \"validar\".\n"
        "- Com risco regulatório alto, nunca \"modelar\": use \"validar\" (dizendo o risco) ou "
        "\"descartar\".\n"
        "- \"confidence\" vai de 0 a 1 e reflete a força das evidências.\n"
        f"Formato:\n{VERDICT_SCHEMA}"
    ),
    TASK_SUMMARY: (
        "Você escreve o resumo executivo de um produto para quem vai decidir se testa no Brasil.\n"
        + _COMMON_RULES
        + "- Com risco regulatório alto, nunca \"modelar\" e diga o risco em \"riscos\".\n"
        f"Formato:\n{SUMMARY_SCHEMA}"
    ),
    TASK_TRANSLATE: (
        "Você traduz e adapta anúncios de resposta direta para o público brasileiro.\n"
        "Regras fixas:\n"
        "- Responda somente com um objeto JSON no formato pedido, em português do Brasil.\n"
        "- Traduza com fidelidade; não acrescente promessas que o original não faz.\n"
        "- Se o original já estiver em português, não traduza: diga isso em "
        "\"adaptacao_cultural\" e foque no que ajustar para o Brasil.\n"
        "- Aponte promessas que o Meta ou a Anvisa podem barrar em \"riscos_culturais\".\n"
        "- Campo sem material fica vazio (\"\" ou []).\n"
        f"Formato:\n{TRANSLATE_SCHEMA}"
    ),
}


def build_messages(task: str, insumo: dict[str, Any]) -> list[dict[str, str]]:
    dados = json.dumps(insumo, ensure_ascii=False, indent=1, sort_keys=True)
    return [
        {"role": "system", "content": SYSTEM_PROMPTS[task]},
        {"role": "user", "content": f"## Dados\n```json\n{dados}\n```"},
    ]


# ------------------------------------------------------------------ validação da saída

_SOFTEN: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(p, re.IGNORECASE), r)
    for p, r in (
        (r"\blucro\s+(?:garantido|certo|assegurado)\b", "lucro possível"),
        (r"\bsucesso\s+(?:garantido|certo)\b", "boa chance de sucesso"),
        (r"\b100\s?%\s*(?:de\s+)?(?:garantid[oa]s?|cert[oa]s?|segur[oa]s?|sucesso|chance)\b",
         "boa chance"),
        (r"\bgarantid[oa]s?\b", "provável"),
        (r"\bgarante\b", "favorece"),
        (r"\bcom\s+(?:toda\s+)?certeza\b", "provavelmente"),
        (r"\bcerteza\s+absoluta\b", "boa indicação"),
        (r"\bcertamente\b", "provavelmente"),
        (r"\bsem\s+(?:nenhum\s+)?riscos?\b", "com risco menor"),
        (r"\brisco\s+zero\b", "risco menor"),
        (r"\bnão\s+tem\s+como\s+dar\s+errado\b", "tem chance de dar certo"),
    )
)


def soften(text_: str) -> str:
    """Troca linguagem de garantia por linguagem de chance."""
    for padrao, troca in _SOFTEN:
        text_ = padrao.sub(troca, text_)
    return text_


def _s(value: Any, limit: int = TEXT_LIMIT) -> str:
    if isinstance(value, str):
        return _clip(value, limit)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return ""


def _text(value: Any, limit: int = TEXT_LIMIT) -> str:
    return soften(_s(value, limit))


def _items(value: Any, *, analysis: bool = True) -> list[str]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    saida: list[str] = []
    for item in value:
        texto = _s(item, ITEM_LIMIT)
        if texto:
            saida.append(soften(texto) if analysis else texto)
        if len(saida) >= LIST_LIMIT:
            break
    return saida


def _choice(value: Any, options: tuple[str, ...], default: str) -> str:
    texto = _s(value, 40).lower()
    texto = texto.replace("é", "e").replace("á", "a")  # "médio"
    return texto if texto in options else default


def _confidence(value: Any) -> float:
    numero = _num(value)
    if numero is None:
        return 0.5
    if 1 < numero <= 100:
        numero /= 100  # veio em porcentagem
    return round(min(max(numero, 0.0), 1.0), 2)


def _bool(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("true", "sim", "yes", "1")
    return bool(value)


def _reg_risk_high(insumo: dict[str, Any]) -> bool:
    oportunidade = insumo.get("oportunidade") or {}
    produto = insumo.get("produto") or {}
    risco = oportunidade.get("risco_regulatorio") or produto.get("risco_regulatorio") or ""
    return str(risco).lower() == "alto"


def _with_reg_risk(riscos: list[str]) -> list[str]:
    if any("regulat" in r.lower() for r in riscos):
        return riscos
    return [REG_RISK_ALERT, *riscos][:LIST_LIMIT]


def _cap_verdict(verdict: str, insumo: dict[str, Any]) -> str:
    return "validar" if verdict == "modelar" and _reg_risk_high(insumo) else verdict


def _validate_verdict(dados: dict[str, Any], insumo: dict[str, Any]) -> dict[str, Any]:
    verdict = _cap_verdict(_choice(dados.get("verdict"), VERDICTS, "validar"), insumo)
    risks = _items(dados.get("risks"))
    if _reg_risk_high(insumo):
        risks = _with_reg_risk(risks)
    return {
        "verdict": verdict,
        "label": VERDICT_LABELS[verdict],
        "reasons": _items(dados.get("reasons")),
        "risks": risks,
        "br_potential": _choice(dados.get("br_potential"), POTENTIALS, "medio"),
        "br_adaptation": _text(dados.get("br_adaptation")),
        "confidence": _confidence(dados.get("confidence")),
    }


def _validate_summary(dados: dict[str, Any], insumo: dict[str, Any]) -> dict[str, Any]:
    pricing = insumo.get("precificacao") or {}
    veredito = _cap_verdict(_choice(dados.get("veredito"), VERDICTS, "validar"), insumo)
    riscos = _items(dados.get("riscos"))
    if _reg_risk_high(insumo):
        riscos = _with_reg_risk(riscos)
    return {
        "potencial": _choice(dados.get("potencial"), POTENTIALS, "medio"),
        "por_que_funciona": _items(dados.get("por_que_funciona")),
        "riscos": riscos,
        # sempre da conta em código, nunca da IA
        "preco_recomendado_brl": _num(pricing.get("recommended_price")),
        "cpa_maximo_brl": _num(pricing.get("cpa_max")),
        "veredito": veredito,
        "veredito_label": VERDICT_LABELS[veredito],
        "texto": _text(dados.get("texto"), 2000),
    }


def _validate_translate(dados: dict[str, Any], insumo: dict[str, Any]) -> dict[str, Any]:
    criativo = insumo.get("criativo") or {}
    idioma = _s(dados.get("idioma_original"), 10).lower() or (criativo.get("idioma") or "")
    ja_pt = _is_pt(criativo.get("idioma")) or _is_pt(idioma)
    adaptacao = _text(dados.get("adaptacao_cultural"))
    if ja_pt:
        idioma = "pt"
        # sem tradução: o texto original vale como está
        transcricao = criativo.get("transcricao") or ""
        copy = criativo.get("texto") or ""
        if not adaptacao.startswith(PT_NOTE):
            adaptacao = f"{PT_NOTE} {adaptacao}".strip()
    else:
        transcricao = _s(dados.get("transcricao_pt"), TRANSCRIPT_LIMIT) or (
            criativo.get("transcricao_pt") or ""
        )
        copy = _s(dados.get("copy_pt"))
    return {
        "idioma_original": idioma,
        "ja_em_portugues": ja_pt,
        "transcricao_pt": transcricao,
        "copy_pt": copy,
        "gancho_pt": _s(dados.get("gancho_pt"), ITEM_LIMIT),
        "cta_pt": _s(dados.get("cta_pt"), ITEM_LIMIT) or (criativo.get("cta") if ja_pt else ""),
        "adaptacao_cultural": adaptacao,
        "pode_modelar_br": _bool(dados.get("pode_modelar_br")),
        "ajustes": _items(dados.get("ajustes")),
        "riscos_culturais": _items(dados.get("riscos_culturais")),
    }


_VALIDATORS = {
    TASK_VERDICT: _validate_verdict,
    TASK_SUMMARY: _validate_summary,
    TASK_TRANSLATE: _validate_translate,
}


def validate_output(task: str, dados: Any, insumo: dict[str, Any]) -> dict[str, Any]:
    """Saída sempre no formato do contrato, mesmo com resposta incompleta ou fora do padrão."""
    return _VALIDATORS[task](dados if isinstance(dados, dict) else {}, insumo)


# ------------------------------------------------------------------ execução


def _find(
    session: Session, subject_type: str, subject_id: int, task: str, hash_: str
) -> AiResult | None:
    return session.scalar(
        select(AiResult).where(
            AiResult.subject_type == subject_type,
            AiResult.subject_id == subject_id,
            AiResult.task == task,
            AiResult.input_hash == hash_,
        )
    )


def cached_result(
    session: Session, subject_type: str, subject_id: int, task: str
) -> AiResult | None:
    """Resultado ok para o insumo de agora (None se o insumo mudou ou nunca rodou)."""
    insumo = build_input(session, subject_type, subject_id, task)
    linha = _find(session, subject_type, subject_id, task, input_hash(task, insumo))
    return linha if linha is not None and linha.status == "ok" else None


def run_task(
    session: Session,
    subject_type: str,
    subject_id: int,
    task: str,
    *,
    force: bool = False,
    client: Any = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Roda a tarefa (ou devolve o resultado guardado). Devolve `{id, cached, cost_usd}`.

    Tradução de criativo marcado "não modelar": levanta `ModelingBlocked` sem chamar a IA.
    """
    task = normalize_task(task)
    insumo = build_input(session, subject_type, subject_id, task)
    if subject_type == "creative" and task == TASK_TRANSLATE:
        ensure_can_model(session, subject_id)
    hash_ = input_hash(task, insumo)
    linha = _find(session, subject_type, subject_id, task, hash_)
    if linha is not None and linha.status == "ok" and not force:
        return {"id": linha.id, "cached": True, "cost_usd": 0.0}

    llm.check_available(session, now, task=task)
    provider = llm.route_for(task)
    model = llm.model_name(provider=provider)
    agora = now or utcnow()
    try:
        dados, custo = llm.complete_json(build_messages(task, insumo), client=client, task=task)
    except llm.LLMError as exc:
        if linha is None:
            linha = AiResult(
                subject_type=subject_type, subject_id=subject_id, task=task,
                prompt_version=PROMPT_VERSION[task], input_hash=hash_, cost_usd=Decimal("0"),
            )
            session.add(linha)
        if linha.status != "ok":  # um resultado bom nunca é trocado por um erro
            linha.status = "erro"
            linha.error = llm.redact(str(exc))
            linha.provider, linha.model = provider, model
            linha.created_at = agora
        session.flush()
        raise

    saida = validate_output(task, dados, insumo)
    llm.lock_budget(session)  # registro do custo sob a trava do teto
    if linha is None:
        linha = AiResult(
            subject_type=subject_type, subject_id=subject_id, task=task, input_hash=hash_,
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
    log.info(
        "IA %s de %s %s gravada (custo US$ %s, %s/%s)",
        task, subject_type, subject_id, custo, provider, model,
    )
    return {"id": linha.id, "cached": False, "cost_usd": float(custo)}


def _no_retry(session: Session, key: str) -> None:
    """Falha definitiva: o worker soma 1 às tentativas e a tarefa vira `failed` (ver tasks.py)."""
    session.execute(
        update(Job)
        .where(Job.kind == AI_TASK_KIND, Job.dedupe_key == key, Job.status == "running")
        .values(attempts=Job.max_attempts - 1)
    )
    session.commit()


@register(AI_TASK_KIND)
def ai_task(session: Session, payload: dict) -> None:
    subject_type = str(payload["subject_type"])
    subject_id = int(payload["subject_id"])
    task = normalize_task(str(payload["task"]))
    key = dedupe_key(subject_type, subject_id, task)
    try:
        resultado = run_task(
            session, subject_type, subject_id, task, force=bool(payload.get("force"))
        )
    except SubjectNotFound as exc:
        log.warning("ai_task %s: %s", key, exc)
        return  # sumiu: nada a fazer, sem repetir
    except ModelingBlocked as exc:
        log.warning("ai_task %s bloqueada: %s", key, exc)
        return  # "não modelar": repetir não muda nada
    except llm.NO_RETRY_ERRORS as exc:
        log.warning("ai_task %s não executada: %s", key, exc)
        _no_retry(session, key)  # confirma também a linha de erro
        raise
    except llm.LLMError as exc:
        log.warning("ai_task %s falhou: %s", key, exc)
        session.commit()  # guarda a linha de erro; o worker repete
        raise
    log.info("ai_task %s -> %s", key, resultado)
