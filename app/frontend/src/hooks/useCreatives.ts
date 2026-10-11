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
