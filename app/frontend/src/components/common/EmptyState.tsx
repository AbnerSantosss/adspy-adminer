import type { ReactNode } from 'react'
import type { Icon as PhosphorIcon } from '@phosphor-icons/react'
import { Tray } from '@phosphor-icons/react'
import { FadeIn } from '@/lib/motion'
import { cn } from '@/lib/utils'

interface EmptyStateProps {
  title: string
  description?: ReactNode
  icon?: PhosphorIcon
  /** Botões ou links com o próximo passo. */
  action?: ReactNode
  /**
   * Passos curtos que ensinam a chegar ao conteúdo (ex.: "Cadastre uma palavra-chave",
   * "Rode a coleta"). Viram uma lista numerada abaixo da descrição.
   */
  steps?: ReactNode[]
  /** Dica em letra menor no pé (ex.: "Os dados novos aparecem em até 5 minutos."). */
  hint?: ReactNode
  /** Versão compacta, sem o ícone grande (para dentro de cartões e abas). */
  compact?: boolean
  className?: string
}

/**
 * Estado vazio que explica por que está vazio e ensina o próximo passo. Entra uma vez, contido:
 * o ícone primeiro e o texto 60 ms depois (220 ms cada, subida de 6 px).
 */
export function EmptyState({
  title,
  description,
  icon: Icon = Tray,
  action,
  steps,
  hint,
  compact,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center gap-3 rounded-lg border border-dashed text-center',
        compact ? 'px-4 py-6' : 'px-6 py-14',
        className,
      )}
    >
      {compact ? null : (
        <FadeIn duracao="estado" y={6} className="flex size-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
          <Icon className="size-6" weight="duotone" />
        </FadeIn>
      )}
      {/* Mesmo `gap-3` da caixa: o invólucro só existe para o texto entrar junto, depois do ícone. */}
      <FadeIn duracao="estado" y={6} delay={compact ? 0 : 0.06} className="flex flex-col items-center gap-3">
        <h2 className="text-base font-semibold">{title}</h2>
        {description ? <p className="max-w-md text-sm text-muted-foreground">{description}</p> : null}
        {steps && steps.length > 0 ? (
          <ol className="max-w-md space-y-1.5 text-left text-sm text-muted-foreground">
            {steps.map((passo, i) => (
              <li key={i} className="flex gap-2.5">
                <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-muted text-2xs font-semibold tabular-nums text-foreground">
                  {i + 1}
                </span>
                <span>{passo}</span>
              </li>
            ))}
          </ol>
        ) : null}
        {action ? <div className="mt-1 flex flex-wrap items-center justify-center gap-2">{action}</div> : null}
        {hint ? <p className="max-w-md text-corpo text-muted-foreground">{hint}</p> : null}
      </FadeIn>
    </div>
  )
}
