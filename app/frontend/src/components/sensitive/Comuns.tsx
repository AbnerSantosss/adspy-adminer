import type { ReactNode } from 'react'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton, SkeletonInline } from '@/components/common/Skeleton'
import { FilterPendingBar } from '@/components/feedback/FilterPending'
import { ApiError } from '@/lib/api'
import { formatDate, formatNumber } from '@/lib/format'
import { cn } from '@/lib/utils'

/**
 * Pedaços repetidos das visões da tela de nichos sensíveis: erro (com o caso "rota ainda não
 * existe"), linha do total, número com rótulo e esqueleto de lista. Ver [[plano-v5-nichos-sensiveis]].
 */

/** Erro de uma visão. 404 = o servidor ainda não tem esta parte (atualizar o servidor). */
export function ErroDaVisao({
  error,
  onRetry,
  oQue,
  action,
}: {
  error: unknown
  onRetry: () => void
  /** "a lista de ofertas", "a cobertura"... */
  oQue: string
  action?: ReactNode
}) {
  const semRota = error instanceof ApiError && error.status === 404
  return (
    <ErrorState
      error={error}
      message={semRota ? `O servidor ainda não tem ${oQue}. Atualize o servidor e tente de novo.` : undefined}
      onRetry={onRetry}
      action={action}
    />
  )
}

/** "1.234 criativos" com o aviso de filtro aplicando e o que vier à direita. */
export function LinhaDoTotal({
  total,
  singular,
  plural,
  pendente,
  children,
}: {
  total: number | undefined
  singular: string
  plural: string
  pendente?: boolean
  children?: ReactNode
}) {
  return (
    <div className="mb-3 flex min-w-0 flex-wrap items-center justify-between gap-2">
      <div className="flex min-w-0 items-center gap-3">
        <p className="text-sm text-muted-foreground" aria-live="polite">
          {typeof total === 'number' ? (
            <>
              <span className="font-semibold tabular-nums text-foreground">{formatNumber(total)}</span>{' '}
              {total === 1 ? singular : plural}
            </>
          ) : (
            <SkeletonInline className="w-28" />
          )}
        </p>
        <FilterPendingBar pending={!!pendente} />
      </div>
      {children}
    </div>
  )
}

/** Número com rótulo embaixo (cartões de oferta, anunciante, ângulo). */
export function Numero({
  rotulo,
  valor,
  title,
  className,
}: {
  rotulo: string
  valor: ReactNode
  title?: string
  className?: string
}) {
  return (
    <div className={cn('min-w-0', className)} title={title}>
      <p className="text-sm font-semibold tabular-nums leading-tight">{valor}</p>
      <p className="truncate text-2xs text-muted-foreground">{rotulo}</p>
    </div>
  )
}

/** Esqueleto de lista de cartões em linha. */
export function EsqueletoDeLinhas({ count = 6, rotulo = 'Carregando…' }: { count?: number; rotulo?: string }) {
  return (
    <div className="grid gap-3" role="status" aria-label={rotulo}>
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="flex gap-3 rounded-lg border bg-card p-3">
          <Skeleton className="size-16 shrink-0 rounded-md" />
          <div className="grid flex-1 content-start gap-2">
            <Skeleton className="h-4 w-1/2" />
            <Skeleton className="h-3 w-3/4" />
            <Skeleton className="h-3 w-1/3" />
          </div>
        </div>
      ))}
    </div>
  )
}

const TONS_ETIQUETA = {
  neutro: 'border-border bg-muted/40 text-muted-foreground',
  primario: 'border-primary/30 bg-primary/10 text-primary',
  aviso: 'border-warning/30 bg-warning-bg text-warning',
  perigo: 'border-perigo/30 bg-perigo/10 text-perigo',
  info: 'border-info/30 bg-info-bg text-info',
  sucesso: 'border-success/30 bg-success-bg text-success',
} as const

/** Etiqueta pequena (nicho, funil, checkout, "cloaker"...). */
export function Etiqueta({
  tom = 'neutro',
  title,
  icone,
  children,
  className,
}: {
  tom?: keyof typeof TONS_ETIQUETA
  title?: string
  icone?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <span
      title={title}
      className={cn(
        'inline-flex max-w-full items-center gap-1 truncate whitespace-nowrap rounded-full border px-2 py-0.5 text-2xs font-medium',
        TONS_ETIQUETA[tom],
        className,
      )}
    >
      {icone}
      {children}
    </span>
  )
}

/** O que `TextoDoAtraso` precisa: serve para um ângulo (nichos sensíveis) e para um produto. */
export interface DadosDoAtraso {
  gap_days: number | null
  home_creatives: number
  abroad_creatives?: number
  abroad_first_seen: string | null
}

/** Uma frase sobre quando o Brasil começou em relação a lá fora. */
export function TextoDoAtraso({ g }: { g: DadosDoAtraso }) {
  // sem anúncio no Brasil, `gap_days` conta há quanto tempo roda lá fora: não é atraso de chegada
  if (g.home_creatives === 0) {
    return (
      <span>
        Ainda não apareceu no Brasil
        {g.abroad_first_seen ? `; lá fora desde ${formatDate(g.abroad_first_seen)}` : ''}.
      </span>
    )
  }
  if (g.gap_days === null) {
    if (g.abroad_creatives === 0) return <span>Só aparece no Brasil: nenhum anúncio visto em outro país.</span>
    return null
  }
  const dias = Math.abs(g.gap_days)
  const plural = dias === 1 ? 'dia' : 'dias'
  if (g.gap_days > 0) return <span>Chegou ao Brasil {formatNumber(dias)} {plural} depois de aparecer lá fora.</span>
  if (g.gap_days < 0) return <span>O Brasil saiu na frente por {formatNumber(dias)} {plural}.</span>
  return <span>Apareceu no Brasil e lá fora na mesma época.</span>
}

/** Um lado da comparação (lá fora ou Brasil): anúncios no ar, criativos e anunciantes. */
export function Lado({
  titulo,
  anuncios,
  criativos,
  anunciantes,
  desde,
  children,
}: {
  titulo: string
  anuncios: number
  criativos: number
  anunciantes: number
  desde: string | null
  children?: ReactNode
}) {
  return (
    <section className="grid min-w-0 content-start gap-2 rounded-md bg-muted/40 p-2.5">
      <div className="flex min-w-0 flex-wrap items-center justify-between gap-1">
        <h4 className="text-xs font-semibold">{titulo}</h4>
        {desde ? <span className="text-2xs text-muted-foreground">desde {formatDate(desde)}</span> : null}
      </div>
      <div className="grid grid-cols-3 gap-2">
        <Numero rotulo="no ar" valor={formatNumber(anuncios)} title="Anúncios ativos" />
        <Numero rotulo="criativos" valor={formatNumber(criativos)} />
        <Numero rotulo="anunciantes" valor={formatNumber(anunciantes)} />
      </div>
      {children}
    </section>
  )
}
