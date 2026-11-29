import { FilterDisclosure } from '@/components/filters/FilterDisclosure'
import { memo, useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { Check, MagicWand, MagnifyingGlass } from '@phosphor-icons/react'
import { BatchBar } from '@/components/creative/BatchBar'
import { CreativeCard, CreativeCardSkeletonGrid } from '@/components/creative/CreativeCard'
import { SeloVeredito } from '@/components/creative/SeloVeredito'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Pagination } from '@/components/common/Pagination'
import { FilterPending } from '@/components/feedback/FilterPending'
import { MarketSelect } from '@/components/layout/MarketSelect'
import { useNomeDoMercado } from '@/hooks/useMercado'
import { PageHeader } from '@/components/layout/PageHeader'
import { Secao } from '@/components/layout/Secao'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useMetaOptions } from '@/hooks/useMetaOptions'
import { MODELABLE_PAGE_SIZE, useModelable } from '@/hooks/useModelable'
import { useUrlFilters } from '@/hooks/useUrlFilters'
import { OFFER_TYPE_OPTIONS } from '@/lib/filters'
import { formatName, formatNumber } from '@/lib/format'
import { useMarket } from '@/lib/market'
import type { ModelableItem, ModelableSortKey, ModelableVerdictFilter } from '@/lib/types'
import { cn } from '@/lib/utils'
import { AnimatePresence, SkeletonSwap, Stagger } from '@/lib/motion'

const ORDENS: { value: ModelableSortKey; label: string }[] = [
  { value: 'modeling', label: 'Maior nota de modelagem' },
  { value: 'score', label: 'Maior nota do criativo' },
  { value: 'days', label: 'Mais tempo no ar' },
  { value: 'newest', label: 'Mais recentes' },
]

const NOTAS_MINIMAS = [0, 40, 55, 65]

/** Filtros da tela, guardados na URL (ver `useUrlFilters`). */
const FILTROS_PADRAO = { q: '', oferta: '', formato: '', nota: 0, dias: 0, visto: 7, veredito: '', prontos: false, ordem: 'modeling', pagina: 1 }
/** Há quantos dias, no máximo, a coleta viu o anúncio no ar. 0 = inclui os não confirmados. */
const VISTO_OPCOES = [
  { value: 2, label: 'Visto nos últimos 2 dias' },
  { value: 7, label: 'Visto nos últimos 7 dias' },
  { value: 30, label: 'Visto nos últimos 30 dias' },
  { value: 0, label: 'Qualquer data (inclui não confirmados)' },
]
const DIAS_MINIMOS = [0, 7, 14, 30]

/** Vazio (padrão) mostra todo tipo de anúncio; o selo do cartão diz o veredito de cada um. */
const VEREDITOS: { value: ModelableVerdictFilter; label: string }[] = [
  { value: '', label: 'Todos os vereditos' },
  { value: 'pode', label: 'Só dá para modelar' },
  { value: 'cuidado', label: 'Só modelar com cuidado' },
  { value: 'nao', label: 'Só não modelar' },
]

function corDaNota(n: number): string {
  if (n >= 75) return 'bg-success'
  if (n >= 50) return 'bg-aviso'
  return 'bg-muted-foreground'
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
              <span className="inline-flex items-center gap-0.5 whitespace-nowrap font-medium text-success">
                <Check weight="bold" className="size-3" aria-hidden="true" />
                Pronto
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
      <div className="mt-1.5 flex flex-wrap items-center gap-1">
        <SeloVeredito veredito={item.verdict} />
        {b.reasons.slice(0, 3).map((r) => (
          <span key={r} className="rounded bg-success/10 px-1.5 py-0.5 text-2xs text-success">
            {r}
          </span>
        ))}
        {b.missing.slice(0, 2).map((r) => (
          <span key={r} className="rounded bg-muted px-1.5 py-0.5 text-2xs text-muted-foreground">
            falta: {r}
          </span>
        ))}
      </div>
    </div>
  )
}

