import { cn } from '@/lib/utils'
import { formatPercent, SEM_DADO } from '@/lib/format'
import { GrowBar } from '@/lib/motion'
import { corDoRendimento } from '@/lib/yield'

export function YieldBar({ percent }: { percent: number | null }) {
  if (percent === null) {
    return <span className="text-xs text-muted-foreground">{SEM_DADO}</span>
  }
  const largura = Math.max(2, Math.min(100, percent))
  return (
    <div
      className="flex items-center gap-2"
      title="Quantos dos anúncios vistos servem de verdade (levam a um site de venda)"
    >
      <div className="h-2 w-20 overflow-hidden rounded-full bg-muted">
        <GrowBar className={cn('rounded-full', corDoRendimento(percent))} value={largura / 100} />
      </div>
      <span className="w-12 text-xs tabular-nums">{formatPercent(percent, 1)}</span>
    </div>
  )
}
