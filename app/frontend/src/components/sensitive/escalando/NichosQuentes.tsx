import { Fire, TrendDown, TrendUp } from '@phosphor-icons/react'
import { Skeleton } from '@/components/common/Skeleton'
import { ErroDaVisao } from '@/components/sensitive/Comuns'
import { countryName, formatNumber } from '@/lib/format'
import { GrowBar, staggerDelay } from '@/lib/motion'
import { rotuloNicho } from '@/lib/sensitive'
import { textoCrescimento, type HotNiche } from '@/lib/sensitiveHot'
import { cn } from '@/lib/utils'

/**
 * Faixa "Nichos mais quentes em <país>": cada cartão mostra o calor do nicho e, ao clicar, filtra a
 * lista de ofertas logo abaixo (clicar de novo tira o filtro).
 */

const MAXIMO = 12

function CartaoNicho({
  n,
  ativo,
  indice,
  total,
  onClick,
}: {
  n: HotNiche
  ativo: boolean
  indice: number
  total: number
  onClick: () => void
}) {
  const nome = rotuloNicho(n.niche)
  const cresc = textoCrescimento(n.growth_7d_pct)
  const subindo = (n.growth_7d_pct ?? 0) > 0
  const caindo = (n.growth_7d_pct ?? 0) < 0
  const calor = Math.max(0, Math.min(100, Math.round(n.heat)))

  return (
    <button
      type="button"
      aria-pressed={ativo}
      onClick={onClick}
      title={ativo ? `Tirar o filtro de ${nome}` : `Ver só as ofertas de ${nome}`}
      className={cn(
        'grid min-w-0 content-start gap-2 rounded-lg border bg-card p-3 text-left shadow-sm transition-colors duration-rapida ease-saida focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
        ativo ? 'border-primary bg-primary/5' : 'hover:border-primary/50',
      )}
    >
      <div className="flex min-w-0 items-center justify-between gap-2">
        <span className={cn('truncate text-sm font-semibold', ativo && 'text-primary')}>{nome}</span>
        <span className="shrink-0 text-xs font-semibold tabular-nums" title="Calor do nicho, de 0 a 100">
          {calor}
        </span>
      </div>

      <div
        className="h-1.5 w-full overflow-hidden rounded-full bg-muted"
        role="meter"
        aria-label={`Calor de ${nome}`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={calor}
      >
        <GrowBar value={calor / 100} delay={staggerDelay(indice, total)} className="rounded-full bg-primary" />
      </div>

      <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-2xs text-muted-foreground">
        <div className="flex justify-between gap-1">
          <dt>ofertas</dt>
          <dd className="font-semibold tabular-nums text-foreground">{formatNumber(n.offers)}</dd>
        </div>
        <div className="flex justify-between gap-1">
          <dt>no ar</dt>
          <dd className="font-semibold tabular-nums text-foreground">{formatNumber(n.active_ads)}</dd>
        </div>
        <div className="flex justify-between gap-1">
          <dt>novos 7 dias</dt>
          <dd className="font-semibold tabular-nums text-foreground">{formatNumber(n.new_creatives_7d)}</dd>
        </div>
        <div className="flex justify-between gap-1">
          <dt>crescimento</dt>
          <dd
            className={cn(
              'inline-flex items-center gap-0.5 font-semibold tabular-nums',
              subindo ? 'text-success' : caindo ? 'text-danger' : 'text-foreground',
            )}
          >
            {subindo ? <TrendUp weight="bold" className="size-3" aria-hidden="true" /> : null}
            {caindo ? <TrendDown weight="bold" className="size-3" aria-hidden="true" /> : null}
            {cresc ?? '—'}
          </dd>
        </div>
      </dl>
    </button>
  )
}

export function NichosQuentes({
  pais,
  nichos,
  carregando,
  error,
  onRetry,
  escolhido,
  onEscolher,
}: {
  pais: string
  nichos: HotNiche[] | undefined
  carregando: boolean
  error: unknown
  onRetry: () => void
  /** Nicho que filtra a lista ('' = nenhum). */
  escolhido: string
  onEscolher: (niche: string) => void
}) {
  const lista = (nichos ?? []).slice(0, MAXIMO)

  return (
    <section aria-labelledby="escalando-nichos" className="min-w-0">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h2 id="escalando-nichos" className="flex items-center gap-2 text-base font-semibold">
          <Fire weight="duotone" className="size-5 text-primary" aria-hidden="true" />
          Nichos mais quentes em {countryName(pais)}
        </h2>
        <p className="text-xs text-muted-foreground">
          {escolhido ? 'Clique de novo no nicho para ver todos.' : 'Clique num nicho para ver só as ofertas dele.'}
        </p>
      </div>

      {carregando && !nichos ? (
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" role="status" aria-label="Carregando os nichos…">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-28 rounded-lg" />
          ))}
        </div>
      ) : error && !nichos ? (
        <ErroDaVisao error={error} onRetry={onRetry} oQue="os nichos que estão escalando" />
      ) : lista.length === 0 ? (
        <p className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">
          Ainda não há nicho sensível com anúncio no ar em {countryName(pais)}.
        </p>
      ) : (
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {lista.map((n, i) => (
            <CartaoNicho
              key={n.niche}
              n={n}
              ativo={escolhido === n.niche}
              indice={i}
              total={lista.length}
              onClick={() => onEscolher(escolhido === n.niche ? '' : n.niche)}
            />
          ))}
        </div>
      )}
    </section>
  )
}
