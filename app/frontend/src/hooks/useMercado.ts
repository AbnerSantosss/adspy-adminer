import { useMemo } from 'react'
import { useMetaOptions } from '@/hooks/useMetaOptions'
import { countryName } from '@/lib/format'
import { MERCADOS_PADRAO } from '@/lib/market'

export interface GrupoDeMercado {
  group: string
  label: string
  paises: { code: string; name: string; ativos: number | null }[]
}

/** Chave estável de um conjunto de países, sem depender da ordem. */
export const chaveDoMercado = (paises: string[]) => [...paises].sort().join(',')

/** Mercados em grupos, com quantos criativos ativos cada país tem agora (quando a API informa). */
export function useGruposDeMercado(): GrupoDeMercado[] {
  const { data } = useMetaOptions()
  return useMemo(() => {
    const mercados = data?.markets ?? []
    if (mercados.length === 0) {
      return MERCADOS_PADRAO.map((g) => ({
        group: g.group,
        label: g.label,
        paises: g.countries.map((c) => ({ code: c, name: countryName(c), ativos: null })),
      }))
    }
    const grupos: GrupoDeMercado[] = []
    for (const m of mercados) {
      let g = grupos.find((x) => x.group === m.group)
      if (!g) {
        g = { group: m.group, label: m.group_label, paises: [] }
        grupos.push(g)
      }
      g.paises.push({ code: m.code, name: m.name, ativos: m.active_creatives })
    }
    return grupos
  }, [data])
}

/** Nome curto do mercado escolhido: "Estados Unidos", "América Latina", "MX, CO". */
export function useNomeDoMercado(paises: string[]): string {
  const grupos = useGruposDeMercado()
  if (paises.length === 0) return 'Todos os mercados'
  if (paises.length === 1) return countryName(paises[0])
  const grupo = grupos.find((g) => chaveDoMercado(g.paises.map((p) => p.code)) === chaveDoMercado(paises))
  return grupo ? grupo.label : paises.join(', ')
}
