import { Link } from 'react-router-dom'
import { ArrowRight } from '@phosphor-icons/react'
import { BadgeSelo } from './BadgeSelo'
import { CreativeThumb } from './CreativeThumb'
import { useAdvertiserSheet } from '@/lib/advertiserSheet'
import { formatNumber } from '@/lib/format'
import type { CreativeListItem } from '@/lib/types'

interface CompactCreativeCardProps {
  creative: CreativeListItem
  /** Para os "escalados": variações antes e depois. */
  fromTo?: { from: number | null; to: number | null } | null
  /** Esconde o nome do anunciante (quando a lista inteira é da mesma página). */
  hideAdvertiser?: boolean
}

/** Cartão pequeno para as colunas de novidades do concorrente. */
export function CompactCreativeCard({ creative: c, fromTo, hideAdvertiser }: CompactCreativeCardProps) {
  const texto = c.body_text || c.title || 'Anúncio sem texto'
  const pagina = c.page
  const abrirAnunciante = useAdvertiserSheet()
  return (
    <Link
      to={`/criativos/${c.id}`}
      // Press curto como o dos cartões da grade (`--escala-press`, que vira 1 com movimento reduzido).
      className="flex gap-3 rounded-lg border bg-card p-2.5 transition-[border-color,transform] duration-rapida ease-saida hover:border-primary/60 active:scale-[var(--escala-press)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <CreativeThumb
        src={c.thumb_url}
        creativeId={c.id}
        format={c.display_format}
        alt={texto.slice(0, 60)}
        muted={!c.is_active}
        className="w-16 shrink-0"
      />
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-1.5">
          <BadgeSelo badge={c.badge} days={c.days_active} variations={c.active_ads} />
          {c.score !== null && c.score !== undefined ? (
            <span className="text-xs font-semibold">Nota {Math.round(c.score)}</span>
          ) : null}
        </div>
        {pagina && !hideAdvertiser ? (
          // Fica dentro do link do cartão, por isso o clique não deixa o link navegar.
          <button
            type="button"
            title={`Ver mais anúncios de ${pagina.name}`}
            onClick={(e) => {
              e.preventDefault()
              e.stopPropagation()
              abrirAnunciante({ id: pagina.id, name: pagina.name })
            }}
            className="max-w-full self-start truncate rounded-sm text-left text-2xs font-medium text-muted-foreground underline-offset-2 transition-colors duration-rapida ease-saida hover:text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {pagina.name}
          </button>
        ) : null}
        <p className="line-clamp-2 text-xs leading-snug">{texto}</p>
        <p className="mt-auto flex flex-wrap items-center gap-x-2 text-2xs text-muted-foreground">
          {fromTo ? (
            <span className="inline-flex items-center gap-1 font-semibold text-foreground">
              {formatNumber(fromTo.from)}
              <ArrowRight weight="bold" className="size-3" aria-hidden="true" />
              {formatNumber(fromTo.to)} variações
            </span>
          ) : c.active_ads !== null && c.active_ads !== undefined ? (
            <span>
              {c.active_ads} {c.active_ads === 1 ? 'variação' : 'variações'}
            </span>
          ) : null}
          {c.days_active !== null && c.days_active !== undefined ? (
            <span>
              {c.days_active} {c.days_active === 1 ? 'dia' : 'dias'}
            </span>
          ) : null}
        </p>
      </div>
    </Link>
  )
}
