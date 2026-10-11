import { ArrowClockwise, Warning } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

interface ErrorStateProps {
  /** Mensagem vinda da API (`detail`) ou do erro. */
  message?: string
  onRetry?: () => void
  className?: string
}

export function ErrorState({ message, onRetry, className }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col items-center justify-center gap-3 rounded-lg border border-red-500/30 bg-red-500/5 px-6 py-12 text-center',
        className,
      )}
    >
      <div className="flex size-12 items-center justify-center rounded-full bg-red-500/10 text-red-500">
        <Warning weight="duotone" className="size-6" />
      </div>
      <h2 className="text-base font-semibold">Algo deu errado</h2>
      <p className="max-w-md text-sm text-muted-foreground">
        {message || 'Não foi possível carregar esta tela.'}
      </p>
      {onRetry ? (
        <Button variant="outline" size="sm" onClick={onRetry}>
          <ArrowClockwise weight="duotone" />
          Tentar de novo
        </Button>
      ) : null}
    </div>
  )
}
