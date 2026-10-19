import { Target } from '@phosphor-icons/react'
import { faixaDaNota } from '@/lib/motion'
import { cn } from '@/lib/utils'

const TOM = {
  alta: 'border-success/30 bg-success-bg text-success',
  media: 'border-warning/30 bg-warning-bg text-warning',
  baixa: 'border-border bg-muted text-muted-foreground',
} as const

/**
 * Etiqueta "Oportunidade 62" para os cartões. Verde a partir de 70 (modelar), amarelo de 50
 * a 69 (validar), neutro abaixo. Sem nota, não aparece.
 */
export function OpportunityChip({ value, className }: { value: number | null | undefined; className?: string }) {
  if (value === null || value === undefined || Number.isNaN(value)) return null
  const nota = Math.round(value)
  const faixa = faixaDaNota(nota)
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1 rounded-full border px-1.5 text-2xs font-semibold leading-5 tabular-nums',
        TOM[faixa],
        className,
      )}
      title="Nota de oportunidade (0 a 100): 70 ou mais pede modelar; 50 a 69, validar antes."
    >
      <Target weight="bold" className="size-3" aria-hidden="true" />
      Oportunidade {nota}
    </span>
  )
}

/** Etiqueta da categoria do produto (texto neutro). */
export function CategoryTag({ label, className }: { label: string | null | undefined; className?: string }) {
  if (!label) return null
  return (
    <span
      className={cn('max-w-full truncate rounded-full border bg-muted/40 px-1.5 text-2xs leading-5 text-muted-foreground', className)}
      title={`Categoria: ${label}`}
    >
      {label}
    </span>
  )
}
