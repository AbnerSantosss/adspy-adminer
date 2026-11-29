import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowSquareOut, Eye, MagnifyingGlass, Storefront, Trophy } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { CountryTags } from '@/components/common/CountryTag'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Pagination } from '@/components/common/Pagination'
import { FilterPending } from '@/components/feedback/FilterPending'
import { Skeleton } from '@/components/common/Skeleton'
import { MarketSelect } from '@/components/layout/MarketSelect'
import { useNomeDoMercado } from '@/hooks/useMercado'
import { PageHeader } from '@/components/layout/PageHeader'
import { Secao } from '@/components/layout/Secao'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useMetaOptions } from '@/hooks/useMetaOptions'
import { STORE_PAGE_SIZE, useFollowStore, useStores } from '@/hooks/useStores'
import { useUrlFilters } from '@/hooks/useUrlFilters'
import { ApiError } from '@/lib/api'
import { formatCompact, formatDate, formatNumber, SEM_DADO } from '@/lib/format'
import { useMarket } from '@/lib/market'
import type { StoreItem, StoreSortKey } from '@/lib/types'
import { cn } from '@/lib/utils'
import { SkeletonSwap } from '@/lib/motion'

/** Filtros da tela, guardados na URL (ver `useUrlFilters`). */
const FILTROS_PADRAO = { q: '', categoria: '', minimo: 1, ordem: 'active_creatives', pagina: 1 }

const ORDENS: { value: StoreSortKey; label: string }[] = [
  { value: 'active_creatives', label: 'Mais criativos ativos' },
  { value: 'active_ads', label: 'Mais anúncios ativos' },
  { value: 'champions', label: 'Mais campeões' },
  { value: 'growth', label: 'Maior crescimento em 7 dias' },
  { value: 'likes', label: 'Mais curtidas na página' },
]

const MINIMOS = [1, 3, 5, 10]

function SemDado() {
  return <span className="whitespace-nowrap text-xs text-muted-foreground">{SEM_DADO}</span>
}

function Crescimento({ delta }: { delta: number | null }) {
  if (delta === null || delta === undefined) return <SemDado />
  if (delta === 0) return <span className="text-muted-foreground">0</span>
  return (
    <span className={cn('font-medium', delta > 0 ? 'text-success' : 'text-destructive')}>
      {delta > 0 ? '+' : '−'}
      {formatNumber(Math.abs(delta))}
    </span>
  )
}

function Linha({ loja, aoSeguir, seguindo }: { loja: StoreItem; aoSeguir: () => void; seguindo: boolean }) {
  const funil = [loja.store_platform, loja.checkout, loja.info_platform].filter(Boolean).join(' · ')
  return (
    <TableRow>
      <TableCell className="max-w-[14rem]">
        <Link to={`/paginas/${loja.id}`} className="block truncate font-medium hover:underline">
          {loja.name}
        </Link>
        <span className="block truncate text-xs text-muted-foreground">
          {loja.categories.length ? loja.categories.join(', ') : 'categoria não informada'}
        </span>
      </TableCell>
      <TableCell className="max-w-[12rem]">
        {loja.domain ? (
          <a
            href={`https://${loja.domain}`}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex max-w-full items-center gap-1 hover:underline"
            title="Abrir a loja em outra aba"
          >
            <span className="truncate">{loja.domain}</span>
            <ArrowSquareOut weight="bold" className="size-3 shrink-0" />
          </a>
        ) : (
          <SemDado />
        )}
        <span className="block truncate text-xs text-muted-foreground">
          {loja.domains_count > 1 ? `+${loja.domains_count - 1} ${loja.domains_count === 2 ? 'outro domínio' : 'outros domínios'}` : ''}
          {loja.domains_count > 1 && funil ? ' · ' : ''}
          {funil}
        </span>
      </TableCell>
      <TableCell title={loja.countries.join(', ')}>
        {loja.countries.length ? (
          <CountryTags codes={loja.countries} max={4} className="flex-nowrap" />
        ) : (
          <SemDado />
        )}
      </TableCell>
      <TableCell className="text-right tabular-nums">
        <Link to={`/criativos?page_id=${loja.id}`} className="font-semibold hover:underline" title="Ver os criativos desta página">
          {formatNumber(loja.active_creatives)}
        </Link>
      </TableCell>
      <TableCell className="text-right tabular-nums">{formatNumber(loja.active_ads)}</TableCell>
      <TableCell className="text-right tabular-nums">
        {loja.champions > 0 ? (
          <span className="inline-flex items-center gap-1">
            <Trophy weight="bold" className="size-3.5 text-selo-campeao" aria-hidden="true" />
            {formatNumber(loja.champions)}
          </span>
        ) : (
          '0'
        )}
      </TableCell>
      <TableCell className="text-right tabular-nums">
        <Crescimento delta={loja.growth_7d_delta} />
      </TableCell>
      <TableCell className="text-right tabular-nums">
        {loja.like_count === null || loja.like_count === undefined ? <SemDado /> : formatCompact(loja.like_count)}
      </TableCell>
      <TableCell className="whitespace-nowrap">{loja.oldest_start ? formatDate(loja.oldest_start) : <SemDado />}</TableCell>
      <TableCell className="text-right">
        {loja.competitor_id ? (
          <Button asChild variant="ghost" size="sm">
            <Link to={`/concorrentes/${loja.competitor_id}`} title={`Você já acompanha: ${loja.competitor_name ?? ''}`}>
              <Eye weight="duotone" />
              Acompanhando
            </Link>
          </Button>
        ) : (
          <Button variant="outline" size="sm" onClick={aoSeguir} loading={seguindo} disabled={seguindo}>
            <Eye weight="duotone" />
            {seguindo ? 'Salvando…' : 'Acompanhar'}
          </Button>
        )}
      </TableCell>
    </TableRow>
  )
}

