import { useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Select } from '@/components/ui/select'
import { chaveDoMercado as chave, useGruposDeMercado } from '@/hooks/useMercado'
import { formatNumber } from '@/lib/format'
import { gravarMercado, lerMercado, mesmoMercado, normalizarPaises, useMarket } from '@/lib/market'
import { cn } from '@/lib/utils'

/**
 * Seletor "Mercado" (plano v3, A-05). Um só para o app inteiro: fica no topo e na barra de filtros.
 * Guarda a escolha no navegador e acompanha o `country` da URL (links e receitas).
 */
export function MarketSelect({ className, sincronizarUrl = false }: { className?: string; sincronizarUrl?: boolean }) {
  const mercado = useMarket()
  const grupos = useGruposDeMercado()
  const [searchParams, setSearchParams] = useSearchParams()

  // Link ou receita com `country` na URL manda no mercado guardado.
  useEffect(() => {
    if (!sincronizarUrl || !searchParams.has('country')) return
    const daUrl = normalizarPaises(searchParams.getAll('country'))
    if (!mesmoMercado(daUrl, lerMercado())) gravarMercado(daUrl)
  }, [sincronizarUrl, searchParams])

  const atual = chave(mercado)
  const conhecidos = new Set<string>([''])
  for (const g of grupos) {
    if (g.paises.length > 1) conhecidos.add(chave(g.paises.map((p) => p.code)))
    for (const p of g.paises) conhecidos.add(p.code)
  }

  function escolher(valor: string) {
    const paises = valor ? valor.split(',') : []
    gravarMercado(paises)
    if (searchParams.has('country')) {
      setSearchParams(
        (antes) => {
          const sp = new URLSearchParams(antes)
          sp.delete('country')
          sp.delete('page')
          for (const c of paises) sp.append('country', c)
          return sp
        },
        { replace: true },
      )
    }
  }

  return (
    <Select
      aria-label="Mercado"
      title="Mercado: vale para Criativos, Quentes, Lojas e Hoje"
      className={cn('max-w-[15rem]', className)}
      value={atual}
      onChange={(e) => escolher(e.target.value)}
    >
      <option value="">Todos os mercados</option>
      {!conhecidos.has(atual) ? <option value={atual}>Vários: {mercado.join(', ')}</option> : null}
      {grupos.map((g) =>
        g.paises.length === 1 ? (
          <option key={g.group} value={g.paises[0].code}>
            {rotulo(g.paises[0])}
          </option>
        ) : (
          <optgroup key={g.group} label={g.label}>
            <option value={chave(g.paises.map((p) => p.code))}>
              {g.label}: todos os países
            </option>
            {g.paises.map((p) => (
              <option key={p.code} value={p.code}>
                {rotulo(p)}
              </option>
            ))}
          </optgroup>
        ),
      )}
    </Select>
  )
}

function rotulo(p: { code: string; name: string; ativos: number | null }): string {
  const base = `${p.code.toUpperCase()} ${p.name}`
  return p.ativos === null ? base : `${base} (${formatNumber(p.ativos)})`
}
