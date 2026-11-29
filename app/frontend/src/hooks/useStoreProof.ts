import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { StoreProof } from '@/lib/types'

/** Endereço exato da loja (sem `www.`), tirado da página de venda; reserva: o domínio do produto. */
export function hostDaLoja(url: string | null | undefined, reserva: string | null | undefined): string | null {
  if (url) {
    try {
      return new URL(url).hostname.toLowerCase().replace(/^www\./, '')
    } catch {
      // URL inválida: usa a reserva
    }
  }
  return reserva ? reserva.toLowerCase().replace(/^www\./, '') : null
}

/** Prova de loja: posição na lista Tranco e mudanças do catálogo Shopify nos últimos 30 dias. */
export function useStoreProof(host: string | null) {
  return useQuery({
    queryKey: ['store-proof', host],
    queryFn: () => api<StoreProof>(`/store-proof/${encodeURIComponent(host as string)}`),
    enabled: !!host,
    staleTime: 5 * 60_000,
    retry: false,
  })
}
