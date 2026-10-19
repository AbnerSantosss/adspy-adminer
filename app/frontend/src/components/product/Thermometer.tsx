import { useState, type ReactNode } from 'react'
import { Info, Warning } from '@phosphor-icons/react'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { formatDateTime, formatNumber, SEM_DADO } from '@/lib/format'
import { GrowBar, staggerDelay } from '@/lib/motion'
import { BANDAS, infoDaBanda } from '@/lib/products'
import { CONFIANCA } from '@/lib/selos'
import type { Confidence, TempBand, TempBreakdownData } from '@/lib/types'
import { cn } from '@/lib/utils'

function temSinais(b: TempBreakdownData | null | undefined): b is TempBreakdownData {
  return !!b && Array.isArray(b.signals) && b.signals.length > 0
}

interface TemperatureBreakdownProps {
  breakdown: TempBreakdownData | null | undefined
  temperature?: number | null
  band?: TempBand | null
  confidence?: Confidence | null
  className?: string
}

/** Decomposição da temperatura: uma barra por sinal, com o aviso do teto e a nota de crescimento. */
export function TemperatureBreakdown({
  breakdown,
  temperature,
  band,
  confidence,
  className,
}: TemperatureBreakdownProps) {
  if (!temSinais(breakdown)) {
    return (
      <p className={cn('text-sm text-muted-foreground', className)}>
        A decomposição desta temperatura ainda não foi calculada.
      </p>
    )
  }
  const sinais = breakdown.signals ?? []
  const disponiveis = sinais.filter((s) => s.available).length
  const info = infoDaBanda(breakdown.band ?? band, temperature)
  const nomeDaFaixa = breakdown.band_label || info.label

  return (
    <div className={cn('grid gap-3', className)}>
      {temperature !== null && temperature !== undefined ? (
        <p className="text-sm">
          <span className={cn('text-lg font-semibold', info.text)}>{formatNumber(Math.round(temperature))} °C</span>
          <span className="text-muted-foreground"> · {nomeDaFaixa}</span>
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
                  {s.available
                    ? `${formatNumber(Number(s.points.toFixed(1)))} de ${formatNumber(Number(s.weight.toFixed(1)))} pontos`
                    : SEM_DADO}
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
                {/* Barras dos sinais crescem em sequência (0,06 s entre elas). */}
                <GrowBar
                  className={cn('rounded-full', s.available ? info.bar : 'bg-transparent')}
                  value={pct / 100}
                  delay={staggerDelay(i, sinais.length)}
                />
              </div>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {s.available ? (s.raw_label ?? '') : (s.raw_label ?? 'Ainda não dá para medir este sinal.')}
              </p>
            </li>
          )
        })}
      </ul>

      {breakdown.cap_applied ? (
        <p className="flex items-start gap-1.5 rounded-md bg-aviso/10 px-2 py-1.5 text-xs text-aviso">
          <Warning weight="regular" className="mt-0.5 size-3.5 shrink-0" />
          Menos de 3 anúncios ativos: limitado a 74 °C.
        </p>
      ) : null}
      {breakdown.growth_note ? (
        <p className="flex items-start gap-1.5 rounded-md bg-muted px-2 py-1.5 text-xs text-muted-foreground">
          <Info weight="regular" className="mt-0.5 size-3.5 shrink-0" />
          {breakdown.growth_note}
        </p>
      ) : null}

      <div className="grid gap-1 border-t pt-2 text-xs text-muted-foreground">
        {confidence ? (
          <p>
            <span className="font-medium text-foreground">Confiança: {CONFIANCA[confidence] ?? confidence}</span>{' '}
            ({disponiveis} de {sinais.length} sinais)
          </p>
        ) : (
          <p>
            {disponiveis} de {sinais.length} sinais disponíveis.
          </p>
        )}
        {breakdown.computed_at ? <p>Calculada em {formatDateTime(breakdown.computed_at)}.</p> : null}
      </div>
    </div>
  )
}

interface ThermometerProps {
  temperature: number | null | undefined
  band?: TempBand | null
  breakdown?: TempBreakdownData | null
  confidence?: Confidence | null
  /** `sm` para cartões; `md` para o cabeçalho do produto. */
  size?: 'sm' | 'md'
  /** Esconde o texto da faixa (útil em espaços apertados). */
  hideLabel?: boolean
  className?: string
}

/** Escala de 0 a 100 °C com cor por faixa. Passar o mouse (ou focar, ou clicar) mostra a decomposição. */
export function Thermometer({
  temperature,
  band,
  breakdown,
  confidence,
  size = 'sm',
  hideLabel,
  className,
}: ThermometerProps) {
  const [aberto, setAberto] = useState(false)
  const temValor = temperature !== null && temperature !== undefined && !Number.isNaN(temperature)

  if (!temValor) {
    return (
      <div className={cn('flex items-center gap-2 text-xs text-muted-foreground', className)}>
        <span>Temperatura:</span>
        <span>{SEM_DADO}</span>
      </div>
    )
  }

  const n = Math.max(0, Math.min(100, temperature))
  const info = infoDaBanda(band ?? breakdown?.band, n)
  const grande = size === 'md'

  const corpo: ReactNode = (
    <div className={cn('flex flex-col gap-1', className)}>
      <div className="flex items-baseline justify-between gap-2">
        <span className={cn('font-semibold tabular-nums', grande ? 'text-2xl' : 'text-sm', info.text)}>
          {formatNumber(Math.round(n))} °C
        </span>
        {hideLabel ? null : (
          <span className={cn('text-muted-foreground', grande ? 'text-sm' : 'text-xs')}>{info.label}</span>
        )}
      </div>
      <div
        className={cn('relative overflow-hidden rounded-full bg-muted', grande ? 'h-2.5' : 'h-1.5')}
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(n)}
        aria-label={`Temperatura: ${Math.round(n)} graus, ${info.label}`}
      >
        {/* O termômetro enche da esquerda ao aparecer; as marcas das faixas ficam paradas por cima. */}
        <GrowBar className={cn('rounded-full', info.bar)} value={n / 100} />
        {/* Marcas das faixas (50, 75 e 90) */}
        {[50, 75, 90].map((m) => (
          <span key={m} className="absolute inset-y-0 w-px bg-background/70" style={{ left: `${m}%` }} />
        ))}
      </div>
    </div>
  )

  return (
    <Tooltip open={aberto} onOpenChange={setAberto}>
      <TooltipTrigger asChild>
        <div
          role="button"
          tabIndex={0}
          className="cursor-help rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          onClick={(e) => {
            // Dentro de um cartão com link: clicar na temperatura só abre a explicação.
            e.preventDefault()
            e.stopPropagation()
            setAberto(true)
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault()
              setAberto((v) => !v)
            }
          }}
        >
          {corpo}
        </div>
      </TooltipTrigger>
      <TooltipContent className="w-72 max-w-[90vw] px-3 py-2.5" side="bottom" align="start">
        <TemperatureBreakdown breakdown={breakdown} temperature={n} band={band} confidence={confidence} />
        <ul className="mt-2 grid gap-0.5 border-t pt-2 text-2xs text-muted-foreground">
          {Object.values(BANDAS).map((b) => (
            <li key={b.value} className="flex items-center gap-1.5">
              <span className={cn('size-2 rounded-full', b.bar)} />
              {b.label}: {b.faixa}
            </li>
          ))}
        </ul>
      </TooltipContent>
    </Tooltip>
  )
}