/**
 * Lojas vencedoras (plano v3, D-06): ranking das páginas que mais anunciam no mercado escolhido.
 * Todos os números são contagens do que foi coletado. Vendas e faturamento não existem aqui.
 */
export default function Stores() {
  const mercado = useMarket()
  const nomeCheio = useNomeDoMercado(mercado)
  // No meio de uma frase, "em Todos os mercados" fica estranho: sem mercado escolhido, vai em minúsculas.
  const nomeDoMercado = mercado.length === 0 ? 'todos os mercados' : nomeCheio
  const { data: opcoes } = useMetaOptions()
  const [filtros, setFiltros] = useUrlFilters(FILTROS_PADRAO)
  const { q, categoria: pageCategory, minimo: minActiveCreatives, pagina: page } = filtros
  const sort = filtros.ordem as StoreSortKey
  const [texto, setTexto] = useState(q)
  const [seguindoId, setSeguindoId] = useState<number | null>(null)
  const seguir = useFollowStore()

  useEffect(() => {
    if (texto.trim() === q) return
    const t = window.setTimeout(() => setFiltros({ q: texto.trim(), pagina: 1 }), 400)
    return () => window.clearTimeout(t)
  }, [texto, q, setFiltros])

  // Trocar o mercado volta para a primeira página.
  const mercadoAnterior = useRef(mercado)
  useEffect(() => {
    if (mercadoAnterior.current === mercado) return
    mercadoAnterior.current = mercado
    setFiltros({ pagina: 1 })
  }, [mercado, setFiltros])

  const { data, isPending, isError, error, refetch, isPlaceholderData } = useStores({
    q,
    country: mercado,
    pageCategory,
    minActiveCreatives,
    sort,
    page,
  })

  async function acompanhar(loja: StoreItem) {
    setSeguindoId(loja.id)
    try {
      const r = await seguir.mutateAsync(loja.id)
      toast.success(
        r.created
          ? `“${r.competitor_name}” entrou nos seus concorrentes. A coleta passa a vigiar esta página.`
          : `Esta página já estava em “${r.competitor_name}”.`,
      )
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui acompanhar esta página.')
    } finally {
      setSeguindoId(null)
    }
  }

  const temFiltro = q !== '' || pageCategory !== '' || minActiveCreatives > 1
  const categorias = opcoes?.page_categories ?? []

  return (
    <div>
      <PageHeader
        title="Lojas vencedoras"
        description="As páginas que mais anunciam no mercado escolhido. Quem mantém muitos criativos no ar por muito tempo costuma estar vendendo."
      />

      <div className="pilha-de-secoes">
        <Secao tom="filtros" compacta aria-label="Busca e filtros das lojas">
          <div className="filter-row flex flex-wrap items-center gap-2">
            <div className="relative min-w-0 flex-1 basis-56">
              <MagnifyingGlass weight="duotone" className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={texto}
                onChange={(e) => setTexto(e.target.value)}
                placeholder="Buscar pelo nome da página ou pelo domínio…"
                aria-label="Buscar loja pelo nome ou domínio"
                className="pl-9"
              />
            </div>
            <MarketSelect className="max-sm:max-w-none" />
            <Select
              aria-label="Categoria da página"
              value={pageCategory}
              onChange={(e) => {
                setFiltros({ categoria: e.target.value, pagina: 1 })
              }}
            >
              <option value="">Todas as categorias</option>
              {categorias.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label} ({formatNumber(c.count)})
                </option>
              ))}
            </Select>
            <Select
              aria-label="Mínimo de criativos ativos"
              value={String(minActiveCreatives)}
              onChange={(e) => {
                setFiltros({ minimo: Number(e.target.value), pagina: 1 })
              }}
            >
              {MINIMOS.map((n) => (
                <option key={n} value={n}>
                  {n === 1 ? 'Com criativo ativo' : `${n} criativos ativos ou mais`}
                </option>
              ))}
            </Select>
          </div>
        </Secao>

        <Secao
          tom="destaque"
          titulo="Lojas que mais anunciam agora"
          descricao="Contagem do que a coleta achou no ar. Vendas e faturamento não aparecem aqui."
          icone={<Storefront weight="duotone" size={18} />}
          contagem={
            data && !isError ? (
              <span aria-live="polite">
                {formatNumber(data.total)} {data.total === 1 ? 'loja encontrada' : 'lojas encontradas'} em {nomeDoMercado}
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
                value={sort}
                onChange={(e) => {
                  setFiltros({ ordem: e.target.value, pagina: 1 })
                }}
              >
                {ORDENS.map((o) => (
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
              <div className="grid gap-2">
                {Array.from({ length: 8 }, (_, i) => (
                  <Skeleton key={i} className="h-12 w-full" />
                ))}
              </div>
            }
          >
            {() =>
              isError ? (
                <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
              ) : !data ? null : data.items.length === 0 ? (
                <EmptyState
                  icon={Storefront}
                  title={temFiltro ? 'Nenhuma loja com esses filtros' : `Ainda não há lojas em ${nomeDoMercado}`}
                  description={
                    temFiltro
                      ? 'Tente tirar algum filtro ou buscar por outro nome.'
                      : 'As lojas aparecem quando a coleta acha anúncios ativos neste mercado. Ligue palavras-chave deste país na Coleta ou troque o mercado.'
                  }
                  action={
                    temFiltro ? undefined : (
                      <Button asChild>
                        <Link to="/coleta">Ir para a Coleta</Link>
                      </Button>
                    )
                  }
                />
              ) : (
                <>
                  <FilterPending pending={isPlaceholderData}>
                    <div className="rounded-lg border bg-card">
                      <Table>
                        <TableHeader>
                          <TableRow className="hover:bg-transparent">
                            <TableHead>Página</TableHead>
                            <TableHead>Loja</TableHead>
                            <TableHead>Países</TableHead>
                            <TableHead className="text-right">Criativos ativos</TableHead>
                            <TableHead className="text-right">Anúncios ativos</TableHead>
                            <TableHead className="text-right">Campeões</TableHead>
                            <TableHead className="text-right" title="Anúncios ativos a mais ou a menos em 7 dias">
                              7 dias
                            </TableHead>
                            <TableHead className="text-right">Curtidas</TableHead>
                            <TableHead>Anuncia desde</TableHead>
                            <TableHead />
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {data.items.map((loja) => (
                            <Linha
                              key={loja.id}
                              loja={loja}
                              aoSeguir={() => acompanhar(loja)}
                              seguindo={seguindoId === loja.id}
                            />
                          ))}
                        </TableBody>
                      </Table>
                    </div>
                  </FilterPending>
                  <div className="mt-5">
                    <Pagination
                      page={data.page ?? page}
                      pageSize={data.page_size ?? STORE_PAGE_SIZE}
                      total={data.total}
                      onChange={(p) => {
                        setFiltros({ pagina: p })
                        document.querySelector('main')?.scrollTo({ top: 0 })
                      }}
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
