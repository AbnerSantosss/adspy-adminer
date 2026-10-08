import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { MetaOptions } from '@/lib/types'

export const OPCOES_VAZIAS: MetaOptions = {
  countries: [],
  formats: [],
  badges: [],
  checkouts: [],
  info_platforms: [],
  store_platforms: [],
  vsl_players: [],
  niches: [],
  ctas: [],
}

export function useMetaOptions() {
  return useQuery({
    queryKey: ['meta-options'],
    queryFn: async () => ({ ...OPCOES_VAZIAS, ...(await api<Partial<MetaOptions>>('/meta/options')) }),
    staleTime: 5 * 60_000,
    retry: false,
  })
}
