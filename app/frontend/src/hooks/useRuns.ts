import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api, qs } from '@/lib/api'
import type { CollectRun, MarketUsageList, Paginated } from '@/lib/types'

export function useRuns(page = 1, pageSize = 30, autoRefresh = true) {
  return useQuery({
    queryKey: ['runs', page, pageSize],
    queryFn: () => api<Paginated<CollectRun>>(`/runs${qs({ page, page_size: pageSize })}`),
    staleTime: 5_000,
    refetchInterval: autoRefresh ? 10_000 : false,
    placeholderData: keepPreviousData,
  })
}

/** Quanto do orçamento de coleta de hoje cada grupo de mercado já usou. */
export function useRunMarkets() {
  return useQuery({
    queryKey: ['runs', 'markets'],
    queryFn: () => api<MarketUsageList>('/runs/markets'),
    staleTime: 10_000,
    refetchInterval: 30_000,
    retry: false,
  })
}
