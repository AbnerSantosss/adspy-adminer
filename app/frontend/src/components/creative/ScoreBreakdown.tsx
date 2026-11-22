import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useCreative } from '@/hooks/useCreatives'
import { formatDateTime, formatNumber, SEM_DADO } from '@/lib/format'
import { GrowBar, staggerDelay } from '@/lib/motion'
import { CONFIANCA, temDecomposicao } from '@/lib/selos'
import type { Confidence, ScoreBreakdownData } from '@/lib/types'
import { cn } from '@/lib/utils'
import { Skeleton } from '@/components/common/Skeleton'

interface ScoreBreakdownProps {
  breakdown: ScoreBreakdownData | null | undefined
  score?: number | null
  confidence?: Confidence | null
  className?: string
}

/** Decomposição da nota: uma barra por sinal, com o texto do número e quantos pontos deu. */
export function ScoreBreakdown({ breakdown, score, confidence, className }: ScoreBreakdownProps) {
  if (!temDecomposicao(breakdown)) {
    return (
      <p className={cn('text-sm text-muted-foreground', className)}>
        A decomposição desta nota ainda não foi calculada. Em Configurações, use “Recalcular notas e selos”.
      </p>
    )
  }
  const sinais = breakdown.signals ?? []
  const disponiveis = sinais.filter((s) => s.available).length

  return (
    <div className={cn('grid gap-3', className)}>
      {score !== null && score !== undefined ? (
        <p className="text-sm">
          <span className="text-lg font-semibold">Nota {formatNumber(Math.round(score))}</span>
          <span className="text-muted-foreground"> de 100</span>
        </p>
      ) : null}

      <ul className="grid gap-2.5">
        {sinais.map((s, i) => {
          const pct = s.weight > 0 ? Math.max(0, Math.min(100, (s.points / s.weight) * 100)) : 0
          return (
            <li key={s.key} className={cn(!s.available && 'text-muted-foreground')}>
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="font-medium">{s.label}</span>
                <span className="whitespace-nowrap text-xs tabular-nums">
                  {s.available ? `${formatNumber(Number(s.points.toFixed(1)))} de ${formatNumber(s.weight)} pontos` : SEM_DADO}
                </span>
              </div>
              <div
                className="mt-1 h-1.5 overflow-hidden rounded-full bg-muted"
                role="progressbar"
                aria-valuemin={0}
                aria-valuemax={s.weight}
                aria-valuenow={s.available ? s.points : 0}
                aria-label={s.label}
              >
                {/* Barras crescem em sequência (0,06 s entre elas, cascata ≤ 0,5 s). */}
                <GrowBar
                  className={cn('rounded-full', s.available ? 'bg-primary' : 'bg-transparent')}
                  value={pct / 100}
                  delay={staggerDelay(i, sinais.length)}
                />
              </div>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {s.available ? (s.raw_label ?? '') : 'Ainda não dá para medir este sinal.'}
              </p>
            </li>
          )
        })}
      </ul>

      <div className="grid gap-1 border-t pt-2 text-xs text-muted-foreground">
        {confidence ? (
          <p>
            <span className="font-medium text-foreground">Confiança: {CONFIANCA[confidence] ?? confidence}</span>{' '}
            ({disponiveis} de {sinais.length} sinais)
            {breakdown.confidence_reason ? ` — ${breakdown.confidence_reason}` : ''}
          </p>
        ) : breakdown.confidence_reason ? (
          <p>{breakdown.confidence_reason}</p>
        ) : null}
        {breakdown.badge_rule ? (
          <p>
            <span className="font-medium text-foreground">Selo:</span> {breakdown.badge_rule}
          </p>
        ) : null}
        {breakdown.computed_at ? <p>Calculada em {formatDateTime(breakdown.computed_at)}.</p> : null}
      </div>
    </div>
  )
}

interface ScoreHoverProps {
  creativeId: number
  breakdown?: ScoreBreakdownData | null
  score: number | null | undefined
  confidence?: Confidence | null
  children: ReactNode
}

