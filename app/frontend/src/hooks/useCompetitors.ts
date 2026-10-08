import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson, qs } from '@/lib/api'
import type { Competitor, CompetitorDiff, DailyStat } from '@/lib/types'

export function useCompetitors() {
  return useQuery({
    queryKey: ['competitors'],
    queryFn: () => api<{ items: Competitor[]; total: number }>('/competitors'),
    staleTime: 30_000,
    retry: false,
  })
}

export function useCompetitorDiff(id: string | number | undefined, days: 1 | 7) {
  return useQuery({
    queryKey: ['competitor-diff', String(id), days],
    queryFn: () => api<CompetitorDiff>(`/competitors/${id}/diff${qs({ days })}`),
    enabled: id !== undefined && id !== '',
    staleTime: 30_000,
    retry: false,
  })
}

export function useCompetitorStats(id: string | number | undefined, days = 30) {
  return useQuery({
    queryKey: ['competitor-stats', String(id), days],
    queryFn: () => api<{ series: DailyStat[] }>(`/competitors/${id}/stats${qs({ days })}`),
    enabled: id !== undefined && id !== '',
    staleTime: 30_000,
    retry: false,
  })
}

function useInvalidateCompetitors() {
  const qc = useQueryClient()
  return () => {
    qc.invalidateQueries({ queryKey: ['competitors'] })
    qc.invalidateQueries({ queryKey: ['competitor-diff'] })
    qc.invalidateQueries({ queryKey: ['competitor-stats'] })
    qc.invalidateQueries({ queryKey: ['pages'] })
  }
}

export function useCreateCompetitor() {
  const invalidar = useInvalidateCompetitors()
  return useMutation({
    mutationFn: (input: { name: string; notes?: string | null }) =>
      apiJson.post<Competitor>('/competitors', input),
    onSuccess: invalidar,
  })
}

export function useUpdateCompetitor() {
  const invalidar = useInvalidateCompetitors()
  return useMutation({
    mutationFn: ({ id, patch }: { id: number; patch: { name?: string; notes?: string | null } }) =>
      apiJson.patch<Competitor>(`/competitors/${id}`, patch),
    onSuccess: invalidar,
  })
}

export function useDeleteCompetitor() {
  const invalidar = useInvalidateCompetitors()
  return useMutation({
    mutationFn: (id: number) => apiJson.del(`/competitors/${id}`),
    onSuccess: invalidar,
  })
}

export function useAddCompetitorPage() {
  const invalidar = useInvalidateCompetitors()
  return useMutation({
    // Mandamos o texto nos dois nomes de campo conhecidos (`input` e `url_or_id`); a API ignora o que não usa.
    mutationFn: ({ id, input }: { id: number; input: string }) =>
      apiJson.post<unknown>(`/competitors/${id}/pages`, { input, url_or_id: input }),
    onSuccess: invalidar,
  })
}

export function useRemoveCompetitorPage() {
  const invalidar = useInvalidateCompetitors()
  return useMutation({
    mutationFn: ({ id, pageId }: { id: number; pageId: number }) =>
      apiJson.del(`/competitors/${id}/pages/${pageId}`),
    onSuccess: invalidar,
  })
}
