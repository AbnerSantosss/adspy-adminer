import type { CreativeListItem } from '@/lib/types'

export function plural(n: number, um: string, varios: string) {
  return `${n} ${n === 1 ? um : varios}`
}

/** Crescimento medido entre duas coletas. null = ainda não há duas fotos para comparar. */
export function textoDeCrescimento(
  c: Pick<CreativeListItem, 'growth_7d_pct' | 'growth_72h_delta'>,
): string | null {
  if (typeof c.growth_7d_pct === 'number' && c.growth_7d_pct > 0)
    return `+${Math.round(c.growth_7d_pct)}% de variações em 7 dias`
  if (typeof c.growth_72h_delta === 'number' && c.growth_72h_delta > 0)
    return `+${plural(c.growth_72h_delta, 'variação', 'variações')} em 72 horas`
  return null
}
