import { useCallback, useMemo, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Fire, FunnelX, Info } from '@phosphor-icons/react'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Pagination } from '@/components/common/Pagination'
import { FilterPending } from '@/components/feedback/FilterPending'
import { PageHeader } from '@/components/layout/PageHeader'
import { Secao } from '@/components/layout/Secao'
import { ProductCardSkeletonGrid, ProductCardView } from '@/components/product/ProductCardView'
import { ProductFilterBar } from '@/components/product/ProductFilterBar'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/select'
import { useProducts } from '@/hooks/useProducts'
import { ApiError } from '@/lib/api'
import { formatNumber } from '@/lib/format'
import { useMarket } from '@/lib/market'
import {
  activeProductFilterCount,
  DEFAULT_PRODUCT_FILTERS,
  PRODUCT_PAGE_SIZE,
  PRODUCT_SORT_OPTIONS,
  parseProductFilters,
  productFiltersToSearchParams,
  type ProductFilters,
} from '@/lib/products'
import type { ProductSortKey } from '@/lib/types'
import { cn } from '@/lib/utils'
import { SkeletonSwap, Stagger } from '@/lib/motion'

function Grade({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn('creative-grid', className)}>
      {children}
    </div>
  )
}

export default function Products() {
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = useMemo(() => parseProductFilters(searchParams), [searchParams])
  const mercado = useMarket()
  const { data, isPending, isError, error, refetch, isPlaceholderData } = useProducts(filters, mercado)

  // Cada mudança de filtro cria uma entrada no histórico (o botão voltar funciona) e volta à página 1.
  const atualizar = useCallback(
    (patch: Partial<ProductFilters>) => {
      setSearchParams((atual) => {
        const proximo = { ...parseProductFilters(atual), ...patch }
        if (patch.page === undefined) proximo.page = 1
        return productFiltersToSearchParams(proximo)
      })
    },
    [setSearchParams],
  )

  const limpar = useCallback(() => {
    setSearchParams(
      productFiltersToSearchParams({ ...DEFAULT_PRODUCT_FILTERS, sort: parseProductFilters(searchParams).sort }),
    )
  }, [searchParams, setSearchParams])

  function irParaPagina(p: number) {
    atualizar({ page: p })
    document.querySelector('main')?.scrollTo({ top: 0 })
  }

  const temFiltro = activeProductFilterCount(filters) > 0
  const total = data?.total ?? 0
  const avisoDeCrescimento = data?.items
    .map((p) => p.temp_breakdown?.growth_note)
    .find((n): n is string => !!n)
  const semRota = error instanceof ApiError && error.status === 404

  return (
    <div>
      <PageHeader
        title="Produtos quentes"
        description="Os produtos que mais estão esquentando, do mais quente para o mais frio. Abra um para ver o funil e os melhores criativos."
      />

      {avisoDeCrescimento ? (
        <div
          role="status"
          className="mb-4 flex items-start gap-2 rounded-lg border bg-muted/50 px-3 py-2.5 text-sm text-muted-foreground"
        >
          <Info weight="duotone" className="mt-0.5 size-4 shrink-0" />
          <p>{avisoDeCrescimento}</p>
        </div>
      ) : null}

      <div className="pilha-de-secoes">
        <Secao tom="filtros" compacta aria-label="Busca e filtros de produtos">
          <ProductFilterBar filters={filters} onChange={atualizar} onClear={limpar} />
        </Secao>

        <Secao
          tom="quente"
          titulo="Mais quentes agora"
          icone={<Fire weight="duotone" size={18} />}
          contagem={
            data ? (
              <span aria-live="polite">
                {formatNumber(total)} {total === 1 ? 'produto encontrado' : 'produtos encontrados'}
              </span>
            ) : isPending ? (
              <span aria-live="polite">Carregando…</span>
            ) : undefined
          }
          acao={
            <label className="flex items-center gap-2 text-sm text-muted-foreground">
              Ordenar por
              <Select
                aria-label="Ordenar por"
                value={filters.sort}
                onChange={(e) => atualizar({ sort: e.target.value as ProductSortKey })}
              >
                {PRODUCT_SORT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </Select>
            </label>
          }
        >
          <SkeletonSwap
            loading={isPending}
            skeleton={
              <Grade>
                <ProductCardSkeletonGrid />
              </Grade>
            }
          >
            {() =>
              isError ? (
                <ErrorState
                  message={
                    semRota
                      ? 'A lista de produtos ainda não está disponível no servidor. Atualize o servidor e tente de novo.'
                      : error instanceof Error
                        ? error.message
                        : undefined
                  }
                  onRetry={() => refetch()}
                />
              ) : !data ? null : data.items.length === 0 ? (
                temFiltro ? (
                  <EmptyState
                    icon={FunnelX}
                    title="Nenhum produto com esses filtros"
                    description="Tente tirar algum filtro ou buscar por outro nome."
                    action={
                      <Button variant="outline" onClick={limpar}>
                        Limpar filtros
                      </Button>
                    }
                  />
                ) : (
                  <EmptyState
                    icon={Fire}
                    title="Ainda não há produtos por aqui"
                    description="Os produtos aparecem depois que o sistema coleta anúncios e lê as páginas de venda. Cadastre palavras-chave e peça para rodar a coleta."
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
                      {data.items.map((p) => (
                        <ProductCardView key={p.id} product={p} />
                      ))}
                    </Stagger>
                  </FilterPending>
                  <div className="mt-5">
                    <Pagination
                      page={data.page ?? filters.page}
                      pageSize={data.page_size ?? PRODUCT_PAGE_SIZE}
                      total={data.total}
                      onChange={irParaPagina}
                    />
                  </div>
                </>
              )
            }
          </SkeletonSwap>
        </Secao>
      </div>
    </div>
  )
}
