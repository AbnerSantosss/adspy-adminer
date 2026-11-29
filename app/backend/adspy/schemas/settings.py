"""Schemas das configurações editáveis."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SettingItem(BaseModel):
    key: str
    value: Any = None
    default: Any = None
    label: str
    description: str
    group: str
    type: str
    unit: str | None = None
    min: float | None = None
    max: float | None = None
    options: list[str] | None = None


class SettingGroup(BaseModel):
    key: str
    label: str


class SettingsOut(BaseModel):
    items: list[SettingItem]
    groups: list[SettingGroup]


class SettingsReset(BaseModel):
    keys: list[str] | None = Field(default=None)


class RescoreOut(BaseModel):
    queued: bool
    job_id: int | None = None


class AiProviderOut(BaseModel):
    """Um fornecedor de IA que a tela pode escolher, com a situação da chave dele."""

    id: str  # "deepseek" | "muapi" | "openrouter" | "openai_compat" | "ollama"
    label: str
    site: str  # onde pegar a chave
    key_hint: str  # formato esperado da chave
    description: str = ""  # explicação simples para a tela
    capabilities: list[str] = []  # "text", "json", "vision"
    models: list[str]  # modelos sugeridos
    model: str  # modelo em uso neste fornecedor
    free_model: bool = False  # aceita modelo digitado além das sugestões
    needs_key: bool = True  # False = local, sem chave (Ollama)
    local: bool = False  # roda no computador (custo 0, fora do teto)
    base_url: str = ""  # endereço da API em uso
    base_url_editable: bool = False
    configured: bool  # pronto para uso: chave (se usa) e endereço
    source: str | None = None  # "app", "env" ou None
    masked: str | None = None  # chave mascarada (nunca a inteira)


class AiTaskOut(BaseModel):
    id: str  # "anatomy" | "translate_adapt" | "opportunity_verdict" | "executive_summary"
    label: str
    route: str  # "padrao" ou id de fornecedor
    provider: str  # fornecedor que de fato atende a tarefa


class AiKeyOut(BaseModel):
    """Situação da IA (fornecedor ativo e chaves), sem nunca devolver uma chave inteira."""

    configured: bool
    source: str | None = None  # "app", "env" ou None
    masked: str | None = None
    model: str
    provider: str = "deepseek"
    providers: list[AiProviderOut] = []
    switch_on: bool = True  # interruptor "Usar a IA"
    enabled: bool = False  # interruptor ligado e fornecedor pronto
    cap_usd: float = 0
    spent_month_usd: float = 0
    cap_reached: bool = False
    tasks: list[AiTaskOut] = []


class AiKeyIn(BaseModel):
    key: str = Field(default="", max_length=500)
    provider: str | None = Field(default=None, max_length=40)  # None = fornecedor ativo
    # só no teste de conexão: endereço e modelo ainda não salvos
    base_url: str | None = Field(default=None, max_length=300)
    model: str | None = Field(default=None, max_length=80)


class AiProviderIn(BaseModel):
    provider: str = Field(max_length=40)
    model: str | None = Field(default=None, max_length=80)  # "" volta ao padrão
    base_url: str | None = Field(default=None, max_length=300)  # "" volta ao padrão


class AiKeyTestOut(BaseModel):
    ok: bool
    message: str
    model: str
    model_available: bool = True
    provider: str = "deepseek"
    balance_usd: float | None = None


class AiModelOut(BaseModel):
    """Um modelo da lista carregada do fornecedor (plano v6, E0)."""

    id: str  # o nome que vai na chamada
    name: str = ""
    vision: bool | None = None  # aceita imagem; None = o fornecedor não informa
    free: bool = False
    price_in_per_m: float | None = None  # US$ por milhão de tokens de entrada
    price_out_per_m: float | None = None  # US$ por milhão de tokens de saída
    price_ref_usd: float | None = None  # muapi: preço de referência, sem unidade informada
    context: int | None = None  # tamanho da janela, em tokens


class AiModelsOut(BaseModel):
    """Lista de modelos guardada para um fornecedor (vazia até o botão de carregar ser usado)."""

    provider: str
    model: str  # modelo em uso neste fornecedor
    fetched_at: str | None = None  # quando a lista foi carregada (ISO, UTC)
    items: list[AiModelOut] = []


class AiModelsLoadIn(BaseModel):
    provider: str | None = Field(default=None, max_length=40)  # None = fornecedor ativo
    key: str = Field(default="", max_length=500)  # vazia = usa a chave já gravada


class AiModelsLoadOut(AiModelsOut):
    """Resultado de "adicionar a chave e carregar os modelos". Nunca devolve a chave."""

    ok: bool = True
    loaded: bool = True  # False = chave aceita, mas a lista não veio
    key_saved: bool = False
    message: str
    balance_usd: float | None = None
