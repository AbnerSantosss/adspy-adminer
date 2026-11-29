import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  CheckCircle,
  Flask,
  FunnelX,
  Info,
  MagnifyingGlass,
  SealCheck,
  SlidersHorizontal,
  Star,
  Target,
  X,
  XCircle,
} from '@phosphor-icons/react'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Pagination } from '@/components/common/Pagination'
import { FilterPending } from '@/components/feedback/FilterPending'
import { NumberField } from '@/components/filters/FilterBar'
import { MarketSelect } from '@/components/layout/MarketSelect'
import { PageHeader } from '@/components/layout/PageHeader'
import { Secao } from '@/components/layout/Secao'
import { CategorySelect } from '@/components/opportunity/CategorySelect'
import { RecommendedCard, RecommendedCardSkeleton } from '@/components/opportunity/RecommendedCard'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Switch } from '@/components/ui/switch'
import { useRecommended } from '@/hooks/useOpportunity'
import { ApiError } from '@/lib/api'
import { CATEGORIAS, LIMITES_OPORTUNIDADE } from '@/lib/categories'
import { formatNumber } from '@/lib/format'
import { useMarket } from '@/lib/market'
import {
  activeRecommendedFilterCount,
  DEFAULT_RECOMMENDED_FILTERS,
  moreRecommendedFilterCount,
  NOTA_MINIMA_OPCOES,
  PRONTO_BR_CRITERIOS,
  RECOMMENDED_PAGE_SIZE,
  RECOMMENDED_SORT_OPTIONS,
  parseRecommendedFilters,
  recommendedFiltersToApiParams,
  recommendedFiltersToSearchParams,
  type RecommendedFilters,
} from '@/lib/recommended'
import type { RecommendedSortKey, VerdictKey } from '@/lib/types'
import { cn } from '@/lib/utils'
import { SkeletonSwap, Stagger } from '@/lib/motion'

/** Quantos itens a contagem por veredito olha (o máximo que a API devolve numa página). */
const AMOSTRA_DO_RESUMO = 100

const PRIORITARIAS = CATEGORIAS.filter((c) => c.prioritaria)

function Grade({ children }: { children: ReactNode }) {
  return <div className="creative-grid">{children}</div>
}

function Campo({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <label className="grid gap-1 text-xs font-medium text-muted-foreground">
      {rotulo}
      {children}
    </label>
  )
}

/** Busca com espera de 400 ms, igual à tela de produtos. */
function Busca({ valor, onChange }: { valor: string; onChange: (q: string) => void }) {
  const [texto, setTexto] = useState(valor)
  const [anterior, setAnterior] = useState(valor)
  if (valor !== anterior) {
    setAnterior(valor)
    setTexto(valor)
  }
  useEffect(() => {
    if (texto.trim() === valor) return
    const t = window.setTimeout(() => onChange(texto.trim()), 400)
    return () => window.clearTimeout(t)
  }, [texto, valor, onChange])

  return (
    <div className="relative min-w-[14rem] flex-1">
      <MagnifyingGlass
        weight="duotone"
        className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
      />
      <Input
        value={texto}
        onChange={(e) => setTexto(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter') onChange(texto.trim())
          if (e.key === 'Escape') e.currentTarget.blur()
        }}
        placeholder="Buscar pelo nome ou pelo domínio…"
        aria-label="Buscar produto recomendado pelo nome ou domínio"
        className="pl-9"
      />
    </div>
  )
}

const SEGMENTO =
  'inline-flex min-h-9 items-center justify-center rounded-md border px-3 text-sm transition-colors duration-rapida ease-saida focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring'

function Segmentos<T extends string>({
  rotulo,
  valor,
  opcoes,
  onChange,
}: {
  rotulo: string
  valor: T
  opcoes: { value: T; label: string }[]
  onChange: (v: T) => void
}) {
  return (
    <fieldset className="grid gap-1.5">
      <legend className="mb-1.5 text-xs font-medium text-muted-foreground">{rotulo}</legend>
      <div className="flex flex-wrap gap-1.5">
        {opcoes.map((o) => (
          <button
            key={o.value}
            type="button"
            aria-pressed={valor === o.value}
            onClick={() => onChange(o.value)}
            className={cn(
              SEGMENTO,
              valor === o.value ? 'border-primary bg-primary/10 font-medium text-primary' : 'bg-background hover:border-primary/50',
            )}
          >
            {o.label}
          </button>
        ))}
      </div>
    </fieldset>
  )
}

