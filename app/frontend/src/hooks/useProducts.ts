import { keepPreviousData, useQuery, type UseQueryOptions } from '@tanstack/react-query'
import { api, qs } from '@/lib/api'
import { productFiltersToApiParams, type ProductFilters } from '@/lib/products'
import type { Paginated, ProductCard, ProductDetail } from '@/lib/types'

export function useProducts(filters: ProductFilters, mercado: string[] = []) {
  const params = productFiltersToApiParams(filters, mercado)
  return useQuery({
    queryKey: ['products', params],
    queryFn: () => api<Paginated<ProductCard>>(`/products${qs(params)}`),
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useProduct(
  id: string | number | undefined,
  refetchInterval?: UseQueryOptions<ProductDetail>['refetchInterval'],
) {
  return useQuery({
    queryKey: ['product', String(id)],
    queryFn: () => api<ProductDetail>(`/products/${id}`),
    enabled: id !== undefined && id !== '',
    staleTime: 30_000,
    retry: false,
    refetchInterval,
  })
}