/**
 * Ao passar o mouse (ou focar, ou clicar) mostra a decomposição da nota.
 * Se o cartão não trouxe a decomposição, busca no dossiê só quando a janelinha abre.
 *
 * A janelinha (e a busca) só são montadas quando o mouse ou o foco chegam na nota: na grade são
 * dezenas de notas e quase nenhuma é consultada. O elemento da nota é sempre o mesmo, para não
 * perder o foco nem o clique na hora de montar.
 */
export function ScoreHover({ creativeId, breakdown, score, confidence, children }: ScoreHoverProps) {
  const [montado, setMontado] = useState(false)
  const [aberto, setAberto] = useState(false)
  const [descricao, setDescricao] = useState<string | undefined>(undefined)

  return (
    <div
      role="button"
      tabIndex={0}
      aria-describedby={descricao}
      className="relative cursor-help rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      onPointerEnter={montado ? undefined : () => setMontado(true)}
      onFocus={() => {
        setMontado(true)
        setAberto(true)
      }}
      onBlur={() => setAberto(false)}
      onClick={(e) => {
        // Dentro de um cartão que é link: clicar na nota só abre a explicação.
        e.preventDefault()
        e.stopPropagation()
        setMontado(true)
        setAberto(true)
      }}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault()
          setMontado(true)
          setAberto((v) => !v)
        }
      }}
    >
      {children}
      {montado ? (
        <JanelaDaNota
          creativeId={creativeId}
          breakdown={breakdown}
          score={score}
          confidence={confidence}
          aberto={aberto}
          onAberto={setAberto}
          onDescricao={setDescricao}
        />
      ) : null}
    </div>
  )
}

interface JanelaDaNotaProps extends Omit<ScoreHoverProps, 'children'> {
  aberto: boolean
  onAberto: (aberto: boolean) => void
  onDescricao: (id: string | undefined) => void
}

/** A janelinha em si. A âncora cobre a nota inteira e é ela que recebe o mouse. */
function JanelaDaNota({ creativeId, breakdown, score, confidence, aberto, onAberto, onDescricao }: JanelaDaNotaProps) {
  const ancora = useRef<HTMLSpanElement>(null)
  const precisaBuscar = aberto && !temDecomposicao(breakdown)
  const detalhe = useCreative(creativeId, precisaBuscar)
  const efetivo = temDecomposicao(breakdown) ? breakdown : (detalhe.data?.creative.score_breakdown ?? null)

  // A janelinha nasce com o mouse já em cima da nota. Se ele parar ali sem se mexer de novo, a
  // âncora não recebe movimento nenhum: abre depois da mesma espera das outras janelinhas (200 ms).
  useEffect(() => {
    const espera = window.setTimeout(() => {
      if (ancora.current?.parentElement?.matches(':hover')) onAberto(true)
    }, 200)
    return () => window.clearTimeout(espera)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // O leitor de tela está na nota (que tem o foco), não na âncora: repassa a ligação com a janelinha.
  useEffect(() => {
    onDescricao(aberto ? (ancora.current?.getAttribute('aria-describedby') ?? undefined) : undefined)
  }, [aberto, onDescricao])

  return (
    <Tooltip open={aberto} onOpenChange={onAberto}>
      <TooltipTrigger asChild>
        <span ref={ancora} aria-hidden="true" className="absolute inset-0" />
      </TooltipTrigger>
      <TooltipContent className="w-72 max-w-[90vw] px-3 py-2.5" side="bottom" align="start">
        {precisaBuscar && detalhe.isPending ? (
          <div className="grid gap-3" role="status" aria-label="Carregando a decomposição…">
            <Skeleton className="h-5 w-28" />
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="grid gap-1.5">
                <div className="flex justify-between gap-4">
                  <Skeleton className="h-3 w-1/2" />
                  <Skeleton className="h-3 w-8" />
                </div>
                <Skeleton className="h-1.5 w-full rounded-full" />
              </div>
            ))}
          </div>
        ) : (
          <ScoreBreakdown breakdown={efetivo} score={score} confidence={confidence} />
        )}
      </TooltipContent>
    </Tooltip>
  )
}
