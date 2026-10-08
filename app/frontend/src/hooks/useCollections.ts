import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson } from '@/lib/api'
import type { Collection, CollectionDetail } from '@/lib/types'

export function useCollections() {
  return useQuery({
    queryKey: ['collections'],
    queryFn: () => api<{ items: Collection[]; total: number }>('/collections'),
    staleTime: 30_000,
    retry: false,
  })
}

export function useCollection(id: string | number | undefined) {
  return useQuery({
    queryKey: ['collection', String(id)],
    queryFn: () => api<CollectionDetail>(`/collections/${id}`),
    enabled: id !== undefined && id !== '',
    staleTime: 15_000,
    retry: false,
  })
}

/** Depois de qualquer mudança em coleção, recarrega listas, dossiês e a grade (filtro por coleção). */
function useInvalidarColecoes() {
  const qc = useQueryClient()
  return () => {
    qc.invalidateQueries({ queryKey: ['collections'] })
    qc.invalidateQueries({ queryKey: ['collection'] })
    qc.invalidateQueries({ queryKey: ['creative'] })
    qc.invalidateQueries({ queryKey: ['creatives'] })
  }
}

export function useCreateCollection() {
  const invalidar = useInvalidarColecoes()
  return useMutation({
    mutationFn: (input: { name: string; notes?: string | null }) => apiJson.post<Collection>('/collections', input),
    onSuccess: invalidar,
  })
}

export function useUpdateCollection() {
  const invalidar = useInvalidarColecoes()
  return useMutation({
    mutationFn: ({ id, patch }: { id: number; patch: { name?: string; notes?: string | null } }) =>
      apiJson.patch<Collection>(`/collections/${id}`, patch),
    onSuccess: invalidar,
  })
}

export function useDeleteCollection() {
  const invalidar = useInvalidarColecoes()
  return useMutation({
    mutationFn: (id: number) => apiJson.del(`/collections/${id}`),
    onSuccess: invalidar,
  })
}

/** Adiciona vários criativos de uma vez (os que já estão na coleção são ignorados pela API). */
export function useAddToCollection() {
  const invalidar = useInvalidarColecoes()
  return useMutation({
    mutationFn: ({ id, creativeIds }: { id: number; creativeIds: number[] }) =>
      apiJson.post<{ added: number }>(`/collections/${id}/items`, { creative_ids: creativeIds }),
    onSuccess: invalidar,
  })
}

export function useRemoveFromCollection() {
  const invalidar = useInvalidarColecoes()
  return useMutation({
    mutationFn: ({ id, creativeId }: { id: number; creativeId: number }) =>
      apiJson.del(`/collections/${id}/items/${creativeId}`),
    onSuccess: invalidar,
  })
}

/** Grava a nota pessoal de um item. Não recarrega tudo: a tela já tem o texto novo. */
export function useSaveItemNote() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, creativeId, note }: { id: number; creativeId: number; note: string }) =>
      api<unknown>(`/collections/${id}/items/${creativeId}`, {
        method: 'PUT',
        body: JSON.stringify({ note }),
      }),
    onSuccess: (_d, { id }) => qc.invalidateQueries({ queryKey: ['collection', String(id)] }),
  })
}

export function useExportCollection() {
  return useMutation({
    mutationFn: (id: number) => apiJson.post<{ paths: string[]; count: number }>(`/collections/${id}/export`),
  })
}
