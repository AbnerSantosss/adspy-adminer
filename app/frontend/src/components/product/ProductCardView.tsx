import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Heart, Package } from '@phosphor-icons/react'
import { FunnelTags } from './FunnelTags'
import { Thermometer } from './Thermometer'
import { formatPrice, SEM_DADO } from '@/lib/format'
import { SELOS } from '@/lib/selos'
import { nomeDoProduto } from '@/lib/products'
import type { ProductCard } from '@/lib/types'
import { cn } from '@/lib/utils'

function plural(n: number | null, um: string, varios: string) {
  if (n === null || n === undefined) return `${SEM_DADO} (${varios})`
  return `${n} ${n === 1 ? um : varios}`
}

/** Imagem do produto; se faltar ou falhar, bloco neutro com ícone (nunca a imagem quebrada). */
export function ProductImage({ src, alt, className }: { src: string | null | undefined; alt: string; className?: string }) {
  const [falhou, setFalhou] = useState(false)
  const [anterior, setAnterior] = useState(src)
  if (src !== anterior) {
    setAnterior(src)
    setFalhou(false)
  }
  return (
    <div className={cn('flex shrink-0 items-center justify-center overflow-hidden rounded-md bg-muted', className)}>
      {src && !falhou ? (
        <img src={src} alt={alt} loading="lazy" onError={() => setFalhou(true)} className="size-full object-cover" />
      ) : (
        <Package weight="duotone" className="size-1/2 text-muted-foreground" aria-label="Produto sem imagem" />
      )}
    </div>
  )
}


/** Cartão da tela Quentes. */
export function ProductCardView({ product: p }: { product: ProductCard }) {
  const nome = nomeDoProduto(p)
  const topo = (p.top_creatives ?? []).slice(0, 3)

  return (
    <div className="flex h-full flex-col gap-3 rounded-lg border bg-card p-3 shadow-sm transition-colors hover:border-primary/60">
      <Link
        to={`/produtos/${p.id}`}
        className="flex gap-3 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <ProductImage src={p.image_url} alt={nome} className="size-16" />
        <div className="min-w-0 flex-1">
          <div className="flex items-start gap-1">
            <h2 className="line-clamp-2 min-w-0 flex-1 text-sm font-semibold leading-snug">{nome}</h2>
            {p.favorite ? <Heart weight="fill" className="mt-0.5 size-3.5 shrink-0 text-favorito" aria-label="Favorito" /> : null}
          </div>
          {p.title?.trim() || !p.domain ? (
            <p className="truncate text-xs text-muted-foreground">{p.domain ?? 'domínio desconhecido'}</p>
          ) : null}
          <p className="mt-0.5 text-sm font-medium">
            {p.price !== null && p.price !== undefined ? (
              formatPrice(p.price, p.currency)
            ) : (
              <span className="text-xs font-normal text-muted-foreground">preço: {SEM_DADO}</span>
            )}
          </p>
        </div>
      </Link>

      <Thermometer
        temperature={p.temperature}
        band={p.band}
        breakdown={p.temp_breakdown}
        confidence={p.confidence}
      />

      <p className="text-xs text-muted-foreground">
        {plural(p.active_creatives, 'criativo', 'criativos')} · {plural(p.active_ads, 'anúncio', 'anúncios')} ·{' '}
        {plural(p.pages_count, 'página', 'páginas')}
      </p>

      <FunnelTags funnel={p.funnel} />

      <div className="mt-auto">
        {topo.length > 0 ? (
          <ul className="grid grid-cols-3 gap-2" aria-label="Melhores criativos deste produto">
            {topo.map((c) => (
              <li key={c.id}>
                <Link
                  to={`/criativos/${c.id}`}
                  title={c.badge ? `${SELOS[c.badge]?.label ?? ''} · abrir o criativo` : 'Abrir o criativo'}
                  className="group relative block aspect-[4/5] overflow-hidden rounded-md bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {c.thumb_url ? (
                    <img
                      src={c.thumb_url}
                      alt={`Criativo ${c.id}`}
                      loading="lazy"
                      className="size-full object-cover transition-transform group-hover:scale-105"
                    />
                  ) : null}
                  {c.score !== null && c.score !== undefined ? (
                    <span className="absolute bottom-1 left-1 rounded bg-black/70 px-1 py-0.5 text-2xs font-semibold text-white">
                      Nota {Math.round(c.score)}
                    </span>
                  ) : null}
                  {c.badge ? (
                    <span className="absolute right-1 top-1 text-xs drop-shadow" aria-hidden="true">
                      {SELOS[c.badge]?.emoji}
                    </span>
                  ) : null}
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="rounded-md border border-dashed px-2 py-3 text-center text-xs text-muted-foreground">
            Nenhum criativo com miniatura ainda.
          </p>
        )}
      </div>
    </div>
  )
}

export function ProductCardSkeletonGrid({ count = 8 }: { count?: number }) {
  return (
    <>
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="flex flex-col gap-3 rounded-lg border bg-card p-3">
          <div className="flex gap-3">
            <div className="size-16 animate-pulse rounded-md bg-muted" />
            <div className="flex-1 space-y-2">
              <div className="h-4 w-3/4 animate-pulse rounded bg-muted" />
              <div className="h-3 w-1/2 animate-pulse rounded bg-muted" />
            </div>
          </div>
          <div className="h-8 w-full animate-pulse rounded bg-muted" />
          <div className="h-3 w-2/3 animate-pulse rounded bg-muted" />
          <div className="grid grid-cols-3 gap-2">
            {[0, 1, 2].map((j) => (
              <div key={j} className="aspect-[4/5] animate-pulse rounded-md bg-muted" />
            ))}
          </div>
        </div>
      ))}
    </>
  )
}
