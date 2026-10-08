import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson, qs } from '@/lib/api'
import type { JobItem, JobList } from '@/lib/types'

/** Tarefas com falha (a aba Saúde consulta de 30 em 30 segundos). */
export function useFailedJobs(queue = '') {
  return useQuery({
    queryKey: ['jobs', 'failed', queue],
    queryFn: () => api<JobList>(`/jobs${qs({ status: 'failed', queue, limit: 50 })}`),
    refetchInterval: 30_000,
    staleTime: 10_000,
    retry: false,
  })
}

function useInvalidarTarefas() {
  const qc = useQueryClient()
  return () => {
    qc.invalidateQueries({ queryKey: ['jobs'] })
    qc.invalidateQueries({ queryKey: ['health'] })
    qc.invalidateQueries({ queryKey: ['today'] })
  }
}

export function useRetryJob() {
  const invalidar = useInvalidarTarefas()
  return useMutation({
    mutationFn: (id: number) => apiJson.post<JobItem>(`/jobs/${id}/retry`),
    onSuccess: invalidar,
  })
}

export function useRetryFailedJobs() {
  const invalidar = useInvalidarTarefas()
  return useMutation({
    mutationFn: (queue?: string) => apiJson.post<{ retried: number }>('/jobs/retry-failed', queue ? { queue } : {}),
    onSuccess: invalidar,
  })
}
