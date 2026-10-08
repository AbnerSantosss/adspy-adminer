import type { Keyword } from './types'

/** Rendimento em % (qualificados ÷ vistos). Devolve null se ainda não há anúncios vistos. */
export function rendimentoPercentual(
  k: Pick<Keyword, 'ads_seen_total' | 'ads_qualified_total' | 'yield_rate'>,
): number | null {
  if (
    k.ads_seen_total &&
    k.ads_seen_total > 0 &&
    k.ads_qualified_total !== null &&
    k.ads_qualified_total !== undefined
  ) {
    return (k.ads_qualified_total / k.ads_seen_total) * 100
  }
  if (k.yield_rate !== null && k.yield_rate !== undefined) {
    return k.yield_rate <= 1 ? k.yield_rate * 100 : k.yield_rate
  }
  return null
}

/** Abaixo de 10% vermelho, de 10 a 25% amarelo, acima de 25% verde. */
export function corDoRendimento(pct: number): string {
  if (pct < 10) return 'bg-red-500'
  if (pct <= 25) return 'bg-amber-400'
  return 'bg-emerald-500'
}
