import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson } from '@/lib/api'
import type {
  AiKeyStatus,
  AiKeyTestResult,
  AiModels,
  AiModelsLoadResult,
  AiProviderId,
  JobQueued,
  SettingItem,
} from '@/lib/types'

// ------------------------------------------------------------------ chave da IA

export function useAiKey() {
  return useQuery({
    queryKey: ['ai-key'],
    queryFn: () => api<AiKeyStatus>('/settings/ai-key'),
    staleTime: 30_000,
    retry: false,
  })
}

function invalidarChave(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: ['ai-key'] })
  qc.invalidateQueries({ queryKey: ['health'] })
}

export interface AiKeyInput {
  key: string
  /** Fornecedor dono da chave; sem ele, vale o fornecedor ativo */
  provider?: AiProviderId
}

export function useSaveAiKey() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: AiKeyInput) => apiJson.put<AiKeyStatus>('/settings/ai-key', body),
    onSuccess: () => invalidarChave(qc),
  })
}

export function useDeleteAiKey() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (provider?: AiProviderId) =>
      apiJson.del<AiKeyStatus>(provider ? `/settings/ai-key?provider=${provider}` : '/settings/ai-key'),
    onSuccess: () => invalidarChave(qc),
  })
}

/** Testa uma chave digitada (ou, com texto vazio, a que está em uso). Não gasta créditos. */
export function useTestAiKey() {
  return useMutation({
    mutationFn: (body: AiKeyInput) => apiJson.post<AiKeyTestResult>('/settings/ai-key/test', body),
  })
}

/** Lista de modelos guardada para o fornecedor (vazia até a primeira carga). */
export function useAiModels(provider: AiProviderId) {
  return useQuery({
    queryKey: ['ai-models', provider],
    queryFn: () => api<AiModels>(`/settings/ai-models?provider=${provider}`),
    staleTime: 5 * 60_000,
    retry: false,
  })
}

/**
 * Confere a chave no fornecedor, grava (quando veio uma chave) e carrega a lista de modelos.
 * Sem `key`, usa a chave já gravada. Não gasta créditos.
 */
export function useLoadAiModels() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: AiKeyInput) =>
      apiJson.post<AiModelsLoadResult>('/settings/ai-models/load', body),
    onSuccess: (r) => {
      const lista: AiModels = {
        provider: r.provider,
        model: r.model,
        fetched_at: r.fetched_at,
        items: r.items,
      }
      qc.setQueryData(['ai-models', r.provider], lista)
      invalidarChave(qc)
      qc.invalidateQueries({ queryKey: ['ai-providers'] })
    },
  })
}

/** Escolhe o fornecedor da IA e, se quiser, o modelo dele (vale na hora, sem reiniciar). */
export function useSetAiProvider() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { provider: AiProviderId; model?: string }) =>
      apiJson.put<AiKeyStatus>('/settings/ai-provider', body),
    onSuccess: () => invalidarChave(qc),
  })
}

export function useSettings() {
  return useQuery({
    queryKey: ['settings'],
    queryFn: async () => (await api<{ items: SettingItem[] }>('/settings')).items ?? [],
    staleTime: 30_000,
    retry: false,
  })
}

export function useSaveSettings() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (values: Record<string, unknown>) => apiJson.patch<unknown>('/settings', values),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['settings'] }),
  })
}

export function useResetSettings() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (keys: string[]) => apiJson.post<unknown>('/settings/reset', { keys }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['settings'] }),
  })
}

export function useRescore() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiJson.post<JobQueued>('/settings/rescore'),
    onSuccess: () => {
      // As notas e os selos mudam quando a tarefa termina; a próxima consulta já os traz.
      qc.invalidateQueries({ queryKey: ['creatives'] })
      qc.invalidateQueries({ queryKey: ['creative'] })
    },
  })
}
