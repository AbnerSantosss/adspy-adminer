import { useCallback, useMemo, useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { FunnelX, Stack } from '@phosphor-icons/react'
import { BatchBar } from '@/components/creative/BatchBar'
import { CreativeCard, CreativeCardSkeletonGrid } from '@/components/creative/CreativeCard'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Pagination } from '@/components/common/Pagination'
import { FilterPending } from '@/components/feedback/FilterPending'
import { FilterBar } from '@/components/filters/FilterBar'
import { RecipesMenu } from '@/components/filters/RecipesMenu'
import { useNomeDoMercado } from '@/hooks/useMercado'
import { PageHeader } from '@/components/layout/PageHeader'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Select } from '@/components/ui/select'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useCreativeCounts, useCreatives } from '@/hooks/useCreatives'
import { useScrollFade } from '@/hooks/useScrollFade'
import {
  abaRapidaAtual,
  activeFilterCount,
  DEFAULT_FILTERS,
  filtersToSearchParams,
  PAGE_SIZE,
  parseFilters,
  patchDaAba,
  SORT_OPTIONS,
  type CreativeFilters,
} from '@/lib/filters'
import { formatNumber } from '@/lib/format'
import { lerMercado, useMarket } from '@/lib/market'
import { ABAS_RAPIDAS, type AbaRapida } from '@/lib/selos'
import type { SortKey } from '@/lib/types'
import { cn } from '@/lib/utils'
import { AnimatePresence, SkeletonSwap, Stagger } from '@/lib/motion'
import { SkeletonInline } from '@/components/common/Skeleton'

