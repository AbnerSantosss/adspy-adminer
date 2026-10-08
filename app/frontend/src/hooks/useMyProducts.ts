import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson } from '@/lib/api'
import type { MyProduct, MyProductInput } from '@/lib/types'

export function useMyProducts() {
  return useQuery({
    queryKey: ['my-products'],
    queryFn: async () => {
      const r = await api<{ items: MyProduct[] } | MyProduct[]>('/my-products')
      return Array.isArray(r) ? r : (r.items ?? [])
    },
    staleTime: 30_000,
    retry: false,
  })
}

function useInvalidar() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: ['my-products'] })
}

export function useCreateMyProduct() {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: (input: MyProductInput) => apiJson.post<MyProduct>('/my-products', input),
    onSuccess: invalidar,
  })
}

export function useUpdateMyProduct() {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: ({ id, patch }: { id: number; patch: Partial<MyProductInput> }) =>
      apiJson.patch<MyProduct>(`/my-products/${id}`, patch),
    onSuccess: invalidar,
  })
}

export function useDeleteMyProduct() {
  const invalidar = useInvalidar()
  return useMutation({
    mutationFn: (id: number) => apiJson.del(`/my-products/${id}`),
    onSuccess: invalidar,
  })
}
