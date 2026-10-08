import { useQuery, type UseQueryOptions } from '@tanstack/react-query'
import { api, ApiError } from '@/lib/api'
import type { Brief } from '@/lib/types'

export interface BriefList {
  items: Brief[]
  total: number
}

/** Roteiros modelados de um criativo (mais recente primeiro). Rota ausente conta como lista vazia. */
export function useBriefs(
  id: string | number | undefined,
  refetchInterval?: UseQueryOptions<BriefList>['refetchInterval'],
) {
  return useQuery({
    queryKey: ['briefs', String(id)],
    queryFn: async (): Promise<BriefList> => {
      try {
        const r = await api<BriefList>(`/creatives/${id}/briefs`)
        const items = [...(r.items ?? [])].sort((a, b) => b.created_at.localeCompare(a.created_at))
        return { items, total: r.total ?? items.length }
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) return { items: [], total: 0 }
        throw err
      }
    },
    enabled: id !== undefined && id !== '',
    staleTime: 30_000,
    retry: false,
    refetchInterval,
  })
}
