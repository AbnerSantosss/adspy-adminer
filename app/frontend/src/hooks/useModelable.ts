import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api, qs } from '@/lib/api'
import type { ModelableList, ModelableSortKey, ModelableVerdictFilter } from '@/lib/types'

export const MODELABLE_PAGE_SIZE = 24

export interface ModelableParams {
  /** Países do mercado escolhido; vazio = todos. */
  country?: string[]
  offerType?: string
  format?: string
  q?: string
  minDays?: number
  minScore?: number
  /** Só o que a coleta viu nos últimos N dias (padrão 7); 0 = inclui os não confirmados. */
  seenDays?: number
  ready?: boolean
  /** Vazio = esconde os "não modelar". */
  verdict?: ModelableVerdictFilter
  sort?: ModelableSortKey
  page?: number
}

/** Criativos com alta chance de modelar e vender (`GET /modelable`). */
export function useModelable(p: ModelableParams) {
  const params = {
    country: p.country?.length ? p.country : undefined,
    offer_type: p.offerType || undefined,
    format: p.format || undefined,
    q: p.q || undefined,
    min_days: p.minDays || undefined,
    min_score: p.minScore || undefined,
    seen_days: p.seenDays ?? 7,
    ready: p.ready ? 'true' : undefined,
    verdict: p.verdict || undefined,
    sort: p.sort ?? 'modeling',
    page: p.page ?? 1,
    page_size: MODELABLE_PAGE_SIZE,
  }
  return useQuery({
    queryKey: ['modelable', params],
    queryFn: () => api<ModelableList>(`/modelable${qs(params)}`),
    staleTime: 60_000,
    placeholderData: keepPreviousData,
  })
}
