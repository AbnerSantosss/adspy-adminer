import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson, qs } from '@/lib/api'
import type { Paginated, StoreFollowResult, StoreItem, StoreSortKey } from '@/lib/types'

export interface StoreFilters {
  q: string
  country: string[]
  pageCategory: string
  minActiveCreatives: number
  sort: StoreSortKey
  page: number
}

export const STORE_PAGE_SIZE = 40

/** Lojas vencedoras: ranking das páginas anunciantes (plano v3, D-06). */
export function useStores(f: StoreFilters) {
  const params = {
    q: f.q,
    country: f.country,
    page_category: f.pageCategory,
    min_active_creatives: f.minActiveCreatives,
    sort: f.sort,
    page: f.page,
    page_size: STORE_PAGE_SIZE,
  }
  return useQuery({
    queryKey: ['stores', params],
    queryFn: () => api<Paginated<StoreItem>>(`/stores${qs(params)}`),
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

/** Passa a acompanhar a página como concorrente. */
export function useFollowStore() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => apiJson.post<StoreFollowResult>(`/stores/${id}/follow`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['stores'] })
      qc.invalidateQueries({ queryKey: ['competitors'] })
    },
  })
}
