import { useMutation, useQueryClient } from '@tanstack/react-query'
import { apiJson } from '@/lib/api'
import type { AiKeyStatus, AiProviderId, AiTaskId } from '@/lib/types'

/**
 * Configuração da IA na tela de Configurações (plano v4 T2): fornecedor com modelo e endereço,
 * interruptor, teto do mês e roteamento por tarefa. Tudo vale na hora, sem reiniciar.
 */

function invalidarIa(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: ['ai-key'] })
  qc.invalidateQueries({ queryKey: ['ai-providers'] })
  qc.invalidateQueries({ queryKey: ['health'] })
  qc.invalidateQueries({ queryKey: ['settings'] })
}

export interface AiProviderConfig {
  provider: AiProviderId
  /** "" volta ao padrão; ausente fica como está */
  model?: string
  /** Endereço da API (só compatível com OpenAI e Ollama). "" volta ao padrão */
  base_url?: string
}

/** Escolhe o fornecedor e, se quiser, o modelo e o endereço dele. */
export function useSaveAiProviderConfig() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: AiProviderConfig) => apiJson.put<AiKeyStatus>('/settings/ai-provider', body),
    onSuccess: () => invalidarIa(qc),
  })
}

export interface AiSwitches {
  /** Interruptor "Usar a IA" */
  ai_on?: boolean
  /** Teto mensal em US$ (0 = sem gasto com IA paga) */
  ai_monthly_cap_usd?: number
  /** Fornecedor de cada tarefa: "padrao" ou id do fornecedor */
  routing?: Partial<Record<AiTaskId, 'padrao' | AiProviderId>>
}

/** Grava interruptor, teto e roteamento pelo `PATCH /settings` (chaves `ai_routing.<tarefa>`). */
export function useSaveAiSwitches() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ routing, ...resto }: AiSwitches) => {
      const corpo: Record<string, unknown> = { ...resto }
      for (const [tarefa, rota] of Object.entries(routing ?? {})) corpo[`ai_routing.${tarefa}`] = rota
      return apiJson.patch<unknown>('/settings', corpo)
    },
    onSuccess: () => invalidarIa(qc),
  })
}
