import { FilterDisclosure } from '@/components/filters/FilterDisclosure'
import { useEffect, useState } from 'react'
import { MagnifyingGlass, X } from '@phosphor-icons/react'
import { NumberField } from '@/components/filters/FilterBar'
import { MarketSelect } from '@/components/layout/MarketSelect'
import { CategorySelect } from '@/components/opportunity/CategorySelect'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { useMetaOptions } from '@/hooks/useMetaOptions'
import {
  activeProductFilterCount,
  OPORTUNIDADE_MINIMA_OPCOES,
  TEMPERATURA_MINIMA_OPCOES,
  type ProductFilters,
} from '@/lib/products'

interface ProductFilterBarProps {
  filters: ProductFilters
  onChange: (patch: Partial<ProductFilters>) => void
  onClear: () => void
}

function comValorAtual(lista: string[], atual: string): string[] {
  return atual && !lista.some((v) => v.toLowerCase() === atual.toLowerCase()) ? [...lista, atual] : lista
}

function SelecaoSimples({
  rotulo,
  todos,
  valor,
  opcoes,
  onChange,
}: {
  rotulo: string
  todos: string
  valor: string
  opcoes: string[]
  onChange: (v: string) => void
}) {
  const lista = comValorAtual(opcoes, valor)
  return (
    <Select aria-label={rotulo} value={valor} onChange={(e) => onChange(e.target.value)}>
      <option value="">{todos}</option>
      {lista.map((o) => (
        <option key={o} value={o}>
          {o}
        </option>
      ))}
    </Select>
  )
}

interface Topico {
  value: string
  label: string
  group: string
}

/**
 * Seletor de nicho: os nichos da taxonomia agrupados (saúde, beleza, casa, …) e, no fim,
 * os nichos gravados à mão em palavras-chave ou produtos.
 */
