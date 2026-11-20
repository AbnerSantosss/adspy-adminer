"""Bloqueio de cópia para criativos marcados "não modelar" (plano v5, N3).

Um criativo com `creative_sensitive.do_not_model = true` continua visível para estudo, mas a
modelagem com IA não gera cópia dele: `translate_adapt` (opportunity_ai) e `modeling_brief`
(brief) recusam com o motivo. O caminho que sobra é o roteiro em conformidade
(`adspy.modeling.sensitive_ai`, tarefa `compliant_script`), que não copia frases do original.

Este módulo só lê o banco e não chama a IA: a modelagem, as rotas e a IA de classificação
importam daqui sem criar ciclo.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from adspy.models import CreativeSensitive

# bandeiras graves (plano v5 §risk): qualquer uma liga `do_not_model`
GRAVE_FLAGS: tuple[str, ...] = (
    "remedio_controlado",
    "promessa_cura",
    "noticia_falsa",
    "celebridade",
    "deepfake_suspeito",
    "cloaking_suspeito",
    "desvio_pagina",
)

FLAG_LABELS: dict[str, str] = {
    "remedio_controlado": "remédio controlado vendido sem receita ou como versão natural",
    "promessa_cura": "promessa de cura",
    "noticia_falsa": "notícia ou reportagem falsa",
    "celebridade": "uso de pessoa pública",
    "deepfake_suspeito": "suspeita de vídeo ou voz falsos (deepfake)",
    "cloaking_suspeito": "suspeita de página disfarçada (cloaking)",
    "desvio_pagina": "a página de venda é de outro assunto",
    "glp1": "remédio de GLP-1 ou caneta emagrecedora",
    "selo_orgao": "selo de órgão (Anvisa, FDA) sem prova",
    "autoridade_medica": "autoridade médica usada como prova",
    "antes_depois": "antes e depois em emagrecimento",
    "prescricao_online": "receita pela internet",
}

BLOCKED_CODE = "do_not_model"
GENERIC_REASON = "marcado como \"não modelar\""


class ModelingBlocked(ValueError):
    """O criativo está marcado "não modelar": a modelagem não gera cópia dele."""

    def __init__(self, creative_id: int, reasons: list[str]) -> None:
        self.creative_id = creative_id
        self.reasons = reasons
        super().__init__(blocked_message(reasons))


def flag_label(flag: str) -> str:
    return FLAG_LABELS.get(flag, flag.replace("_", " "))


def blocked_message(reasons: list[str]) -> str:
    motivo = "; ".join(reasons) if reasons else GENERIC_REASON
    return (
        f"Este criativo não pode ser copiado nem traduzido ({motivo}). Use o roteiro em "
        "conformidade, que cria um texto novo sem as promessas e os elementos proibidos."
    )


def block_reasons(session: Session, creative_id: int) -> list[str] | None:
    """Motivos do bloqueio em pt-BR (None: pode modelar). Lista vazia nunca volta: sem bandeira
    grave conhecida, o motivo é o genérico."""
    linha = session.get(CreativeSensitive, creative_id)
    if linha is None or not linha.do_not_model:
        return None
    flags = [f for f in GRAVE_FLAGS if f in (linha.risk_flags or [])]
    return [flag_label(f) for f in flags] or [GENERIC_REASON]


def block_info(session: Session, creative_id: int) -> dict[str, Any] | None:
    """`{"blocked": "do_not_model", "reasons": [...]}` para o corpo do 409 (None: livre)."""
    motivos = block_reasons(session, creative_id)
    if motivos is None:
        return None
    return {"blocked": BLOCKED_CODE, "reasons": motivos}


def ensure_can_model(session: Session, creative_id: int) -> None:
    """Levanta `ModelingBlocked` quando o criativo está marcado "não modelar"."""
    motivos = block_reasons(session, creative_id)
    if motivos is not None:
        raise ModelingBlocked(creative_id, motivos)
