import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson, qs } from '@/lib/api'
import type { SavedFilter } from '@/lib/types'

export function useSavedFilters(scope = 'creatives') {
  return useQuery({
    queryKey: ['saved-filters', scope],
    queryFn: async () => (await api<{ items: SavedFilter[] }>(`/saved-filters${qs({ scope })}`)).items ?? [],
    staleTime: 30_000,
    retry: false,
  })
}

export function useCreateSavedFilter() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (input: { name: string; scope: string; params: Record<string, unknown> }) =>
      apiJson.post<SavedFilter>('/saved-filters', input),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['saved-filters'] }),
  })
}

export function useDeleteSavedFilter() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => apiJson.del(`/saved-filters/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['saved-filters'] }),
  })
}