function SelecaoDeNicho({
  valor,
  topicos,
  legados,
  onChange,
}: {
  valor: string
  topicos: Topico[]
  legados: string[]
  onChange: (v: string) => void
}) {
  const grupos = new Map<string, Topico[]>()
  for (const t of topicos) {
    const lista = grupos.get(t.group) ?? []
    lista.push(t)
    grupos.set(t.group, lista)
  }
  const conhecido = topicos.some((t) => t.value === valor)
  const outros = comValorAtual(legados, conhecido ? '' : valor)
  return (
    <Select aria-label="Nicho" value={valor} onChange={(e) => onChange(e.target.value)}>
      <option value="">Todos os nichos</option>
      {[...grupos.entries()].map(([grupo, lista]) => (
        <optgroup key={grupo} label={grupo}>
          {lista.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </optgroup>
      ))}
      {outros.length > 0 ? (
        <optgroup label="Gravados à mão">
          {outros.map((o) => (
            <option key={o} value={o}>
              {o}
            </option>
          ))}
        </optgroup>
      ) : null}
    </Select>
  )
}

/** Barra de filtros da tela Quentes: busca, mercado, temperatura, preço, funil e favoritos. */
export function ProductFilterBar({ filters, onChange, onClear }: ProductFilterBarProps) {
  const { data: opcoes } = useMetaOptions()

  const [texto, setTexto] = useState(filters.q)
  const [qAnterior, setQAnterior] = useState(filters.q)
  if (filters.q !== qAnterior) {
    setQAnterior(filters.q)
    setTexto(filters.q)
  }
  useEffect(() => {
    if (texto.trim() === filters.q) return
    const t = window.setTimeout(() => onChange({ q: texto.trim() }), 400)
    return () => window.clearTimeout(t)
  }, [texto, filters.q, onChange])

  const total = activeProductFilterCount(filters)

  return (
    <div className="filter-panel mb-4 flex min-w-0 flex-col gap-3 rounded-lg border bg-card p-4">
      <div className="filter-primary">
        <div className="relative min-w-[14rem] flex-1">
          <MagnifyingGlass weight="duotone" className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') onChange({ q: texto.trim() })
              if (e.key === 'Escape') e.currentTarget.blur()
            }}
            placeholder="Buscar pelo nome ou pelo domínio do produto…"
            aria-label="Buscar produto pelo nome ou domínio"
            className="pl-9"
          />
        </div>
        <MarketSelect />
        <Select
          aria-label="Temperatura mínima"
          value={String(filters.minTemp)}
          onChange={(e) => onChange({ minTemp: Number(e.target.value) })}
        >
          {TEMPERATURA_MINIMA_OPCOES.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
      </div>

      <FilterDisclosure label="Categoria, nota, preço e plataformas" count={total}><div className="flex flex-wrap items-end gap-x-4 gap-y-3">
        <label className="grid gap-1 text-xs font-medium text-muted-foreground">
          Categoria
          <CategorySelect value={filters.category} onChange={(v) => onChange({ category: v })} />
        </label>
        <label className="grid gap-1 text-xs font-medium text-muted-foreground">
          Nota de oportunidade
          <Select
            aria-label="Nota de oportunidade mínima"
            value={String(filters.minOpportunity)}
            onChange={(e) => onChange({ minOpportunity: Number(e.target.value) })}
          >
            {OPORTUNIDADE_MINIMA_OPCOES.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
        </label>
        <NumberField label="Preço em R$ (mínimo)" value={filters.minPriceBrl} onCommit={(v) => onChange({ minPriceBrl: v })} />
        <NumberField label="Preço em R$ (máximo)" value={filters.maxPriceBrl} onCommit={(v) => onChange({ maxPriceBrl: v })} />
        <NumberField label="Preço na moeda da loja (mín.)" value={filters.minPrice} onCommit={(v) => onChange({ minPrice: v })} />
        <NumberField label="Preço na moeda da loja (máx.)" value={filters.maxPrice} onCommit={(v) => onChange({ maxPrice: v })} />
        <label className="grid gap-1 text-xs font-medium text-muted-foreground">
          Checkout
          <SelecaoSimples
            rotulo="Checkout"
            todos="Todos os checkouts"
            valor={filters.checkout}
            opcoes={opcoes?.checkouts ?? []}
            onChange={(v) => onChange({ checkout: v })}
          />
        </label>
        <label className="grid gap-1 text-xs font-medium text-muted-foreground">
          Plataforma de infoproduto
          <SelecaoSimples
            rotulo="Plataforma de infoproduto"
            todos="Todas"
            valor={filters.infoPlatform}
            opcoes={opcoes?.info_platforms ?? []}
            onChange={(v) => onChange({ infoPlatform: v })}
          />
        </label>
        <label className="grid gap-1 text-xs font-medium text-muted-foreground">
          Plataforma de loja
          <SelecaoSimples
            rotulo="Plataforma de loja"
            todos="Todas"
            valor={filters.storePlatform}
            opcoes={opcoes?.store_platforms ?? []}
            onChange={(v) => onChange({ storePlatform: v })}
          />
        </label>
        <label className="grid gap-1 text-xs font-medium text-muted-foreground">
          Player do vídeo de vendas
          <SelecaoSimples
            rotulo="Player do vídeo de vendas"
            todos="Todos"
            valor={filters.vslPlayer}
            opcoes={opcoes?.vsl_players ?? []}
            onChange={(v) => onChange({ vslPlayer: v })}
          />
        </label>
        <label className="grid gap-1 text-xs font-medium text-muted-foreground">
          Nicho
          <SelecaoDeNicho
            valor={filters.niche}
            topicos={opcoes?.niche_topics ?? []}
            legados={opcoes?.niches ?? []}
            onChange={(v) => onChange({ niche: v })}
          />
        </label>
        <label className="flex cursor-pointer items-center gap-2 pb-2 text-sm">
          <Switch
            checked={filters.favorite}
            onCheckedChange={(v) => onChange({ favorite: v })}
            aria-label="Só favoritos"
          />
          Só favoritos
        </label>
        <label
          className="flex cursor-pointer items-center gap-2 pb-2 text-sm"
          title="Esconde infoproduto, serviço local, imóveis, finanças e apostas"
        >
          <Switch
            checked={filters.excludeNoise}
            onCheckedChange={(v) => onChange({ excludeNoise: v })}
            aria-label="Esconder ruído (infoproduto, serviço local, imóveis, finanças e apostas)"
          />
          Esconder ruído
        </label>
        {total > 0 ? (
          <Button variant="ghost" size="sm" className="ml-auto" onClick={onClear}>
            <X weight="bold" />
            Limpar filtros ({total})
          </Button>
        ) : null}
      </div></FilterDisclosure>
    </div>
  )
}
