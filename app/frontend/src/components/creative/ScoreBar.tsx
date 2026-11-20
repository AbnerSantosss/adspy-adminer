import { ScoreHover } from './ScoreBreakdown'
import { SEM_DADO } from '@/lib/format'
import { GrowBar } from '@/lib/motion'
import type { Confidence, ScoreBreakdownData } from '@/lib/types'
import { cn } from '@/lib/utils'

interface ScoreBarProps {
  score: number | null | undefined
  /** Com o número do criativo, passar o mouse na nota mostra de onde ela veio. */
  creativeId?: number
  breakdown?: ScoreBreakdownData | null
  confidence?: Confidence | null
  /** `md` dá destaque ao número (cartão da grade); `sm` é o padrão compacto. */
  size?: 'sm' | 'md'
  className?: string
}

/** "Nota 87" com barra de 0 a 100. Sem nota: "sem dado ainda". */
export function ScoreBar({ score, creativeId, breakdown, confidence, size = 'sm', className }: ScoreBarProps) {
  const grande = size === 'md'
  if (score === null || score === undefined) {
    return (
      <div className={cn('flex items-center gap-2 text-xs text-muted-foreground', grande && 'min-h-7', className)}>
        <span>Nota:</span>
        <span>{SEM_DADO}</span>
      </div>
    )
  }
  const n = Math.max(0, Math.min(100, Math.round(score)))
  const barra = (
    <div className={cn('flex items-center gap-2', grande && 'min-h-7', className)}>
      {grande ? (
        <span className="flex items-baseline gap-1 whitespace-nowrap">
          <span className="text-sm font-medium text-foreground/80">Nota</span>
          <span className="font-display text-2xl font-bold leading-7 tabular-nums">{n}</span>
        </span>
      ) : (
        <span className="whitespace-nowrap text-xs font-semibold">Nota {n}</span>
      )}
      <div
        className={cn('flex-1 overflow-hidden rounded-full bg-muted', grande ? 'h-2' : 'h-1.5')}
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={n}
        aria-label="Nota do criativo"
      >
        {/* Enche da esquerda ao aparecer na tela (uma vez por cartão). */}
        <GrowBar className="rounded-full bg-primary shadow-[0_0_10px_hsl(var(--primary)/.45)]" value={n / 100} />
      </div>
    </div>
  )
  if (creativeId === undefined) return barra
  return (
    <ScoreHover creativeId={creativeId} breakdown={breakdown} score={score} confidence={confidence}>
      {barra}
    </ScoreHover>
  )
}
