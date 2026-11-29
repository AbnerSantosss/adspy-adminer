import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, apiJson } from '@/lib/api'
import type { BackupList, BackupResult, CollectNowResult, DigestTestResult } from '@/lib/types'

export function useResumeCollect() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiJson.post<{ ok: boolean }>('/ops/resume-collect'),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['health'] })
      qc.invalidateQueries({ queryKey: ['today'] })
    },
  })
}

/**
 * Pede uma varredura nova (toda palavra-chave ativa e página acompanhada volta para a fila) e
 * recarrega os dados que já estão no app. Os anúncios novos chegam conforme a coleta anda.
 */
export function useCollectNow() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiJson.post<CollectNowResult>('/ops/collect-now'),
    onSettled: () => qc.invalidateQueries(),
  })
}

export function useDigestTest() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiJson.post<DigestTestResult>('/ops/digest/test'),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['health'] }),
  })
}

export function useBackupNow() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiJson.post<BackupResult>('/ops/backup'),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['health'] })
      qc.invalidateQueries({ queryKey: ['backups'] })
    },
  })
}

export function useBackups() {
  return useQuery({
    queryKey: ['backups'],
    queryFn: () => api<BackupList>('/ops/backups'),
    staleTime: 30_000,
    retry: false,
  })
}

/** Pede para ler de novo as páginas de venda que deram erro. */
export function useRetryLandings() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => apiJson.post<{ failed: number; queued: number }>('/ops/retry-landings'),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['health'] }),
  })
}
