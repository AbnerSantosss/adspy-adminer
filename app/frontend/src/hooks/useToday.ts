import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api, qs } from '@/lib/api'
import type { TodayData } from '@/lib/types'

/** Filtros da tela Hoje (os mesmos nomes da grade de criativos). Vazio = sem filtro. */
export interface TodayFilters {
  adult_niche: string
  health_niche: string
  offer_type: string
  format: string
  language: string
}

export const TODAY_FILTER_KEYS = ['adult_niche', 'health_niche', 'offer_type', 'format', 'language'] as const

/** Painel Hoje. `country` é o mercado escolhido no topo (vazio = todos). */
export function useToday(country: string[] = [], filtros?: TodayFilters) {
  return useQuery({
    queryKey: ['today', country, filtros ?? null],
    queryFn: () => api<TodayData>(`/today${qs({ country, ...filtros })}`),
    refetchInterval: 60_000,
    staleTime: 30_000,
    retry: false,
    placeholderData: keepPreviousData,
  })
}