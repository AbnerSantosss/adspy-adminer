import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson } from '@/lib/api'
import type { Signature, SignatureInput, SignatureListData } from '@/lib/types'

export function useSignatures() {
  return useQuery({
    queryKey: ['signatures'],
    queryFn: async () => {
      const r = await api<SignatureListData>('/signatures')
      return { ...r, items: r.items ?? [] }
    },
    staleTime: 30_000,
    retry: false,
  })
}

export function useSaveSignature() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, dados }: { id?: number; dados: Partial<SignatureInput> }) =>
      id === undefined
        ? apiJson.post<Signature>('/signatures', dados)
        : apiJson.patch<Signature>(`/signatures/${id}`, dados),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['signatures'] }),
  })
}

export function useDeleteSignature() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => apiJson.del(`/signatures/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['signatures'] }),
  })
}
