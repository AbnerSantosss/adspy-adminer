import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { CalendarDays, ExternalLink, Eye, Film, Repeat2, ThumbsUp, TrendingUp, Users } from 'lucide-react'
import { FunnelTags } from '@/components/product/FunnelTags'
import { Thermometer } from '@/components/product/Thermometer'
import { BadgeSelo } from './BadgeSelo'
import { Checkbox } from '@/components/ui/checkbox'
import { CreativeMenu, FavoriteButton } from './CreativeActions'
import { CreativeThumb } from './CreativeThumb'
import { ScoreBar } from './ScoreBar'
import { countryFlag, formatCompact, formatDayMonth, formatMoney, SEM_DADO } from '@/lib/format'
import type { CreativeListItem } from '@/lib/types'
import { cn } from '@/lib/utils'

function plural(n: number, um: string, varios: string) {
  return `${n} ${n === 1 ? um : varios}`
}

function Dado({
  icon: Icon,
  valor,
  rotuloSemDado,
}: {
  icon: typeof CalendarDays
  valor: string | null
  rotuloSemDado: string
}) {
  return (
    <span className={cn('inline-flex items-center gap-1', valor === null && 'text-muted-foreground/70')}>
      <Icon className="size-3.5 shrink-0" />
      {valor ?? `${rotuloSemDado}: ${SEM_DADO}`}
    </span>
  )
}

/** Domínio de um endereço, sem o www. null se o endereço não for válido. */
function dominioDe(url: string | null | undefined): string | null {
  if (!url) return null
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return null
  }
}

/** Crescimento medido entre duas coletas. null = ainda não há duas fotos para comparar. */
function textoDeCrescimento(c: CreativeListItem): string | null {
  if (typeof c.growth_7d_pct === 'number' && c.growth_7d_pct > 0)
    return `+${Math.round(c.growth_7d_pct)}% de variações em 7 dias`
  if (typeof c.growth_72h_delta === 'number' && c.growth_72h_delta > 0)
    return `+${plural(c.growth_72h_delta, 'variação', 'variações')} em 72 horas`
  return null
}

interface CreativeCardProps {
  creative: CreativeListItem
  /** Quando informado, o cartão mostra uma caixa de seleção (ações em lote). */
  selected?: boolean
  onToggleSelect?: () => void
  /** Faixa extra no pé do cartão (a aba Para modelar põe a nota de modelagem aqui). */
  footer?: ReactNode
}

