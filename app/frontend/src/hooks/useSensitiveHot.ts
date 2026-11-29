import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { getHotOffers, getHotOverview, type ParamsHotOffers } from '@/lib/sensitiveHot'

/**
 * "Escalando agora" (plano v7): resumo do país (seletor e nichos quentes) e a lista de ofertas.
 * Sempre um país por vez. Ver [[plano-v7-escalando-e-digitais]].
 */

const BASE = ['sensitive', 'hot'] as const

/** Países do seletor e nichos mais quentes do país escolhido. */
export function useHotOverview(country: string, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'overview', country],
    queryFn: () => getHotOverview(country),
    enabled: enabled && !!country,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

/** Ofertas para modelar e vender rápido no país escolhido. Mantém a página anterior ao filtrar. */
export function useHotOffers(params: ParamsHotOffers, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'offers', params],
    queryFn: () => getHotOffers(params),
    enabled: enabled && !!params.country,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}
