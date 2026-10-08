import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { HealthStatus } from '@/lib/types'

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: () => api<HealthStatus>('/health'),
    refetchInterval: 30_000,
    staleTime: 10_000,
    retry: false,
  })
}