/** Painel "Mais filtros": evidência, Brasil, saturação, preço, CPA, favoritos e ruído. */
function MaisFiltros({
  aberto,
  onAberto,
  filters,
  onChange,
  onClear,
}: {
  aberto: boolean
  onAberto: (v: boolean) => void
  filters: RecommendedFilters
  onChange: (patch: Partial<RecommendedFilters>) => void
  onClear: () => void
}) {
  const total = activeRecommendedFilterCount(filters)
  return (
    <Sheet open={aberto} onOpenChange={onAberto}>
      <SheetContent className="max-w-sm sm:max-w-md">
        <SheetHeader>
          <SheetTitle>Mais filtros</SheetTitle>
          <SheetDescription>Cada mudança vale na hora. Feche o painel para ver a lista.</SheetDescription>
        </SheetHeader>

        <div className="grid gap-5">
          <Segmentos
            rotulo="Evidência"
            valor={filters.evidence}
            onChange={(v) => onChange({ evidence: v })}
            opcoes={[
              { value: '', label: 'Qualquer' },
              { value: 'sinal', label: 'Só sinal de anúncio' },
              { value: 'comprovada', label: 'Venda comprovada' },
            ]}
          />
          <p className="-mt-3 text-sm text-muted-foreground">
            Sinal de anúncio é o produto ser muito anunciado. Venda comprovada é ter prova de venda, como contador de pedidos
            ou estoque baixando.
          </p>

          <div className="grid grid-cols-2 gap-3">
            <Campo rotulo="Adequação ao Brasil mínima">
              <Select
                aria-label="Adequação ao Brasil mínima"
                value={String(filters.minBrFit)}
                onChange={(e) => onChange({ minBrFit: Number(e.target.value) })}
              >
                <option value="0">Qualquer</option>
                <option value="40">40% ou mais</option>
                <option value="60">60% ou mais</option>
                <option value="80">80% ou mais</option>
              </Select>
            </Campo>
            <Campo rotulo="Saturação máxima">
              <Select
                aria-label="Saturação máxima"
                value={String(filters.maxSaturation)}
                onChange={(e) => onChange({ maxSaturation: Number(e.target.value) })}
              >
                <option value="100">Qualquer</option>
                <option value="80">Até 80%</option>
                <option value="60">Até 60%</option>
                <option value="40">Até 40%</option>
              </Select>
            </Campo>
            <NumberField label="Preço em R$ (mínimo)" value={filters.minPriceBrl} onCommit={(v) => onChange({ minPriceBrl: v })} />
            <NumberField label="Preço em R$ (máximo)" value={filters.maxPriceBrl} onCommit={(v) => onChange({ maxPriceBrl: v })} />
            <NumberField
              label="CPA máximo em R$ (pelo menos)"
              value={filters.minCpaMax}
              onCommit={(v) => onChange({ minCpaMax: v })}
            />
          </div>

          <div className="grid gap-3">
            <label className="flex cursor-pointer items-center gap-2 text-sm">
              <Switch checked={filters.hasPrice} onCheckedChange={(v) => onChange({ hasPrice: v })} aria-label="Só com preço" />
              Só produtos com preço conhecido
            </label>
            <label className="flex cursor-pointer items-center gap-2 text-sm">
              <Switch checked={filters.favorite} onCheckedChange={(v) => onChange({ favorite: v })} aria-label="Só favoritos" />
              Só favoritos
            </label>
            <label className="flex cursor-pointer items-center gap-2 text-sm">
              <Switch
                checked={filters.includeNoise}
                onCheckedChange={(v) => onChange({ includeNoise: v })}
                aria-label="Mostrar também infoproduto, serviço local, imóveis, finanças e apostas"
              />
              Mostrar também infoproduto, serviço local e finanças
            </label>
          </div>
        </div>

        <SheetFooter>
          {total > 0 ? (
            <Button variant="ghost" onClick={onClear}>
              <X weight="bold" />
              Limpar filtros ({total})
            </Button>
          ) : null}
          <Button onClick={() => onAberto(false)}>Ver a lista</Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  )
}