/**
 * Cartão da grade com a nota de modelagem no pé. Memorizado: digitar na busca ou marcar outro
 * cartão não redesenha este.
 */
const CartaoParaModelar = memo(function CartaoParaModelar({
  item,
  selected,
  onToggle,
}: {
  item: ModelableItem
  selected: boolean
  onToggle: (id: number) => void
}) {
  return (
    <CreativeCard
      creative={item}
      selected={selected}
      onToggleSelectId={onToggle}
      footer={<NotaDeModelagem item={item} />}
    />
  )
})

function Grade({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn('creative-grid', className)}>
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
  const nomeCheio = useNomeDoMercado(mercado)
  // No meio de uma frase, "em Todos os mercados" fica estranho: sem mercado escolhido, vai em minúsculas.
  const nomeDoMercado = mercado.length === 0 ? 'todos os mercados' : nomeCheio
  const { data: opcoes } = useMetaOptions()
  const [filtros, setFiltros] = useUrlFilters(FILTROS_PADRAO)
  const { q, oferta: offerType, formato: format, nota: minScore, dias: minDays, prontos: ready, pagina: page } = filtros
  // valor estranho na URL cai no padrão de 7 dias
  const seenDays = VISTO_OPCOES.some((o) => o.value === filtros.visto) ? filtros.visto : 7
  const sort = filtros.ordem as ModelableSortKey
  // valor estranho na URL cai no padrão (a API recusaria com erro)
  const verdict = (VEREDITOS.some((v) => v.value === filtros.veredito) ? filtros.veredito : '') as ModelableVerdictFilter
  const [texto, setTexto] = useState(q)
  const [selecionados, setSelecionados] = useState<Set<number>>(new Set())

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

  const { data, isPending, isError, error, refetch, isPlaceholderData } = useModelable({
    country: mercado,
    offerType,
    format,
    q,
    minScore,
    minDays,
    seenDays,
    ready,
    verdict,
    sort,
    page,
  })

  const alternar = useCallback((id: number) => {
    setSelecionados((atual) => {
      const novo = new Set(atual)
      if (novo.has(id)) novo.delete(id)
      else novo.add(id)
      return novo
    })
  }, [])

  function irPara(p: number) {
    setFiltros({ pagina: p })
    document.querySelector('main')?.scrollTo({ top: 0 })
  }

  const temFiltro =
    q !== '' || offerType !== '' || format !== '' || minScore > 0 || minDays > 0 || seenDays !== 7 || verdict !== '' || ready
  const formatos = opcoes?.formats ?? []

  return (
    <div>
      <PageHeader
        title="Para modelar"
        description="Criativos com alta chance de vender e que já têm material para você modelar: vídeo arquivado, transcrição, anatomia e página de venda. Um criativo por produto."
      />

      <div className="pilha-de-secoes">
      <Secao tom="filtros" compacta aria-label="Buscar e filtrar criativos">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Tabs
          value={ready ? 'prontos' : 'todos'}
          onValueChange={(v) => {
            setFiltros({ prontos: v === 'prontos', pagina: 1 })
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
              setFiltros({ q: '', oferta: '', formato: '', nota: 0, dias: 0, visto: 7, veredito: '', prontos: false, pagina: 1 })
            }}
          >
            Limpar filtros
          </Button>
        ) : null}
      </div>

      <FilterDisclosure label="Buscar e filtrar criativos" count={[q, offerType, format, minScore, minDays, verdict, seenDays !== 7].filter(Boolean).length}>
      <div className="filter-primary">
        <div className="relative min-w-[14rem] flex-1">
          <MagnifyingGlass
            weight="duotone"
            className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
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
            setFiltros({ oferta: e.target.value, pagina: 1 })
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
            setFiltros({ formato: e.target.value, pagina: 1 })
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
            setFiltros({ nota: Number(e.target.value), pagina: 1 })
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
            setFiltros({ dias: Number(e.target.value), pagina: 1 })
          }}
        >
          {DIAS_MINIMOS.map((n) => (
            <option key={n} value={n}>
              {n === 0 ? 'Qualquer tempo no ar' : `${n} dias no ar ou mais`}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Última vez que a coleta viu o anúncio no ar"
          value={String(seenDays)}
          onChange={(e) => {
            setFiltros({ visto: Number(e.target.value), pagina: 1 })
          }}
        >
          {VISTO_OPCOES.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Veredito de modelagem"
          value={verdict}
          onChange={(e) => {
            setFiltros({ veredito: e.target.value, pagina: 1 })
          }}
        >
          {VEREDITOS.map((v) => (
            <option key={v.value} value={v.value}>
              {v.label}
            </option>
          ))}
        </Select>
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
      </div>

      </FilterDisclosure>
      </Secao>

      <Secao
        tom="destaque"
        titulo={ready ? 'Prontos para modelar agora' : 'Prontos para virar roteiro'}
        icone={<MagicWand size={18} />}
        contagem={data ? `${formatNumber(data.total)} ${data.total === 1 ? 'criativo' : 'criativos'}` : undefined}
        descricao={
          data && data.items.length > 0 ? (
            <>
              Em {nomeDoMercado}
              {ready
                ? ', com vídeo arquivado e transcrito'
                : ` · ${formatNumber(data.ready_total)} já ${data.ready_total === 1 ? 'pronto' : 'prontos'} (vídeo + transcrição)`}
              . Marque os cartões para arquivar vídeos ou transcrever em lote.
            </>
          ) : undefined
        }
      >
      {data && seenDays > 0 && (data.unconfirmed_total ?? 0) > 0 ? (
        <p className="mb-3 flex flex-wrap items-center gap-x-2 gap-y-1 rounded-md border border-border bg-muted/40 px-3 py-2 text-sm text-muted-foreground">
          <span>
            Só aparecem anúncios que a coleta viu no ar nos últimos {seenDays} dias.{' '}
            {formatNumber(data.unconfirmed_total ?? 0)}{' '}
            {data.unconfirmed_total === 1 ? 'ficou de fora por não ter sido conferido' : 'ficaram de fora por não terem sido conferidos'}{' '}
            nesse prazo (podem já ter saído do ar).
          </span>
          <Button variant="link" size="sm" className="h-auto p-0" onClick={() => setFiltros({ visto: 0, pagina: 1 })}>
            Mostrar também
          </Button>
        </p>
      ) : null}
      {data && seenDays === 0 ? (
        <p className="mb-3 rounded-md border border-border bg-muted/40 px-3 py-2 text-sm text-muted-foreground">
          Lista sem corte de data: inclui anúncios que a coleta não vê há mais de uma semana e que podem já ter saído do ar.
        </p>
      ) : null}
      <SkeletonSwap
        loading={isPending}
        skeleton={
          <Grade>
            <CreativeCardSkeletonGrid count={12} />
          </Grade>
        }
      >
        {() =>
          isError ? (
            <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
          ) : !data ? null : data.items.length === 0 ? (
            <EmptyState
              icon={MagicWand}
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
              <FilterPending pending={isPlaceholderData}>
                {/* Cascata só na primeira leva e a cada página (key); filtro trocado não reanima. */}
                <Stagger key={data.page} className="creative-grid" itemClassName="grid min-w-0">
                  {data.items.map((item) => (
                    <CartaoParaModelar
                      key={item.id}
                      item={item}
                      selected={selecionados.has(item.id)}
                      onToggle={alternar}
                    />
                  ))}
                </Stagger>
              </FilterPending>
              <Pagination page={data.page} pageSize={MODELABLE_PAGE_SIZE} total={data.total} onChange={irPara} />
            </>
          )
        }
      </SkeletonSwap>
      </Secao>
      </div>

      {/* A barra entra ao selecionar o primeiro e sai ao limpar (a key a mantém a mesma entre seleções). */}
      <AnimatePresence>{selecionados.size > 0 ? <BatchBar key="lote" ids={[...selecionados]} onClear={() => setSelecionados(new Set())} /> : null}</AnimatePresence>
    </div>
  )
}
