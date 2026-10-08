import { ScoreHover } from './ScoreBreakdown'
import { SEM_DADO } from '@/lib/format'
import { corDaNota } from '@/lib/selos'
import type { Confidence, ScoreBreakdownData } from '@/lib/types'
import { cn } from '@/lib/utils'

interface ScoreBarProps {
  score: number | null | undefined
  /** Com o número do criativo, passar o mouse na nota mostra de onde ela veio. */
  creativeId?: number
  breakdown?: ScoreBreakdownData | null
  confidence?: Confidence | null
  className?: string
}

/** "Nota 87" com barra de 0 a 100. Sem nota: "sem dado ainda". */
export function ScoreBar({ score, creativeId, breakdown, confidence, className }: ScoreBarProps) {
  if (score === null || score === undefined) {
    return (
      <div className={cn('flex items-center gap-2 text-xs text-muted-foreground', className)}>
        <span>Nota:</span>
        <span>{SEM_DADO}</span>
      </div>
    )
  }
  const n = Math.max(0, Math.min(100, Math.round(score)))
  const barra = (
    <div className={cn('flex items-center gap-2', className)}>
      <span className="whitespace-nowrap text-xs font-semibold">Nota {n}</span>
      <div
        className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={n}
        aria-label="Nota do criativo"
      >
        <div className={cn('h-full rounded-full', corDaNota(n))} style={{ width: `${n}%` }} />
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
