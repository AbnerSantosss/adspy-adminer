import { useEffect, useState, type ReactNode } from 'react'
import { Check, Search, Wand2 } from 'lucide-react'
import { BatchBar } from '@/components/creative/BatchBar'
import { CreativeCard, CreativeCardSkeletonGrid } from '@/components/creative/CreativeCard'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Pagination } from '@/components/common/Pagination'
import { MarketSelect, useNomeDoMercado } from '@/components/layout/MarketSelect'
import { PageHeader } from '@/components/layout/PageHeader'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useMetaOptions } from '@/hooks/useMetaOptions'
import { MODELABLE_PAGE_SIZE, useModelable } from '@/hooks/useModelable'
import { OFFER_TYPE_OPTIONS } from '@/lib/filters'
import { formatName, formatNumber } from '@/lib/format'
import { useMarket } from '@/lib/market'
import type { ModelableItem, ModelableSortKey } from '@/lib/types'
import { cn } from '@/lib/utils'

const ORDENS: { value: ModelableSortKey; label: string }[] = [
  { value: 'modeling', label: 'Maior nota de modelagem' },
  { value: 'score', label: 'Maior nota do criativo' },
  { value: 'days', label: 'Mais tempo no ar' },
  { value: 'newest', label: 'Mais recentes' },
]

const NOTAS_MINIMAS = [0, 40, 55, 65]
const DIAS_MINIMOS = [0, 7, 14, 30]

function corDaNota(n: number): string {
  if (n >= 75) return 'bg-emerald-500'
  if (n >= 50) return 'bg-amber-500'
  return 'bg-slate-400'
}

/** Barra da nota de modelagem com os motivos (por que entrou) e o que ainda falta. */
function NotaDeModelagem({ item }: { item: ModelableItem }) {
  const n = Math.max(0, Math.min(100, item.modeling_score))
  const b = item.modeling_breakdown
  return (
    <div className="border-t px-3 py-2 text-xs">
      <Tooltip>
        <TooltipTrigger asChild>
          <div className="flex cursor-help items-center gap-2">
            <span className="whitespace-nowrap font-semibold">Modelar {n}</span>
            <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
              <div className={cn('h-full rounded-full', corDaNota(n))} style={{ width: `${n}%` }} />
            </div>
            {item.ready ? (
              <span className="inline-flex items-center gap-0.5 whitespace-nowrap font-medium text-emerald-600 dark:text-emerald-400">
                <Check className="size-3" />
                pronto
              </span>
            ) : null}
          </div>
        </TooltipTrigger>
        <TooltipContent className="max-w-xs">
          <p>
            Vende: {b.sale} de 60 · Dá para modelar: {b.modeling} de 40
          </p>
          {b.reasons.length ? <p className="mt-1">A favor: {b.reasons.join(', ')}.</p> : null}
          {b.missing.length ? <p className="mt-1">Falta: {b.missing.join(', ')}.</p> : null}
        </TooltipContent>
      </Tooltip>
      <div className="mt-1.5 flex flex-wrap gap-1">
        {b.reasons.slice(0, 3).map((r) => (
          <span key={r} className="rounded bg-emerald-500/10 px-1.5 py-0.5 text-[11px] text-emerald-700 dark:text-emerald-300">
            {r}
          </span>
        ))}
        {b.missing.slice(0, 2).map((r) => (
          <span key={r} className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">
            falta: {r}
          </span>
        ))}
      </div>
    </div>
  )
}

function Grade({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn('grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6', className)}>
      {children}
    </div>
  )
}

/**
 * Para modelar: criativos com alta chance de modelar e vender.
 * A nota (0 a 100) junta "vende" (até 60) e "dá para modelar" (até 40). Um criativo por produto.
 * Como a conta é feita, está na wiki em `aba-para-modelar`.
 */
