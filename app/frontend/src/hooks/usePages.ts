import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson, qs } from '@/lib/api'
import type { JobQueued, Paginated, PageDetail, PageListItem, PagePatch, Tracking } from '@/lib/types'

export interface PagesFilters {
  tracking: Tracking | ''
  q: string
  page: number
  pageSize?: number
}

export function usePages({ tracking, q, page, pageSize = 30 }: PagesFilters) {
  return useQuery({
    queryKey: ['pages', { tracking, q, page, pageSize }],
    queryFn: () =>
      api<Paginated<PageListItem>>(`/pages${qs({ tracking, q, page, page_size: pageSize })}`),
    staleTime: 30_000,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function usePage(id: string | number | undefined | null) {
  return useQuery({
    queryKey: ['page', String(id)],
    queryFn: () => api<PageDetail>(`/pages/${id}`),
    enabled: id !== undefined && id !== null && id !== '',
    staleTime: 30_000,
    retry: false,
  })
}

export function useUpdatePage() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, patch }: { id: number; patch: PagePatch }) =>
      apiJson.patch<PageListItem>(`/pages/${id}`, patch),
    onSuccess: (_dados, { id }) => {
      qc.invalidateQueries({ queryKey: ['pages'] })
      qc.invalidateQueries({ queryKey: ['page', String(id)] })
      qc.invalidateQueries({ queryKey: ['competitors'] })
    },
  })
}

export function useCollectPage() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => apiJson.post<JobQueued>(`/pages/${id}/collect`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['runs'] })
    },
  })
}
