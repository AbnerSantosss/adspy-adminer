import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson } from '@/lib/api'
import type { JobQueued, SettingItem } from '@/lib/types'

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
