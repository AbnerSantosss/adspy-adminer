import { useMemo, useState } from 'react'
import { Check, Eye, MagnifyingGlass } from '@phosphor-icons/react'
import { Badge } from '@/components/ui/badge'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { formatDateTime } from '@/lib/format'
import { cn } from '@/lib/utils'
import type { AiModel, AiModels } from '@/lib/types'

/** Quantos modelos a lista mostra de uma vez; o resto aparece refinando a busca. */
const LIMITE = 60

function usd(valor: number): string {
  return new Intl.NumberFormat('pt-BR', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: valor > 0 && valor < 0.01 ? 6 : 2,
  }).format(valor)
}

function preco(m: AiModel): string | null {
  if (m.free) return null // o selo "grátis" já diz
  if (m.price_in_per_m !== null && m.price_out_per_m !== null) {
    return `entrada ${usd(m.price_in_per_m)} · saída ${usd(m.price_out_per_m)}`
  }
  if (m.price_ref_usd !== null) return `ref. ${usd(m.price_ref_usd)}`
  return null
}

interface Props {
  lista: AiModels
  /** Modelo em uso neste fornecedor */
  emUso: string
  ocupado: boolean
  onEscolher: (id: string) => void
}

/**
 * Lista de modelos carregada do fornecedor: busca por nome, filtros "vê imagem" e "grátis" e o
 * preço de cada um. Clicar num modelo passa a usá-lo.
 */
export function AiModelPicker({ lista, emUso, ocupado, onEscolher }: Props) {
  const [busca, setBusca] = useState('')
  const [soVisao, setSoVisao] = useState(false)
  const [soGratis, setSoGratis] = useState(false)

  const temVisao = lista.items.some((m) => m.vision === true)
  const temGratis = lista.items.some((m) => m.free)
  const porToken = lista.items.some((m) => m.price_in_per_m !== null)
  const porReferencia = !porToken && lista.items.some((m) => m.price_ref_usd !== null)

  const filtrados = useMemo(() => {
    const termos = busca.toLowerCase().split(/\s+/).filter(Boolean)
    return lista.items.filter((m) => {
      if (soVisao && m.vision !== true) return false
      if (soGratis && !m.free) return false
      const alvo = `${m.id} ${m.name}`.toLowerCase()
      return termos.every((t) => alvo.includes(t))
    })
  }, [lista.items, busca, soVisao, soGratis])

  // O modelo em uso aparece primeiro, para a pessoa ver o que está valendo sem procurar.
  const visiveis = useMemo(() => {
    const ordenados = [...filtrados].sort((a, b) => Number(b.id === emUso) - Number(a.id === emUso))
    return ordenados.slice(0, LIMITE)
  }, [filtrados, emUso])

  return (
    <div className="grid gap-2 rounded-md border bg-muted/30 p-2">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className="relative min-w-[12rem] flex-1">
          <MagnifyingGlass className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Buscar modelo (ex.: gpt, claude, gemini)"
            aria-label="Buscar modelo na lista"
            autoComplete="off"
            spellCheck={false}
            className="pl-8"
          />
        </div>
        {temVisao ? (
          <label className="flex cursor-pointer items-center gap-2 text-xs">
            <Checkbox checked={soVisao} onChange={(e) => setSoVisao(e.target.checked)} />
            Só os que veem imagem
          </label>
        ) : null}
        {temGratis ? (
          <label className="flex cursor-pointer items-center gap-2 text-xs">
            <Checkbox checked={soGratis} onChange={(e) => setSoGratis(e.target.checked)} />
            Só os grátis
          </label>
        ) : null}
      </div>

      {visiveis.length === 0 ? (
        <p className="px-1 py-3 text-muted-foreground">Nenhum modelo com esse filtro.</p>
      ) : (
        <ul className="grid max-h-72 gap-1 overflow-y-auto pr-1" aria-label="Modelos disponíveis">
          {visiveis.map((m) => {
            const atual = m.id === emUso
            const valor = preco(m)
            return (
              <li key={m.id}>
                <button
                  type="button"
                  disabled={ocupado || atual}
                  aria-pressed={atual}
                  onClick={() => onEscolher(m.id)}
                  title={atual ? 'Modelo em uso' : `Usar ${m.id}`}
                  className={cn(
                    'flex w-full flex-wrap items-center gap-x-3 gap-y-1 rounded-md border bg-background px-2.5 py-2 text-left transition-colors',
                    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                    atual ? 'border-primary' : 'hover:border-primary/50 hover:bg-accent disabled:opacity-60',
                  )}
                >
                  <span className="min-w-0 flex-1">
                    <span className="block break-all font-mono text-xs font-medium">{m.id}</span>
                    {m.name && m.name !== m.id ? (
                      <span className="block truncate text-xs text-muted-foreground">{m.name}</span>
                    ) : null}
                  </span>
                  <span className="flex flex-wrap items-center gap-1.5">
                    {atual ? (
                      <Badge variant="default">
                        <Check weight="bold" className="size-3" />
                        em uso
                      </Badge>
                    ) : null}
                    {m.vision === true ? (
                      <Badge variant="secondary">
                        <Eye weight="duotone" className="size-3" />
                        vê imagem
                      </Badge>
                    ) : null}
                    {m.free ? <Badge variant="success">grátis</Badge> : null}
                    {valor ? <span className="text-xs tabular-nums text-muted-foreground">{valor}</span> : null}
                  </span>
                </button>
              </li>
            )
          })}
        </ul>
      )}

      <p className="px-1 text-xs text-muted-foreground">
        {filtrados.length > LIMITE
          ? `Mostrando ${LIMITE} de ${filtrados.length} modelos. Refine a busca para ver os outros. `
          : `${filtrados.length} de ${lista.items.length} modelos. `}
        {porToken ? 'Preço em dólar por milhão de tokens (um token é mais ou menos um pedaço de palavra). ' : ''}
        {porReferencia
          ? 'O preço é só uma referência publicada pelo fornecedor; o custo real de cada uso aparece no gasto do mês. '
          : ''}
        {lista.fetched_at ? `Lista carregada em ${formatDateTime(lista.fetched_at)}.` : ''}
      </p>
    </div>
  )
}
