import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { emAndamento } from '@/hooks/useAiTasks'
import {
  getCompliantScript,
  getSensitiveAdvertisers,
  getSensitiveAngles,
  getSensitiveCoverage,
  getSensitiveCreatives,
  getSensitiveFacets,
  getSensitiveGaps,
  getSensitiveOffers,
  postSensitiveFeedback,
  runCompliantScript,
} from '@/lib/api'
import type {
  CreativeDetail,
  Paginated,
  SensitiveCreativeItem,
  SensitiveFeedbackIn,
  SensitiveGapStatus,
} from '@/lib/types'

/**
 * Nichos sensíveis (plano v5): listas da tela `/sensiveis`, contagens dos filtros, correção do
 * usuário e o roteiro em conformidade. Ver [[plano-v5-nichos-sensiveis]] e [[contrato-api]].
 */

type Params = Record<string, string | number | boolean | undefined | (string | number)[]>

const BASE = ['sensitive'] as const

/** Criativos sensíveis. Mantém a página anterior enquanto um filtro muda. */
export function useSensitiveCreatives(params: Params, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'creatives', params],
    queryFn: () => getSensitiveCreatives(params),
    enabled,
    staleTime: 30_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

/** Contagens dos filtros (abas, mercado, chips e interruptores). */
export function useSensitiveFacets(params: Params, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'facets', params],
    queryFn: () => getSensitiveFacets(params),
    enabled,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useSensitiveOffers(params: Params, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'offers', params],
    queryFn: () => getSensitiveOffers(params),
    enabled,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useSensitiveAdvertisers(params: Params, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'advertisers', params],
    queryFn: () => getSensitiveAdvertisers(params),
    enabled,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useSensitiveAngles(params: Params, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'angles', params],
    queryFn: () => getSensitiveAngles(params),
    enabled,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useSensitiveGaps(
  params: { status?: SensitiveGapStatus[]; niche?: string; limit?: number; examples?: number },
  enabled = true,
) {
  return useQuery({
    queryKey: [...BASE, 'gaps', params],
    queryFn: () => getSensitiveGaps(params),
    enabled,
    staleTime: 5 * 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useSensitiveCoverage(hours: number, enabled = true) {
  return useQuery({
    queryKey: [...BASE, 'coverage', hours],
    queryFn: () => getSensitiveCoverage(hours),
    enabled,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

type Lista = Paginated<SensitiveCreativeItem>

/** Troca um item em todas as listas de criativos sensíveis guardadas. */
function trocarNasListas(
  qc: ReturnType<typeof useQueryClient>,
  id: number,
  mudar: (item: SensitiveCreativeItem) => SensitiveCreativeItem,
) {
  qc.setQueriesData<Lista>({ queryKey: [...BASE, 'creatives'] }, (atual) =>
    atual ? { ...atual, items: atual.items.map((it) => (it.id === id ? mudar(it) : it)) } : atual,
  )
}

/**
 * Correção do usuário ("Certo", "Nicho errado", "Não é sensível"). O cartão muda na hora; se a API
 * recusar, volta como estava. Na volta, o cartão é trocado pelo que a API devolveu.
 */
export function useSensitiveFeedback() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: SensitiveFeedbackIn }) => postSensitiveFeedback(id, body),
    onMutate: async ({ id, body }) => {
      await qc.cancelQueries({ queryKey: [...BASE, 'creatives'] })
      const anteriores = qc.getQueriesData<Lista>({ queryKey: [...BASE, 'creatives'] })
      trocarNasListas(qc, id, (it) => ({
        ...it,
        sensitive: {
          ...it.sensitive,
          user_verdict: body.verdict,
          method: 'manual',
          status: body.verdict === 'nao_sensivel' ? 'fora' : it.sensitive.status,
          primary_niche: body.verdict === 'nicho_errado' && body.niche ? body.niche : it.sensitive.primary_niche,
          primary_subniche:
            body.verdict === 'nicho_errado' && body.niche ? (body.subniche ?? null) : it.sensitive.primary_subniche,
        },
      }))
      return { anteriores }
    },
    onError: (_erro, _vars, ctx) => {
      for (const [chave, dados] of ctx?.anteriores ?? []) qc.setQueryData(chave, dados)
    },
    onSuccess: (cartao, { id }) => {
      if (cartao && typeof cartao === 'object' && 'sensitive' in cartao) {
        trocarNasListas(qc, id, (it) => ({ ...it, ...cartao }))
        qc.setQueryData<CreativeDetail>(['creative', String(id)], (atual) =>
          atual ? { ...atual, sensitive: cartao.sensitive } : atual,
        )
      }
    },
    onSettled: (_d, _e, { id }) => {
      // As listas ficam como estão (o cartão não some debaixo do dedo); só as contagens recarregam.
      qc.invalidateQueries({ queryKey: [...BASE, 'creatives'], refetchType: 'none' })
      qc.invalidateQueries({ queryKey: [...BASE, 'facets'] })
      qc.invalidateQueries({ queryKey: ['creative', String(id)] })
    },
  })
}

/** Intervalo da consulta do roteiro enquanto o pedido está na fila ou rodando. */
const ESPERA_MS = 3_000

/** Último roteiro em conformidade do criativo (consulta a cada 3 s enquanto estiver sendo escrito). */
export function useCompliantScript(creativeId: number | null | undefined, enabled = true) {
  return useQuery({
    queryKey: ['compliant-script', creativeId ?? 0],
    queryFn: () => getCompliantScript(creativeId as number),
    enabled: enabled && typeof creativeId === 'number' && creativeId > 0,
    staleTime: 10_000,
    retry: false,
    refetchInterval: (query) => (emAndamento(query.state.data, 'compliant_script') ? ESPERA_MS : false),
  })
}

/** Pede (ou refaz, com `force`) o roteiro em conformidade. */
export function useRunCompliantScript(creativeId: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ force = false }: { force?: boolean } = {}) => runCompliantScript(creativeId, force),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['compliant-script', creativeId] })
      qc.invalidateQueries({ queryKey: ['ai-results', 'creative', creativeId] })
      qc.invalidateQueries({ queryKey: ['health'] })
    },
  })
}
