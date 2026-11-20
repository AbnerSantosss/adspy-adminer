"""Esquemas das rotas de IA sobre oportunidades (`adspy/api/routes/ai.py`)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from adspy.schemas.settings import AiTaskOut


class AiRunIn(BaseModel):
    force: bool = False  # refaz mesmo com resultado guardado (paga de novo)


class AiRunOut(BaseModel):
    """`pronto`: já havia resultado para os dados de agora (nada foi enfileirado)."""

    job_id: int | None = None
    status: Literal["pronto", "na_fila", "ja_na_fila"]
    result_id: int | None = None


class AiResultOut(BaseModel):
    id: int
    subject_type: str  # product | creative
    subject_id: int
    task: str
    task_label: str
    prompt_version: str
    provider: str | None = None
    model: str | None = None
    status: str  # ok | erro
    output: dict[str, Any] | None = None
    error: str | None = None
    cost_usd: float
    created_at: datetime
    current: bool  # feito com os dados e a versão do pedido de agora
    hidden: bool = False  # plano v5: tradução de criativo "não modelar" (output vem nulo)


class AiJobOut(BaseModel):
    id: int
    task: str
    status: str  # pending | running | failed
    attempts: int
    max_attempts: int
    last_error: str | None = None  # só a mensagem, sem chave
    created_at: datetime


class AiResultsOut(BaseModel):
    subject_type: str
    subject_id: int
    enabled: bool  # IA ligada e com chave no fornecedor padrão
    items: list[AiResultOut]  # o resultado mais recente de cada tarefa
    jobs: list[AiJobOut]  # pedidos na fila, rodando ou que falharam por último
    # plano v5: criativo "não modelar": {detail, blocked: "do_not_model", reasons}
    blocked: dict[str, Any] | None = None


class AiProviderInfo(BaseModel):
    """Fornecedor sem nenhuma informação de chave (nem a mascarada)."""

    id: str
    label: str
    description: str = ""
    capabilities: list[str] = []
    models: list[str]
    model: str
    free_model: bool = False
    needs_key: bool = True
    local: bool = False
    paid: bool = True
    configured: bool
    active: bool


class AiProvidersOut(BaseModel):
    active: str
    enabled: bool
    items: list[AiProviderInfo]
    tasks: list[AiTaskOut]