/** Botão "Pronto para o Brasil" e, ligado, a lista do que ele exige. */
function ProntoParaOBrasil({ ativo, onChange }: { ativo: boolean; onChange: (v: boolean) => void }) {
  return (
    <div className="grid gap-2">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <button
          type="button"
          aria-pressed={ativo}
          aria-controls={ativo ? 'criterios-pronto-br' : undefined}
          onClick={() => onChange(!ativo)}
          className={cn(
            'inline-flex min-h-9 items-center gap-1.5 rounded-full border px-3.5 text-sm font-medium transition-colors duration-rapida ease-saida focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
            ativo ? 'border-success/40 bg-success-bg text-success' : 'bg-background hover:border-success/50',
          )}
        >
          <SealCheck weight={ativo ? 'fill' : 'duotone'} className="size-4" aria-hidden="true" />
          Pronto para o Brasil
        </button>
        <p className="text-sm text-muted-foreground">Campeão lá fora, pouco anunciado aqui e com margem.</p>
      </div>
      {ativo ? (
        <div id="criterios-pronto-br" className="rounded-md border border-success/30 bg-success-bg/40 px-3 py-2.5 text-sm">
          <p className="font-medium">Só aparece o produto que passa em tudo isto:</p>
          <ul className="mt-1.5 grid list-disc gap-1 pl-5 text-muted-foreground">
            {PRONTO_BR_CRITERIOS.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}

const RESUMO: { key: VerdictKey; rotulo: string; tom: string; Icone: typeof CheckCircle }[] = [
  { key: 'modelar', rotulo: 'para modelar', tom: 'text-success', Icone: CheckCircle },
  { key: 'validar', rotulo: 'para validar antes', tom: 'text-warning', Icone: Flask },
  { key: 'descartar', rotulo: 'não recomendados', tom: 'text-danger', Icone: XCircle },
]

/** Logo abaixo do cabeçalho da seção: quantos caem em cada veredito (o total fica na contagem da seção). */
function ResumoDosVereditos({
  total,
  contagem,
  amostra,
  carregando,
}: {
  total: number
  contagem: Record<VerdictKey, number> | null
  amostra: number
  carregando: boolean
}) {
  return (
    <div className="mb-4 grid gap-1" aria-live="polite">
      <p className="flex flex-wrap items-baseline gap-x-4 gap-y-1 text-sm">
        {contagem
          ? RESUMO.map(({ key, rotulo, tom, Icone }) => (
              <span key={key} className="inline-flex items-center gap-1">
                <Icone weight="fill" className={cn('size-4', tom)} aria-hidden="true" />
                <span className="font-semibold tabular-nums">{formatNumber(contagem[key])}</span>
                <span className="text-muted-foreground">{rotulo}</span>
              </span>
            ))
          : carregando
            ? <span className="text-muted-foreground">Contando os vereditos…</span>
            : null}
      </p>
      {contagem && total > amostra ? (
        <p className="text-xs text-muted-foreground">
          A contagem por veredito olha os {formatNumber(amostra)} de maior nota.
        </p>
      ) : null}
    </div>
  )
}

export default function Recommended() {
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = useMemo(() => parseRecommendedFilters(searchParams), [searchParams])
  const mercado = useMarket()
  const [painel, setPainel] = useState(false)

  const params = useMemo(() => recommendedFiltersToApiParams(filters, mercado), [filters, mercado])
  const { data, isPending, isError, error, refetch, isPlaceholderData } = useRecommended(params)

  // Contagem por veredito: o veredito depende de preço e confiança, não só da nota, e a API
  // não tem rota de contagem. Uma página com os 100 de maior nota dá a conta.
  const paramsDoResumo = useMemo(
    () => ({ ...recommendedFiltersToApiParams({ ...filters, page: 1, sort: 'opportunity' }, mercado), page_size: AMOSTRA_DO_RESUMO }),
    [filters, mercado],
  )
  const resumo = useRecommended(paramsDoResumo)
  const contagem = useMemo(() => {
    if (!resumo.data || resumo.isPlaceholderData) return null
    const c: Record<VerdictKey, number> = { modelar: 0, validar: 0, descartar: 0 }
    for (const it of resumo.data.items) {
      const v = it.verdict?.verdict
      if (v && v in c) c[v]++
    }
    return c
  }, [resumo.data, resumo.isPlaceholderData])
  const maiorNota = resumo.data?.items.reduce((m, it) => Math.max(m, it.opportunity), 0) ?? null

  const atualizar = useCallback(
    (patch: Partial<RecommendedFilters>) => {
      setSearchParams((atual) => {
        const proximo = { ...parseRecommendedFilters(atual), ...patch }
        if (patch.page === undefined) proximo.page = 1
        return recommendedFiltersToSearchParams(proximo)
      })
    },
    [setSearchParams],
  )

  const limpar = useCallback(() => {
    setSearchParams(recommendedFiltersToSearchParams({ ...DEFAULT_RECOMMENDED_FILTERS, sort: parseRecommendedFilters(searchParams).sort }))
  }, [searchParams, setSearchParams])

  function irParaPagina(p: number) {
    atualizar({ page: p })
    document.querySelector('main')?.scrollTo({ top: 0 })
  }

  const temFiltro = activeRecommendedFilterCount(filters) > 0 || mercado.length > 0
  const mais = moreRecommendedFilterCount(filters)
  const semRota = error instanceof ApiError && error.status === 404
  const nadaPassaDeModelar =
    !!resumo.data && !resumo.isPlaceholderData && resumo.data.items.length > 0 && (maiorNota ?? 0) < LIMITES_OPORTUNIDADE.modelar

  return (
    <div>
      <PageHeader
        title="Recomendados"
        description="Produtos com nota de oportunidade alta, criativo bom e chance de funcionar no Brasil. Abra um para ver a conta de preço, o veredito e o resumo."
      />

      <div className="pilha-de-secoes">
        <Secao tom="filtros" compacta aria-label="Busca e filtros dos recomendados">
          <div className="filter-panel flex min-w-0 flex-col gap-3">
            <div className="filter-primary">
              <Busca valor={filters.q} onChange={(q) => atualizar({ q })} />
              <MarketSelect />
              <CategorySelect value={filters.category} onChange={(v) => atualizar({ category: v })} />
              <Select
                aria-label="Nota mínima"
                value={String(filters.minOpportunity)}
                onChange={(e) => atualizar({ minOpportunity: Number(e.target.value) })}
              >
                {NOTA_MINIMA_OPCOES.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </Select>
              <Button variant="outline" onClick={() => setPainel(true)} aria-haspopup="dialog">
                <SlidersHorizontal weight="duotone" />
                Mais filtros
                {mais > 0 ? (
                  <span className="rounded bg-primary/10 px-1.5 text-xs font-semibold tabular-nums text-primary">{mais}</span>
                ) : null}
              </Button>
            </div>
            <ProntoParaOBrasil ativo={filters.readyBr} onChange={(v) => atualizar({ readyBr: v })} />
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-sm text-muted-foreground">Nichos prioritários:</span>
              {PRIORITARIAS.map((c) => {
                const ativo = filters.category === c.key
                return (
                  <button
                    key={c.key}
                    type="button"
                    aria-pressed={ativo}
                    onClick={() => atualizar({ category: ativo ? '' : c.key })}
                    className={cn(
                      'inline-flex min-h-8 items-center gap-1 rounded-full border px-3 text-sm transition-colors duration-rapida ease-saida focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                      ativo ? 'border-primary bg-primary/10 font-medium text-primary' : 'hover:border-primary/50',
                    )}
                  >
                    <Star weight={ativo ? 'fill' : 'regular'} className="size-3.5" aria-hidden="true" />
                    {c.label}
                  </button>
                )
              })}
              {activeRecommendedFilterCount(filters) > 0 ? (
                <Button variant="ghost" size="sm" className="ml-auto" onClick={limpar}>
                  <X weight="bold" />
                  Limpar filtros
                </Button>
              ) : null}
            </div>
          </div>
        </Secao>

        <MaisFiltros aberto={painel} onAberto={setPainel} filters={filters} onChange={atualizar} onClear={limpar} />

        <Secao
          tom="positivo"
          titulo="Recomendados para modelar"
          icone={<CheckCircle weight="duotone" size={18} />}
          contagem={
            data && !isError ? (
              <span aria-live="polite">
                {formatNumber(data.total)} {data.total === 1 ? 'produto recomendado' : 'produtos recomendados'}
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
                onChange={(e) => atualizar({ sort: e.target.value as RecommendedSortKey })}
              >
                {RECOMMENDED_SORT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </Select>
            </label>
          }
        >
          {data && !isError ? (
            <ResumoDosVereditos
              total={data.total}
              contagem={contagem}
              amostra={AMOSTRA_DO_RESUMO}
              carregando={resumo.isPending || resumo.isPlaceholderData}
            />
          ) : null}

          {nadaPassaDeModelar && data && data.items.length > 0 ? (
            <div role="status" className="mb-4 flex items-start gap-2 rounded-lg border bg-muted/50 px-3 py-2.5 text-sm text-muted-foreground">
              <Info weight="duotone" className="mt-0.5 size-4 shrink-0" />
              <p>
                Nenhum produto passou de {LIMITES_OPORTUNIDADE.modelar} ainda, a nota que pede para modelar. É normal no começo: a
                nota sobe quando o sistema vê o mesmo anúncio rodando por mais dias.
              </p>
            </div>
          ) : null}

          <SkeletonSwap
            loading={isPending}
            skeleton={
              <Grade>
                {Array.from({ length: 8 }, (_, i) => (
                  <RecommendedCardSkeleton key={i} />
                ))}
                <span className="sr-only" role="status">
                  Carregando os recomendados…
                </span>
              </Grade>
            }
          >
            {() =>
              isError ? (
                <ErrorState
                  error={error}
                  message={
                    semRota
                      ? 'A lista de recomendados ainda não existe no servidor. Atualize o servidor e tente de novo.'
                      : undefined
                  }
                  onRetry={() => void refetch()}
                  action={
                    <Button variant="outline" asChild>
                      <Link to="/produtos">Ver os produtos quentes</Link>
                    </Button>
                  }
                />
              ) : !data ? null : data.items.length === 0 ? (
                temFiltro ? (
                  <EmptyState
                    icon={FunnelX}
                    title="Nenhum recomendado com esses filtros"
                    description="Tente tirar algum filtro, baixar a nota mínima ou escolher outro país no topo."
                    action={
                      <div className="flex flex-wrap justify-center gap-2">
                        {filters.readyBr ? (
                          <Button variant="outline" onClick={() => atualizar({ readyBr: false })}>
                            Desligar o Pronto para o Brasil
                          </Button>
                        ) : null}
                        {filters.minOpportunity > 40 && !filters.readyBr ? (
                          <Button variant="outline" onClick={() => atualizar({ minOpportunity: 40 })}>
                            Baixar a nota mínima para 40
                          </Button>
                        ) : null}
                        <Button variant="outline" onClick={limpar}>
                          Limpar filtros
                        </Button>
                      </div>
                    }
                  />
                ) : (
                  <EmptyState
                    icon={Target}
                    title="Ainda nenhum produto bom o bastante"
                    description={`Recomendado é o produto com nota de pelo menos ${filters.minOpportunity}, criativo aprovado e fora dos nichos de ruído. Hoje nenhum passa disso.`}
                    steps={[
                      'Deixe a coleta rodar por alguns dias: a nota sobe quando o mesmo anúncio continua no ar.',
                      'Peça para ler as páginas de venda: preço e prova de venda também contam.',
                      'Enquanto isso, veja a lista com nota mínima mais baixa.',
                    ]}
                    hint={`Hoje nenhum produto passa de ${LIMITES_OPORTUNIDADE.modelar}, a nota que pede para modelar. Isso é esperado nas primeiras semanas.`}
                    action={
                      <div className="flex flex-wrap justify-center gap-2">
                        <Button onClick={() => atualizar({ minOpportunity: 40 })}>Ver a partir de 40</Button>
                        <Button variant="outline" asChild>
                          <Link to="/coleta">Ir para a Coleta</Link>
                        </Button>
                      </div>
                    }
                  />
                )
              ) : (
                <>
                  <FilterPending pending={isPlaceholderData}>
                    {/* Cascata só na primeira leva e a cada página (key); filtro trocado não reanima. */}
                    <Stagger key={data.page ?? filters.page} className="creative-grid" itemClassName="grid min-w-0">
                      {data.items.map((p) => (
                        <RecommendedCard key={p.id} item={p} />
                      ))}
                    </Stagger>
                  </FilterPending>
                  <div className="mt-5">
                    <Pagination
                      page={data.page ?? filters.page}
                      pageSize={data.page_size ?? RECOMMENDED_PAGE_SIZE}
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
