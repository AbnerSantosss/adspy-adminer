import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createCampaignResult,
  deleteCampaignResult,
  getOpportunity,
  getPricing,
  getRecommended,
  listCampaignResults,
  putPricing,
  simulatePricing,
  updateCampaignResult,
  type RecommendedParams,
} from '@/lib/api'
import type { CampaignResultIn, CampaignResultPatch, PricingIn, SimulateIn } from '@/lib/types'

/**
 * Inteligência de oportunidades (plano v4, T4): recomendados, nota e veredito do produto,
 * precificação e resultados reais de campanha. Ver [[plano-v4-inteligencia-de-oportunidades]].
 */

const valido = (id: number | null | undefined): id is number => typeof id === 'number' && id > 0

/** Lista de `/products/recommended`. Mantém a página anterior enquanto um filtro muda. */
export function useRecommended(params: RecommendedParams) {
  return useQuery({
    queryKey: ['recommended', params],
    queryFn: () => getRecommended(params),
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

/** Nota de oportunidade, fatores, veredito de regra e resumos do produto. */
export function useOpportunity(productId: number | null | undefined) {
  return useQuery({
    queryKey: ['opportunity', productId ?? 0],
    queryFn: () => getOpportunity(productId as number),
    enabled: valido(productId),
    staleTime: 30_000,
    retry: false,
  })
}

/** Conta de precificação de agora (custos informados + padrões em vigor). */
export function usePricing(productId: number | null | undefined) {
  return useQuery({
    queryKey: ['pricing', productId ?? 0],
    queryFn: () => getPricing(productId as number),
    enabled: valido(productId),
    staleTime: 30_000,
    retry: false,
  })
}

/** Grava os custos informados (`{}` volta ao padrão). A nota é recalculada na hora. */
export function useSavePricing(productId: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: PricingIn) => putPricing(productId, body),
    onSuccess: (out) => {
      qc.setQueryData(['pricing', productId], out)
      qc.invalidateQueries({ queryKey: ['opportunity', productId] })
      qc.invalidateQueries({ queryKey: ['recommended'] })
      qc.invalidateQueries({ queryKey: ['products'] })
      qc.invalidateQueries({ queryKey: ['product', String(productId)] })
    },
  })
}

/** Conta avulsa, sem gravar nada. */
export function useSimulatePricing() {
  return useMutation({ mutationFn: (body: SimulateIn) => simulatePricing(body) })
}

/** Resultados reais de campanha de um produto (ou de todos, sem `productId`). */
export function useCampaignResults(productId?: number | null) {
  const params = valido(productId) ? { product_id: productId, page_size: 50 } : { page_size: 50 }
  return useQuery({
    queryKey: ['campaign-results', productId ?? 'todos'],
    queryFn: () => listCampaignResults(params),
    staleTime: 30_000,
    retry: false,
  })
}

function useInvalidarCampanhas() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: ['campaign-results'] })
}

export function useCreateCampaignResult() {
  const invalidar = useInvalidarCampanhas()
  return useMutation({
    mutationFn: (body: CampaignResultIn) => createCampaignResult(body),
    onSuccess: invalidar,
  })
}

export function useUpdateCampaignResult() {
  const invalidar = useInvalidarCampanhas()
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: CampaignResultPatch }) =>
      updateCampaignResult(id, body),
    onSuccess: invalidar,
  })
}

export function useDeleteCampaignResult() {
  const invalidar = useInvalidarCampanhas()
  return useMutation({
    mutationFn: (id: number) => deleteCampaignResult(id),
    onSuccess: invalidar,
  })
}
