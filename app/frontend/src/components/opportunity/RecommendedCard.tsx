import { Link } from 'react-router-dom'
import { Heart, Star, TrendDown, TrendUp } from '@phosphor-icons/react'
import { Skeleton } from '@/components/common/Skeleton'
import { CategoryTag } from '@/components/opportunity/OpportunityChip'
import { BarreirasTags, EvidenciaTag } from '@/components/opportunity/OpportunityScore'
import { VereditoSelo } from '@/components/opportunity/Veredito'
import { ProductImage } from '@/components/product/ProductCardView'
import { categoriaPrioritaria, FAIXAS_OPORTUNIDADE, nomeDaCategoria } from '@/lib/categories'
import { formatMoney, formatPercent, SEM_DADO } from '@/lib/format'
import { ScoreBar, faixaDaNota } from '@/lib/motion'
import type { RecommendedItem } from '@/lib/types'
import { cn } from '@/lib/utils'

const TOM_DA_NOTA = { alta: 'text-success', media: 'text-warning', baixa: 'text-muted-foreground' } as const

function nomeDe(p: RecommendedItem) {
  return p.title?.trim() || p.domain || `Produto ${p.id}`
}

/**
 * Cartão da tela Recomendados: miniatura, categoria, nota com barra, veredito, preço em reais
 * (marcado "estimado" quando o câmbio ou a moeda foram presumidos), CPA máximo, evidência
 * (sinal × venda comprovada) e até dois motivos.
 */
export function RecommendedCard({ item: p }: { item: RecommendedItem }) {
  const nome = nomeDe(p)
  const nota = Math.round(p.opportunity)
  const faixa = faixaDaNota(nota, FAIXAS_OPORTUNIDADE)
  const categoria = p.category_label || nomeDaCategoria(p.category)
  const prioritaria = categoriaPrioritaria(p.category)
  const miniatura = p.main_creative?.thumb_url || p.image_url
  const criativoPrincipal = p.main_creative?.id
  const motivos = [
    ...p.ups.slice(0, 2).map((f) => ({ ...f, sobe: true })),
    ...(p.ups.length < 2 ? p.downs.slice(0, 2 - p.ups.length).map((f) => ({ ...f, sobe: false })) : []),
  ]
  const cpa = p.pricing?.cpa_max ?? null

  return (
    <Link
      to={`/produtos/${p.id}`}
      className="cartao-elevavel flex h-full flex-col gap-3 rounded-lg border bg-card p-3 shadow-sm hover:border-primary/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <div className="flex gap-3">
        <ProductImage src={miniatura} creativeId={criativoPrincipal} alt={nome} className="size-20" />
        <div className="min-w-0 flex-1">
          <div className="flex items-start gap-1">
            <h2 className="line-clamp-2 min-w-0 flex-1 text-sm font-semibold leading-snug">{nome}</h2>
            {p.favorite ? <Heart weight="fill" className="mt-0.5 size-3.5 shrink-0 text-favorito" aria-label="Favorito" /> : null}
          </div>
          {p.title?.trim() ? <p className="truncate text-corpo text-muted-foreground">{p.domain}</p> : null}
          <div className="mt-1 flex flex-wrap items-center gap-1">
            {categoria ? (
              <CategoryTag
                label={categoria}
                className={cn(prioritaria && 'border-primary/40 bg-primary/10 font-medium text-primary')}
              />
            ) : null}
            {prioritaria ? <Star weight="fill" className="size-3.5 text-primary" aria-label="Nicho prioritário" /> : null}
          </div>
        </div>
      </div>

      <div className="grid gap-1.5">
        <div className="flex items-center justify-between gap-2">
          <p className="flex items-baseline gap-1">
            <span className={cn('text-2xl font-semibold leading-none tabular-nums', TOM_DA_NOTA[faixa])}>{nota}</span>
            <span className="text-xs text-muted-foreground">nota de oportunidade</span>
          </p>
          <VereditoSelo verdict={p.verdict?.verdict} label={p.verdict?.label} />
        </div>
        <ScoreBar value={p.opportunity} limites={FAIXAS_OPORTUNIDADE} label="Nota de oportunidade" />
        {p.confidence !== null ? (
          <p className="text-xs text-muted-foreground tabular-nums">Confiança {formatPercent(p.confidence * 100)}</p>
        ) : null}
      </div>

      <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-sm">
        <div className="min-w-0">
          <dt className="text-xs text-muted-foreground">Preço</dt>
          <dd className="flex flex-wrap items-baseline gap-1 font-medium tabular-nums">
            {p.price_brl !== null ? formatMoney(p.price_brl, 'BRL') : <span className="font-normal text-muted-foreground">{SEM_DADO}</span>}
            {p.price_brl !== null && p.price_estimated ? (
              <span className="rounded-full border border-dashed border-estimado/40 bg-estimado-bg px-1.5 text-2xs font-normal text-estimado" title="Câmbio ou moeda presumidos.">
                estimado
              </span>
            ) : null}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="text-xs text-muted-foreground">CPA máximo</dt>
          <dd className={cn('font-medium tabular-nums', cpa !== null && cpa <= 0 && 'text-danger')}>
            {cpa !== null ? formatMoney(cpa, 'BRL') : <span className="font-normal text-muted-foreground">{SEM_DADO}</span>}
          </dd>
        </div>
      </dl>

      <div className="flex flex-wrap gap-1">
        <EvidenciaTag level={p.evidence_level} />
        <BarreirasTags barreiras={p.br_barriers} />
      </div>

      {motivos.length ? (
        <ul className="mt-auto grid gap-1 border-t pt-2 text-sm">
          {motivos.map((f) => (
            <li key={f.key} className="flex items-start gap-1.5">
              {f.sobe ? (
                <TrendUp weight="bold" className="mt-0.5 size-3.5 shrink-0 text-success" aria-label="Subiu a nota" />
              ) : (
                <TrendDown weight="bold" className="mt-0.5 size-3.5 shrink-0 text-danger" aria-label="Baixou a nota" />
              )}
              <span className="line-clamp-2 min-w-0">{f.explain || f.label}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </Link>
  )
}

/** Esqueleto com a forma do cartão de recomendado. */
export function RecommendedCardSkeleton() {
  return (
    <div className="flex h-full flex-col gap-3 rounded-lg border bg-card p-3" aria-hidden="true">
      <div className="flex gap-3">
        <Skeleton className="size-20 shrink-0 rounded-md" />
        <div className="grid flex-1 content-start gap-2">
          <Skeleton className="h-4 w-4/5" />
          <Skeleton className="h-3 w-1/2" />
          <Skeleton className="h-4 w-24 rounded-full" />
        </div>
      </div>
      <div className="flex items-center justify-between">
        <Skeleton className="h-6 w-28" />
        <Skeleton className="h-5 w-20 rounded-full" />
      </div>
      <Skeleton className="h-1.5 w-full rounded-full" />
      <div className="grid grid-cols-2 gap-3">
        <Skeleton className="h-9" />
        <Skeleton className="h-9" />
      </div>
      <div className="flex gap-1">
        <Skeleton className="h-5 w-28 rounded-full" />
        <Skeleton className="h-5 w-20 rounded-full" />
      </div>
      <Skeleton className="h-8 w-full" />
    </div>
  )
}
