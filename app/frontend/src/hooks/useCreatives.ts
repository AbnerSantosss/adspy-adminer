import { keepPreviousData, useMutation, useQuery, useQueryClient, type UseQueryOptions } from '@tanstack/react-query'
import { api, apiJson, qs } from '@/lib/api'
import { filtersToApiParams, filtersToCountParams, type CreativeFilters } from '@/lib/filters'
import type { CreativeDetail, CreativeListItem, Paginated, TabCounts } from '@/lib/types'

export function useCreatives(filters: CreativeFilters) {
  const params = filtersToApiParams(filters)
  return useQuery({
    queryKey: ['creatives', params],
    queryFn: () => api<Paginated<CreativeListItem>>(`/creatives${qs(params)}`),
    staleTime: 60_000,
    placeholderData: keepPreviousData,
  })
}

/** Quantos criativos cada aba rápida tem, com os filtros da linha 1 aplicados. */
export function useCreativeCounts(filters: CreativeFilters) {
  const params = filtersToCountParams(filters)
  return useQuery({
    queryKey: ['creatives', 'counts', params],
    queryFn: async () => (await api<{ counts: TabCounts }>(`/creatives/counts${qs(params)}`)).counts,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useCreative(
  id: string | number | undefined,
  enabled = true,
  refetchInterval?: UseQueryOptions<CreativeDetail>['refetchInterval'],
) {
  return useQuery({
    queryKey: ['creative', String(id)],
    queryFn: () => api<CreativeDetail>(`/creatives/${id}`),
    enabled: enabled && id !== undefined && id !== '',
    staleTime: 30_000,
    refetchInterval,
  })
}

export interface CreativePatch {
  favorite?: boolean
  not_champion?: boolean
}

/** Favoritar e "não é campeão". Atualiza as listas na hora e desfaz se a API recusar. */
export function useUpdateCreative() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, patch }: { id: number; patch: CreativePatch }) =>
      apiJson.patch<Partial<CreativeListItem>>(`/creatives/${id}`, patch),
    onMutate: async ({ id, patch }) => {
      await qc.cancelQueries({ queryKey: ['creatives'] })
      const anteriores = qc.getQueriesData<Paginated<CreativeListItem>>({ queryKey: ['creatives'] })
      // `['creatives', 'counts', ...]` também casa com a chave e não tem `items`: só mexe em quem é lista.
      qc.setQueriesData<Paginated<CreativeListItem>>({ queryKey: ['creatives'] }, (atual) =>
        Array.isArray(atual?.items)
          ? { ...atual, items: atual.items.map((c) => (c.id === id ? { ...c, ...patch } : c)) }
          : atual,
      )
      const detalhe = qc.getQueryData<CreativeDetail>(['creative', String(id)])
      if (detalhe) {
        qc.setQueryData<CreativeDetail>(['creative', String(id)], {
          ...detalhe,
          creative: { ...detalhe.creative, ...patch },
        })
      }
      return { anteriores, detalhe }
    },
    onError: (_erro, { id }, ctx) => {
      ctx?.anteriores.forEach(([chave, dados]) => qc.setQueryData(chave, dados))
      if (ctx?.detalhe) qc.setQueryData(['creative', String(id)], ctx.detalhe)
    },
    onSettled: (_dados, _erro, { id }) => {
      qc.invalidateQueries({ queryKey: ['creatives'] })
      qc.invalidateQueries({ queryKey: ['creative', String(id)] })
    },
  })
}

/**
 * Todos os criativos de uma página anunciante (ativos e pausados, qualificados ou não),
 * para a coluna "Criativos deste concorrente" do dossiê. Até 100, por nota.
 */
export function usePageCreatives(pageId: number | null | undefined) {
  return useQuery({
    queryKey: ['creatives', 'da-pagina', pageId],
    queryFn: () =>
      api<Paginated<CreativeListItem>>(
        `/creatives${qs({ page_id: pageId ?? null, status: 'all', include_unqualified: true, sort: 'score', page_size: 100 })}`,
      ),
    enabled: pageId !== null && pageId !== undefined,
    staleTime: 60_000,
  })
}

/**
 * Recortes do painel "Mais deste anunciante". `growing` = ativos com variações crescendo entre duas
 * coletas (o mesmo critério do filtro "crescendo" da biblioteca).
 */
export type AdvertiserView = 'all' | 'active' | 'growing' | 'inactive'
/** Ordens do painel "Mais deste anunciante" (as mesmas chaves da rota `/creatives`). */
export type AdvertiserSort = 'score' | 'growth' | 'newest' | 'days'

/** Quantos anúncios o painel "Mais deste anunciante" pede por vez. */
export const ADVERTISER_PAGE_SIZE = 24

function filtrosDoRecorte(pageId: number | null, view: AdvertiserView) {
  return {
    page_id: pageId,
    status: view === 'growing' ? 'active' : view,
    growing: view === 'growing' ? true : null,
    // Entram também os anúncios que a regra de qualidade deixou de fora: aqui é o retrato do anunciante.
    include_unqualified: true,
  }
}

/**
 * Uma página dos anúncios de um anunciante, para o painel "Mais deste anunciante". Diferente de
 * `usePageCreatives`, não para nos 100 primeiros: pagina até o fim e deixa escolher a ordem.
 */
export function useAdvertiserCreatives(
  pageId: number | null,
  { view, sort, page }: { view: AdvertiserView; sort: AdvertiserSort; page: number },
) {
  return useQuery({
    queryKey: ['creatives', 'do-anunciante', pageId, view, sort, page],
    queryFn: () =>
      api<Paginated<CreativeListItem>>(
        `/creatives${qs({ ...filtrosDoRecorte(pageId, view), sort, page, page_size: ADVERTISER_PAGE_SIZE })}`,
      ),
    enabled: pageId !== null,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
  })
}

/** Quantos anúncios o anunciante tem num recorte (pede um item só; o que interessa é o total). */
export function useAdvertiserTotal(pageId: number | null, view: AdvertiserView) {
  return useQuery({
    queryKey: ['creatives', 'do-anunciante-total', pageId, view],
    queryFn: async () =>
      (
        await api<Paginated<CreativeListItem>>(
          `/creatives${qs({ ...filtrosDoRecorte(pageId, view), page_size: 1 })}`,
        )
      ).total,
    enabled: pageId !== null,
    staleTime: 60_000,
  })
}