export function CreativeCard({ creative: c, selected = false, onToggleSelect, footer }: CreativeCardProps) {
  const texto = c.body_text || c.title || ''
  const pausadoEm = c.ended_at ?? c.last_seen_at ?? null
  const paises = c.countries ?? []
  const produto = c.product
  const crescimento = textoDeCrescimento(c)
  const curtidas = c.page?.like_count
  const dominio = dominioDe(c.landing_url) ?? produto?.domain ?? null
  const variosPrecos = !!c.price_note

  return (
    <div
      className={cn(
        'creative-card relative flex h-full flex-col rounded-lg border bg-card shadow-sm transition-colors hover:border-primary/60',
        selected && 'border-primary ring-1 ring-primary',
      )}
    >
    <Link
      to={`/criativos/${c.id}`}
      className="group flex flex-1 flex-col gap-2 rounded-lg p-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <div className={cn('creative-advertiser', onToggleSelect && 'pl-7')}>
        <span className="advertiser-avatar" aria-hidden="true">{(c.page?.name ?? 'A').slice(0, 1).toUpperCase()}</span>
        <span className="min-w-0"><strong>{c.page?.name ?? 'Anunciante'}</strong><small>{c.is_active ? 'Anúncio ativo' : 'Anúncio pausado'}</small></span>
      </div>
      <div className="flex min-h-7 flex-wrap items-center gap-2">
        {c.badge ? (
          <BadgeSelo
            badge={c.badge}
            days={c.days_active}
            variations={c.active_ads}
            rule={c.score_breakdown?.badge_rule}
          />
        ) : (
          <span className="text-xs text-muted-foreground">Sem selo ainda</span>
        )}
        {c.not_champion ? (
          <span className="text-2xs text-muted-foreground" title="Você marcou este criativo como não campeão">
            · não é campeão
          </span>
        ) : null}
      </div>

      <div className="relative">
        <CreativeThumb
          src={c.thumb_url}
          format={c.display_format}
          alt={texto ? texto.slice(0, 80) : `Criativo ${c.id}`}
          muted={!c.is_active}
          className="creative-thumb"
        />
        {c.has_video ? (
          <span
            className="absolute bottom-2 right-2 flex size-6 items-center justify-center rounded-full bg-black/70 text-white"
            title="Vídeo arquivado no seu computador"
          >
            <Film className="size-3.5" aria-label="Vídeo arquivado" />
          </span>
        ) : null}
        {!c.is_active ? (
          <span className="absolute bottom-2 left-2 rounded bg-black/70 px-1.5 py-0.5 text-2xs font-medium text-white">
            {pausadoEm ? `Pausado em ${formatDayMonth(pausadoEm)}` : 'Pausado'}
          </span>
        ) : null}
      </div>

      <ScoreBar score={c.score} creativeId={c.id} breakdown={c.score_breakdown} confidence={c.confidence} />

      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
        <Dado
          icon={CalendarDays}
          valor={c.days_active === null || c.days_active === undefined ? null : plural(c.days_active, 'dia', 'dias')}
          rotuloSemDado="dias"
        />
        <Dado
          icon={Repeat2}
          valor={c.active_ads === null || c.active_ads === undefined ? null : plural(c.active_ads, 'variação', 'variações')}
          rotuloSemDado="variações"
        />
        <Dado
          icon={Users}
          valor={c.replicas === null || c.replicas === undefined ? null : plural(c.replicas, 'página', 'páginas')}
          rotuloSemDado="páginas"
        />
        {paises.length ? (
          <span title={paises.join(', ')}>
            {paises.slice(0, 3).map(countryFlag).join(' ')}
            {paises.length > 3 ? ` +${paises.length - 3}` : ''}
          </span>
        ) : null}
      </div>

      {crescimento || c.impressions_text || typeof curtidas === 'number' ? (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          {crescimento ? (
            <span className="inline-flex items-center gap-1 font-medium text-emerald-700 dark:text-emerald-400">
              <TrendingUp className="size-3.5 shrink-0" />
              {crescimento}
            </span>
          ) : null}
          {c.impressions_text ? (
            <span className="inline-flex items-center gap-1" title="Faixa de impressões publicada pela Meta. Não é estimativa do sistema.">
              <Eye className="size-3.5 shrink-0" />
              {c.impressions_text} impressões
            </span>
          ) : null}
          {typeof curtidas === 'number' ? (
            <span className="inline-flex items-center gap-1" title="Curtidas da página que anuncia">
              <ThumbsUp className="size-3.5 shrink-0" />
              {formatCompact(curtidas)}
            </span>
          ) : null}
        </div>
      ) : null}

      {texto ? (
        <p className="line-clamp-2 text-sm leading-snug">{texto}</p>
      ) : (
        <p className="text-sm text-muted-foreground">Anúncio sem texto</p>
      )}

      <FunnelTags funnel={c.funnel} fallbackCheckout={produto?.checkout} />

      {produto && produto.temperature !== null && produto.temperature !== undefined ? (
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <span className="shrink-0">Produto:</span>
          <Thermometer temperature={produto.temperature} hideLabel className="w-28" />
        </div>
      ) : null}

      <div className="mt-auto flex flex-col gap-0.5 text-xs text-muted-foreground">
        <span className="truncate">
          {c.page?.name ?? 'Página desconhecida'}
        </span>
        {produto && (produto.price !== null || produto.checkout || variosPrecos) ? (
          <span className="truncate">
            {[
              variosPrecos
                ? 'vários preços'
                : produto.price !== null && produto.price !== undefined
                  ? formatMoney(produto.price, produto.currency)
                  : null,
              produto.checkout,
            ]
              .filter(Boolean)
              .join(' · ')}
          </span>
        ) : null}
      </div>
    </Link>
      {c.landing_url ? (
        <a
          href={c.landing_url}
          target="_blank"
          rel="noopener noreferrer"
          title={`Abrir a página de venda em outra aba: ${c.landing_url}`}
          className="mx-3 mb-3 inline-flex min-w-0 items-center gap-1.5 rounded-md border px-2 py-1.5 text-xs font-medium hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ExternalLink className="size-3.5 shrink-0" />
          <span className="truncate">{dominio ?? 'Abrir página de venda'}</span>
        </a>
      ) : dominio ? (
        <span className="mx-3 mb-3 truncate text-xs text-muted-foreground">{dominio}</span>
      ) : null}
      {footer}
      {onToggleSelect ? (
        <div className="absolute left-3 top-4">
          <Checkbox
            checked={selected}
            onChange={onToggleSelect}
            aria-label={`Selecionar o criativo ${c.id}`}
            className="size-5"
          />
        </div>
      ) : null}
      <div className="absolute right-2 top-4 flex items-center">
        <FavoriteButton id={c.id} favorite={c.favorite} />
        <CreativeMenu id={c.id} notChampion={!!c.not_champion} />
      </div>
    </div>
  )
}

export function CreativeCardSkeletonGrid({ count = 12 }: { count?: number }) {
  return (
    <>
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="flex flex-col gap-2 rounded-lg border bg-card p-3">
          <div className="h-5 w-24 animate-pulse rounded-full bg-muted" />
          <div className="aspect-[4/5] w-full animate-pulse rounded-md bg-muted" />
          <div className="h-3 w-full animate-pulse rounded bg-muted" />
          <div className="h-3 w-2/3 animate-pulse rounded bg-muted" />
          <div className="h-8 w-full animate-pulse rounded bg-muted" />
        </div>
      ))}
    </>
  )
}
