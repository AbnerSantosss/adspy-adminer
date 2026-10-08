import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson } from '@/lib/api'
import type { JobQueued, Keyword, KeywordInput, KeywordPatch, Paginated } from '@/lib/types'

/** A API pode devolver lista simples ou `{items, ...}`; aceitamos as duas. */
function normalizeList<T>(data: T[] | Paginated<T> | null | undefined): T[] {
  if (!data) return []
  return Array.isArray(data) ? data : (data.items ?? [])
}

export function useKeywords() {
  return useQuery({
    queryKey: ['keywords'],
    queryFn: async () => normalizeList(await api<Keyword[] | Paginated<Keyword>>('/keywords')),
    staleTime: 60_000,
  })
}

export function useCreateKeyword() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (input: KeywordInput) => apiJson.post<Keyword>('/keywords', input),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['keywords'] }),
  })
}

export function useUpdateKeyword() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, patch }: { id: number; patch: KeywordPatch }) =>
      apiJson.patch<Keyword>(`/keywords/${id}`, patch),
    onMutate: async ({ id, patch }) => {
      await qc.cancelQueries({ queryKey: ['keywords'] })
      const anterior = qc.getQueryData<Keyword[]>(['keywords'])
      if (anterior) {
        qc.setQueryData<Keyword[]>(
          ['keywords'],
          anterior.map((k) => (k.id === id ? { ...k, ...patch } : k)),
        )
      }
      return { anterior }
    },
    onError: (_erro, _vars, ctx) => {
      if (ctx?.anterior) qc.setQueryData(['keywords'], ctx.anterior)
    },
    onSettled: () => qc.invalidateQueries({ queryKey: ['keywords'] }),
  })
}

export function useDeleteKeyword() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => apiJson.del(`/keywords/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['keywords'] }),
  })
}

export function useRunKeyword() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => apiJson.post<JobQueued>(`/keywords/${id}/run`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['runs'] })
      qc.invalidateQueries({ queryKey: ['keywords'] })
    },
  })
}
