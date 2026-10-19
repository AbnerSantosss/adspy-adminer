import type { ReactNode } from 'react'
import type { Icon as PhosphorIcon } from '@phosphor-icons/react'
import { ArrowClockwise, ChartBar, Info, WarningCircle } from '@phosphor-icons/react'
import { cn } from '@/lib/utils'

/**
 * Tom do aviso:
 * - `parcial`: parte dos dados faltou (amarelo).
 * - `estimado`: o número é estimativa, não medição (cinza).
 * - `insuficiente`: pouca base para concluir (cinza).
 * - `info`: observação neutra (azul).
 */
export type ResultTone = 'parcial' | 'estimado' | 'insuficiente' | 'info'

interface ResultStateProps {
  tone?: ResultTone
  /** Frase principal, curta (ex.: "Faltou o preço de 3 lojas"). */
  title: ReactNode
  /** Complemento opcional, na mesma linha em telas largas. */
  description?: ReactNode
  /** O que faltou, em itens curtos (ex.: ["frete", "câmbio"]). Aparece depois da descrição. */
  missing?: string[]
  /** Botão "Tentar de novo" pequeno, à direita. */
  onRetry?: () => void
  /** Ação própria no lugar (ou além) do "Tentar de novo". */
  action?: ReactNode
  className?: string
}

const TOM: Record<ResultTone, { caixa: string; icone: string; Icone: PhosphorIcon }> = {
  parcial: { caixa: 'border-warning/30 bg-warning-bg', icone: 'text-warning', Icone: WarningCircle },
  estimado: { caixa: 'border-border bg-estimado-bg', icone: 'text-estimado', Icone: Info },
  insuficiente: { caixa: 'border-dashed border-border bg-estimado-bg', icone: 'text-estimado', Icone: ChartBar },
  info: { caixa: 'border-info/25 bg-info-bg', icone: 'text-info', Icone: Info },
}

/**
 * Aviso discreto, em linha, para resultado parcial ou estimado: fica acima (ou abaixo) do conteúdo
 * que veio, sem tampar nada. Não é modal nem toast.
 */
export function ResultState({ tone = 'parcial', title, description, missing, onRetry, action, className }: ResultStateProps) {
  const { caixa, icone, Icone } = TOM[tone]
  return (
    <div role="status" className={cn('flex items-start gap-2.5 rounded-md border px-3 py-2 text-sm', caixa, className)}>
      <Icone weight="duotone" className={cn('mt-0.5 size-4 shrink-0', icone)} aria-hidden="true" />
      <div className="min-w-0 flex-1">
        <p className="font-medium text-foreground">
          {title}
          {description ? <span className="font-normal text-muted-foreground"> {description}</span> : null}
        </p>
        {missing && missing.length > 0 ? (
          <p className="mt-0.5 text-corpo text-muted-foreground">Faltou: {missing.join(', ')}.</p>
        ) : null}
      </div>
      {onRetry || action ? (
        <div className="flex shrink-0 items-center gap-1.5">
          {onRetry ? (
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-corpo font-medium text-foreground underline-offset-2 transition-colors duration-rapida hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <ArrowClockwise weight="bold" className="size-3.5" aria-hidden="true" />
              Tentar de novo
            </button>
          ) : null}
          {action}
        </div>
      ) : null}
    </div>
  )
}