export default function Creatives() {
  const [searchParams, setSearchParams] = useSearchParams()
  // O mercado vem do seletor do topo (guardado no navegador), não só da URL.
  const mercado = useMarket()
  const nomeDoMercado = useNomeDoMercado(mercado)
  const filters = useMemo(() => ({ ...parseFilters(searchParams), country: mercado }), [searchParams, mercado])
  const { data, isPending, isError, error, refetch, isPlaceholderData } = useCreatives(filters)
  const contagens = useCreativeCounts(filters).data
  const [selecionados, setSelecionados] = useState<Set<number>>(() => new Set())
  // Os atalhos rolam de lado quando não cabem: a borda esmaece do lado que ainda tem mais.
  const [guardarAtalhos, esmaecerAtalhos] = useScrollFade<HTMLDivElement>()

  const alternar = useCallback((id: number) => {
    setSelecionados((atual) => {
      const novo = new Set(atual)
      if (novo.has(id)) novo.delete(id)
      else novo.add(id)
      return novo
    })
  }, [])
  const limparSelecao = useCallback(() => setSelecionados(new Set()), [])

  // Cada mudança de filtro cria uma entrada no histórico (o botão voltar funciona) e volta à página 1.
  const atualizar = useCallback(
    (patch: Partial<CreativeFilters>) => {
      setSearchParams((atual) => {
        const proximo = { ...parseFilters(atual), country: lerMercado(), ...patch }
        if (patch.page === undefined) proximo.page = 1
        return filtersToSearchParams(proximo)
      })
    },
    [setSearchParams],
  )

  const limpar = useCallback(() => {
    // Limpar tira os filtros, mas o mercado escolhido continua valendo.
    setSearchParams(
      filtersToSearchParams({ ...DEFAULT_FILTERS, sort: parseFilters(searchParams).sort, country: lerMercado() }),
    )
  }, [searchParams, setSearchParams])

  const aplicarReceita = useCallback(
    (f: CreativeFilters) => setSearchParams(filtersToSearchParams(f)),
    [setSearchParams],
  )

  function irParaPagina(p: number) {
    atualizar({ page: p })
    document.querySelector('main')?.scrollTo({ top: 0 })
  }

  const abaAtual = abaRapidaAtual(filters)
  const temFiltro = activeFilterCount(filters) > 0
  // Mercado escolhido sem nenhum criativo coletado: o problema é a coleta, não os filtros.
  const mercadoVazio = mercado.length > 0 && !filters.q && contagens?.todos === 0
  const total = data?.total ?? 0
  const idsDaPagina = data?.items.map((c) => c.id) ?? []
  const todosDaPagina = idsDaPagina.length > 0 && idsDaPagina.every((id) => selecionados.has(id))

  function selecionarPagina() {
    setSelecionados((atual) => {
      const novo = new Set(atual)
      if (todosDaPagina) idsDaPagina.forEach((id) => novo.delete(id))
      else idsDaPagina.forEach((id) => novo.add(id))
      return novo
    })
  }

  return (
    <div>
      <PageHeader
        title="Biblioteca de anúncios"
        description="Os anúncios que mais parecem estar vendendo. Abra um para ver os detalhes e modelar."
      />

      <Tabs
        value={abaAtual ?? ''}
        onValueChange={(v) => atualizar(patchDaAba(v as AbaRapida, filters))}
        className="mb-3 min-w-0"
      >
        <TabsList
          indicator={false}
          ref={guardarAtalhos}
          className={cn('creative-tabs h-auto w-full gap-1.5 bg-transparent p-0 pb-0.5', esmaecerAtalhos)}
          aria-label="Atalhos de filtro"
        >
          {ABAS_RAPIDAS.map((a) => (
            <Tooltip key={a.value}>
              <TooltipTrigger asChild>
                <TabsTrigger
                  value={a.value}
                  className="group cursor-pointer gap-1.5 rounded-lg border border-border bg-card px-2.5 py-2 shadow-sm hover:border-primary/50 hover:bg-accent data-[state=active]:border-primary/60 data-[state=active]:bg-primary/10 data-[state=active]:text-primary data-[state=active]:shadow-sm"
                >
                  {a.label}
                  {contagens && typeof contagens[a.value] === 'number' ? (
                    <span className="text-xs tabular-nums text-muted-foreground group-data-[state=active]:text-primary">
                      {formatNumber(contagens[a.value])}
                    </span>
                  ) : null}
                </TabsTrigger>
              </TooltipTrigger>
              <TooltipContent>{a.ajuda}</TooltipContent>
            </Tooltip>
          ))}
        </TabsList>
      </Tabs>

      <FilterBar
        filters={filters}
        onChange={atualizar}
        onClear={limpar}
        extra={<RecipesMenu filters={filters} onApply={aplicarReceita} />}
      />

      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground" aria-live="polite">
          {data ? (
            <>
              <span className="font-semibold text-foreground">{formatNumber(total)}</span>{' '}
              {total === 1 ? 'criativo encontrado' : 'criativos encontrados'}
            </>
          ) : isPending ? (
            <SkeletonInline className="w-40" label="Contando os criativos…" />
          ) : null}
        </p>
        {data && data.items.length > 0 ? (
          <label className="flex cursor-pointer items-center gap-2 text-sm text-muted-foreground">
            <Checkbox checked={todosDaPagina} onChange={selecionarPagina} />
            Selecionar todos desta página
          </label>
        ) : null}
        <label className="flex w-full items-center gap-2 whitespace-nowrap text-sm text-muted-foreground sm:w-auto">
          Ordenar por
          <Select
            className="flex-1 sm:flex-none"
            aria-label="Ordenar por"
            value={filters.sort}
            onChange={(e) => atualizar({ sort: e.target.value as SortKey })}
          >
            {SORT_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
        </label>
      </div>

      <SkeletonSwap
        loading={isPending}
        skeleton={
          <Grade>
            <CreativeCardSkeletonGrid />
          </Grade>
        }
      >
        {() =>
          isError ? (
            <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
          ) : !data ? null : data.items.length === 0 ? (
            temFiltro && !mercadoVazio ? (
              <EmptyState
                icon={FunnelX}
                title="Nenhum criativo com esses filtros"
                description={
                  abaAtual && abaAtual !== 'todos' && activeFilterCount(filters) <= 1
                    ? mercado.length
                      ? `Ainda não há criativos nesta aba para ${nomeDoMercado}. As abas dependem de dias ativos e de variações: com alguns dias de coleta neste mercado eles aparecem.`
                      : 'Ainda não há criativos nesta aba. O selo depende de dias ativos e de variações: com o tempo de coleta eles aparecem. Para ajustar as regras, vá em Configurações.'
                    : 'Tente tirar algum filtro ou buscar por outra palavra.'
                }
                action={
                  <Button variant="outline" onClick={limpar}>
                    Limpar filtros
                  </Button>
                }
              />
            ) : (
              <EmptyState
                icon={Stack}
                title={mercado.length ? `Ainda não há criativos de ${nomeDoMercado}` : 'Ainda não há criativos por aqui'}
                description={
                  mercado.length
                    ? 'Nada foi coletado neste mercado ainda. Na Coleta, ligue palavras-chave deste país e peça para rodar. Ou troque o mercado no topo da tela.'
                    : 'Eles aparecem depois da primeira coleta. Cadastre palavras-chave e peça para rodar.'
                }
                action={
                  <Button asChild>
                    <Link to="/coleta">Ir para a Coleta</Link>
                  </Button>
                }
              />
            )
          ) : (
            <>
              <FilterPending pending={isPlaceholderData}>
                {/* Cascata só na primeira leva e a cada página (key); filtro trocado não reanima. */}
                <Stagger key={data.page ?? filters.page} className="creative-grid" itemClassName="grid min-w-0">
                  {data.items.map((c) => (
                    <CreativeCard
                      key={c.id}
                      creative={c}
                      selected={selecionados.has(c.id)}
                      // Função estável: marcar um cartão redesenha só ele, não os 48 da página.
                      onToggleSelectId={alternar}
                    />
                  ))}
                </Stagger>
              </FilterPending>
              <div className="mt-5">
                <Pagination
                  page={data.page ?? filters.page}
                  pageSize={data.page_size ?? PAGE_SIZE}
                  total={data.total}
                  onChange={irParaPagina}
                />
              </div>
            </>
          )
        }
      </SkeletonSwap>

      {/* A barra entra ao selecionar o primeiro e sai ao limpar (a key a mantém a mesma entre seleções). */}
      <AnimatePresence>{selecionados.size > 0 ? <BatchBar key="lote" ids={[...selecionados]} onClear={limparSelecao} /> : null}</AnimatePresence>
    </div>
  )
}

function Grade({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn('creative-grid', className)}>
      {children}
    </div>
  )
}
