import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Heart, Package } from '@phosphor-icons/react'
import { Skeleton, SkeletonBlock } from '@/components/common/Skeleton'
import { CategoryTag, OpportunityChip } from '@/components/opportunity/OpportunityChip'
import { SELO_ICONES } from '@/components/creative/BadgeSelo'
import { useEnsureThumb } from '@/hooks/useEnsureThumbs'
import { FunnelTags } from './FunnelTags'
import { Thermometer } from './Thermometer'
import { nomeDaCategoria } from '@/lib/categories'
import { formatPrice, SEM_DADO } from '@/lib/format'
import { SELOS } from '@/lib/selos'
import { nomeDoProduto } from '@/lib/products'
import type { ProductCard } from '@/lib/types'
import { cn } from '@/lib/utils'

function plural(n: number | null, um: string, varios: string) {
  if (n === null || n === undefined) return `${SEM_DADO} (${varios})`
  return `${n} ${n === 1 ? um : varios}`
}

/**
 * Imagem do produto. Sem imagem própria, usa a miniatura do criativo principal (`creativeId`),
 * pedida sob demanda quando aparece na tela, com brilho enquanto chega. Se faltar ou falhar,
 * bloco neutro com ícone (nunca a imagem quebrada).
 */
export function ProductImage({
  src: srcProduto,
  alt,
  className,
  creativeId,
  thumbUrl,
}: {
  src: string | null | undefined
  alt: string
  className?: string
  /** Criativo principal do produto, para usar a miniatura dele quando o produto não tem imagem. */
  creativeId?: number | null
  /** Miniatura do criativo principal que a lista já trouxe. */
  thumbUrl?: string | null
}) {
  const { ref, src: srcMiniatura, estado } = useEnsureThumb(srcProduto ? null : creativeId, srcProduto ? null : thumbUrl)
  const src = srcProduto || srcMiniatura
  const carregando = !src && !!creativeId && estado === 'carregando'
  const [falhou, setFalhou] = useState(false)
  const [anterior, setAnterior] = useState(src)
  if (src !== anterior) {
    setAnterior(src)
    setFalhou(false)
  }
  return (
    <div ref={ref} className={cn('flex shrink-0 items-center justify-center overflow-hidden rounded-md bg-muted', className)}>
      {src && !falhou ? (
        <img src={src} alt={alt} loading="lazy" decoding="async" onError={() => setFalhou(true)} className="size-full object-cover" />
      ) : carregando ? (
        <Skeleton className="size-full rounded-none" title="Carregando a imagem…" />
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
  const categoria = nomeDaCategoria(p.category)
  const oportunidade = typeof p.opportunity === 'number' ? p.opportunity : null

  return (
    <div className="cartao-elevavel flex h-full flex-col gap-3 rounded-lg border bg-card p-3 shadow-sm hover:border-primary/60">
      <Link
        to={`/produtos/${p.id}`}
        className="flex gap-3 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <ProductImage
          src={p.image_url}
          creativeId={topo[0]?.id}
          thumbUrl={topo[0]?.thumb_url}
          alt={nome}
          className="size-16"
        />
        <div className="min-w-0 flex-1">
          <div className="flex items-start gap-1">
            <h2 className="line-clamp-2 min-w-0 flex-1 text-sm font-semibold leading-snug">{nome}</h2>
            {p.favorite ? <Heart weight="fill" className="mt-0.5 size-3.5 shrink-0 text-favorito" aria-label="Favorito" /> : null}
          </div>
          {p.title?.trim() || !p.domain ? (
            <p className="truncate text-corpo text-muted-foreground">{p.domain ?? 'domínio desconhecido'}</p>
          ) : null}
          <p className="mt-0.5 text-sm font-medium tabular-nums">
            {p.price !== null && p.price !== undefined ? (
              formatPrice(p.price, p.currency)
            ) : (
              <span className="text-corpo font-normal text-muted-foreground">preço: {SEM_DADO}</span>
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

      <p className="text-corpo tabular-nums text-muted-foreground">
        {plural(p.active_creatives, 'criativo', 'criativos')} · {plural(p.active_ads, 'anúncio', 'anúncios')} ·{' '}
        {plural(p.pages_count, 'página', 'páginas')}
      </p>

      {categoria || oportunidade !== null ? (
        <p className="flex min-w-0 flex-wrap items-center gap-1">
          <OpportunityChip value={oportunidade} />
          <CategoryTag label={categoria} />
        </p>
      ) : null}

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
                  <MiniaturaDoTopo id={c.id} src={c.thumb_url} />
                  {c.score !== null && c.score !== undefined ? (
                    <span className="absolute bottom-1 left-1 rounded bg-black/70 px-1 py-0.5 text-2xs font-semibold tabular-nums text-white">
                      Nota {Math.round(c.score)}
                    </span>
                  ) : null}
                  {c.badge && c.badge in SELO_ICONES ? (
                    <SeloMiudo badge={c.badge} />
                  ) : null}
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="rounded-md border border-dashed px-2 py-3 text-center text-corpo text-muted-foreground">
            Nenhum criativo com miniatura ainda.
          </p>
        )}
      </div>
    </div>
  )
}

/** Miniatura de um dos melhores criativos do cartão, pedida sob demanda se ainda não existe. */
function MiniaturaDoTopo({ id, src: srcLista }: { id: number; src: string | null | undefined }) {
  const { ref, src, estado } = useEnsureThumb(id, srcLista)
  const [falhou, setFalhou] = useState(false)
  if (src && !falhou) {
    return (
      <img
        src={src}
        alt={`Criativo ${id}`}
        loading="lazy"
        decoding="async"
        onError={() => setFalhou(true)}
        className="size-full object-cover transition-transform duration-layout ease-saida group-hover:scale-105"
      />
    )
  }
  return estado === 'carregando' && !falhou ? (
    <div ref={ref} className="size-full">
      <Skeleton className="size-full rounded-none" />
    </div>
  ) : (
    <div ref={ref} className="size-full" />
  )
}

/** Ícone do selo no canto da miniatura (antes era um emoji). O nome do selo fica no `title` do link. */
function SeloMiudo({ badge }: { badge: keyof typeof SELO_ICONES }) {
  const Icone = SELO_ICONES[badge]
  return (
    <span
      className="absolute right-1 top-1 flex size-5 items-center justify-center rounded-full bg-black/65 text-white"
      aria-hidden="true"
    >
      <Icone weight="bold" className="size-3" />
    </span>
  )
}

/** Esqueleto com a mesma forma do cartão (variante `produto` do `SkeletonBlock`). */
export function ProductCardSkeletonGrid({ count = 8 }: { count?: number }) {
  return <SkeletonBlock variant="produto" count={count} label="Carregando os produtos…" />
}