export default function Modelable() {
  const mercado = useMarket()
  const nomeDoMercado = useNomeDoMercado(mercado)
  const { data: opcoes } = useMetaOptions()
  const [texto, setTexto] = useState('')
  const [q, setQ] = useState('')
  const [offerType, setOfferType] = useState('')
  const [format, setFormat] = useState('')
  const [minScore, setMinScore] = useState(0)
  const [minDays, setMinDays] = useState(0)
  const [ready, setReady] = useState(false)
  const [sort, setSort] = useState<ModelableSortKey>('modeling')
  const [page, setPage] = useState(1)
  const [selecionados, setSelecionados] = useState<Set<number>>(new Set())

  useEffect(() => {
    if (texto.trim() === q) return
    const t = window.setTimeout(() => {
      setQ(texto.trim())
      setPage(1)
    }, 400)
    return () => window.clearTimeout(t)
  }, [texto, q])

  // Trocar o mercado volta para a primeira página.
  const [mercadoAnterior, setMercadoAnterior] = useState(mercado)
  if (mercado !== mercadoAnterior) {
    setMercadoAnterior(mercado)
    setPage(1)
  }

  const { data, isPending, isError, error, refetch, isPlaceholderData } = useModelable({
    country: mercado,
    offerType,
    format,
    q,
    minScore,
    minDays,
    ready,
    sort,
    page,
  })

  function alternar(id: number) {
    setSelecionados((atual) => {
      const novo = new Set(atual)
      if (novo.has(id)) novo.delete(id)
      else novo.add(id)
      return novo
    })
  }

  function irPara(p: number) {
    setPage(p)
    document.querySelector('main')?.scrollTo({ top: 0 })
  }

  const temFiltro = q !== '' || offerType !== '' || format !== '' || minScore > 0 || minDays > 0 || ready
  const formatos = opcoes?.formats ?? []

  return (
    <div>
      <PageHeader
        title="Para modelar"
        description="Criativos com alta chance de vender e que já têm material para você modelar: vídeo arquivado, transcrição, anatomia e página de venda. Um criativo por produto."
      />

      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Tabs
          value={ready ? 'prontos' : 'todos'}
          onValueChange={(v) => {
            setReady(v === 'prontos')
            setPage(1)
          }}
        >
          <TabsList aria-label="Prontos agora ou todos">
            <Tooltip>
              <TooltipTrigger asChild>
                <TabsTrigger value="todos">
                  Todos
                  {data && !ready ? (
                    <span className="ml-1.5 text-xs tabular-nums text-muted-foreground">{formatNumber(data.total)}</span>
                  ) : null}
                </TabsTrigger>
              </TooltipTrigger>
              <TooltipContent>Todo criativo ativo e qualificado, ordenado pela nota de modelagem.</TooltipContent>
            </Tooltip>
            <Tooltip>
              <TooltipTrigger asChild>
                <TabsTrigger value="prontos">
                  Prontos agora
                  {data ? (
                    <span className="ml-1.5 text-xs tabular-nums text-muted-foreground">
                      {formatNumber(data.ready_total)}
                    </span>
                  ) : null}
                </TabsTrigger>
              </TooltipTrigger>
              <TooltipContent>Vídeo arquivado no seu computador e já transcrito: dá para modelar hoje.</TooltipContent>
            </Tooltip>
          </TabsList>
        </Tabs>
        {temFiltro ? (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setTexto('')
              setQ('')
              setOfferType('')
              setFormat('')
              setMinScore(0)
              setMinDays(0)
              setReady(false)
              setPage(1)
            }}
          >
            Limpar filtros
          </Button>
        ) : null}
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-2 rounded-lg border bg-card p-3">
        <div className="relative min-w-[14rem] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            placeholder="Buscar no texto do anúncio…"
            aria-label="Buscar no texto do anúncio"
            className="pl-9"
          />
        </div>
        <MarketSelect />
        <Select
          aria-label="Tipo de oferta"
          value={offerType}
          onChange={(e) => {
            setOfferType(e.target.value)
            setPage(1)
          }}
        >
          <option value="">Qualquer oferta</option>
          {OFFER_TYPE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Formato"
          value={format}
          onChange={(e) => {
            setFormat(e.target.value)
            setPage(1)
          }}
        >
          <option value="">Qualquer formato</option>
          {formatos.map((f) => (
            <option key={f} value={f}>
              {formatName(f, opcoes?.format_labels)}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Nota de modelagem mínima"
          value={String(minScore)}
          onChange={(e) => {
            setMinScore(Number(e.target.value))
            setPage(1)
          }}
        >
          {NOTAS_MINIMAS.map((n) => (
            <option key={n} value={n}>
              {n === 0 ? 'Qualquer nota' : `Nota ${n} ou mais`}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Dias mínimos no ar"
          value={String(minDays)}
          onChange={(e) => {
            setMinDays(Number(e.target.value))
            setPage(1)
          }}
        >
          {DIAS_MINIMOS.map((n) => (
            <option key={n} value={n}>
              {n === 0 ? 'Qualquer tempo no ar' : `${n} dias no ar ou mais`}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Ordenar por"
          value={sort}
          onChange={(e) => {
            setSort(e.target.value as ModelableSortKey)
            setPage(1)
          }}
        >
          {ORDENS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
      </div>

      {isError ? (
        <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
      ) : isPending ? (
        <Grade>
          <CreativeCardSkeletonGrid count={12} />
        </Grade>
      ) : data.items.length === 0 ? (
        <EmptyState
          icon={Wand2}
          title={
            ready
              ? 'Nenhum criativo pronto para modelar ainda'
              : temFiltro
                ? 'Nenhum criativo com esses filtros'
                : `Ainda não há criativos para modelar em ${nomeDoMercado}`
          }
          description={
            ready
              ? 'Pronto = vídeo arquivado e transcrito. Selecione criativos em "Todos" e use "Arquivar" e "Transcrever" para preparar os melhores.'
              : 'A lista cresce conforme a coleta roda e os criativos ganham nota, selo, vídeo arquivado e página de venda lida.'
          }
        />
      ) : (
        <>
          <p className="mb-3 text-sm text-muted-foreground">
            {formatNumber(data.total)} {data.total === 1 ? 'criativo' : 'criativos'} em {nomeDoMercado}
            {ready ? ', prontos para modelar agora' : ` · ${formatNumber(data.ready_total)} já ${data.ready_total === 1 ? 'pronto' : 'prontos'} (vídeo + transcrição)`}
            . Marque os cartões para arquivar vídeos ou transcrever em lote.
          </p>
          <Grade className={cn(isPlaceholderData && 'opacity-60 transition-opacity')}>
            {data.items.map((item) => (
              <div key={item.id} className="flex flex-col overflow-hidden rounded-lg border bg-card">
                <div className="flex-1 [&>div]:rounded-b-none [&>div]:border-0 [&>div]:shadow-none">
                  <CreativeCard creative={item} selected={selecionados.has(item.id)} onToggleSelect={() => alternar(item.id)} />
                </div>
                <NotaDeModelagem item={item} />
              </div>
            ))}
          </Grade>
          <Pagination page={data.page} pageSize={MODELABLE_PAGE_SIZE} total={data.total} onChange={irPara} />
        </>
      )}

      {selecionados.size > 0 ? <BatchBar ids={[...selecionados]} onClear={() => setSelecionados(new Set())} /> : null}
    </div>
  )
}
