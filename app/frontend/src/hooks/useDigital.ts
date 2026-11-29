import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  getDigitalFacets,
  getDigitalOffers,
  getDigitalStatus,
  postDigitalBackfill,
  type DigitalOffersParams,
} from '@/lib/digital'

/**
 * Produtos digitais (plano v7): lista de ofertas, contagens dos filtros, andamento da
 * classificação e o botão "Classificar agora". País é filtro: tudo vem de um país só.
 * Ver [[plano-v7-escalando-e-digitais]].
 */

const BASE = ['digital'] as const

/** Ofertas do país escolhido. Mantém a página anterior enquanto um filtro muda. */
export function useDigitalOffers(params: DigitalOffersParams, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'offers', params],
    queryFn: () => getDigitalOffers(params),
    enabled,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

/** Contagens dos filtros (países, origem, formato, nicho, plataforma) dentro do país. */
export function useDigitalFacets(country: string, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'facets', country],
    queryFn: () => getDigitalFacets(country),
    enabled,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

/** Andamento da classificação. Enquanto roda, pergunta de novo a cada 5 segundos. */
export function useDigitalStatus() {
  return useQuery({
    queryKey: [...BASE, 'status'],
    queryFn: getDigitalStatus,
    staleTime: 15_000,
    retry: false,
    refetchInterval: (q) => (q.state.data?.running ? 5_000 : false),
  })
}

/** "Classificar agora": põe a tarefa na fila e atualiza o andamento e as listas. */
export function useDigitalBackfill() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (full: boolean = false) => postDigitalBackfill(full),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: [...BASE, 'status'] })
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: [...BASE, 'offers'] })
      void qc.invalidateQueries({ queryKey: [...BASE, 'facets'] })
    },
  })
}
