import { CheckCircle, Key, XCircle } from '@phosphor-icons/react'
import { Skeleton } from '@/components/common/Skeleton'
import { AiKeyForm } from '@/components/settings/AiKeyForm'
import { useHealth } from '@/hooks/useHealth'
import { formatUsd } from '@/lib/format'
import { cn } from '@/lib/utils'

/** Situação da IA: chave configurada, modelo e gasto do mês contra o teto. Lê `GET /api/health`. */
export function AiStatusCard() {
  const { data, isPending } = useHealth()
  const ai = data?.ai

  if (isPending)
    return (
      <div className="grid gap-3" aria-busy="true" aria-label="Verificando a IA">
        <Skeleton className="h-40 w-full" />
        <Skeleton className="h-16 w-full" />
      </div>
    )

  if (!ai) {
    return (
      <div className="grid gap-3">
        <p className="rounded-md border bg-muted/40 px-3 py-2 text-sm text-muted-foreground">
          Não consegui saber se a IA está ligada. Confira se a API está no ar e atualizada.
        </p>
        <AiKeyForm />
      </div>
    )
  }

  const teto = ai.cap_usd > 0 ? ai.cap_usd : null
  const pct = teto ? Math.min(100, Math.round((ai.spent_month_usd / teto) * 100)) : 0

  return (
    <div className="grid gap-3">
      <AiKeyForm />

      <div className="grid gap-3 rounded-md border bg-muted/30 p-3 text-sm">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
        <p className="flex items-center gap-2 font-medium">
          {ai.enabled ? (
            <CheckCircle weight="duotone" className="size-4 text-emerald-500" />
          ) : (
            <XCircle weight="duotone" className="size-4 text-red-500" />
          )}
          {ai.enabled ? 'IA ligada' : 'IA desligada'}
        </p>
        {ai.enabled ? (
          <p className="flex items-center gap-2 text-muted-foreground">
            <Key weight="duotone" className="size-4" />
            {ai.provider === 'muapi' ? 'muapi.ai' : 'DeepSeek'} ·{' '}
            <span className="font-medium text-foreground">{ai.model}</span>
          </p>
        ) : null}
      </div>

      {!ai.enabled ? (
        <p>
          Sem chave, a análise e os roteiros ficam desligados; o resto do sistema funciona normalmente. Cole a chave
          acima para ligar.
        </p>
      ) : null}

      <div className="grid gap-1.5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <span className="text-muted-foreground">Gasto neste mês</span>
          <span className="font-medium">
            {formatUsd(ai.spent_month_usd)}
            {teto ? ` de ${formatUsd(teto)}` : ' (sem teto definido)'}
          </span>
        </div>
        {teto ? (
          <div
            role="progressbar"
            aria-label="Gasto do mês com IA"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={pct}
            className="h-2 overflow-hidden rounded-full bg-muted"
          >
            <div
              className={cn(
                'h-full rounded-full transition-[width]',
                ai.cap_reached ? 'bg-red-500' : pct >= 80 ? 'bg-amber-500' : 'bg-emerald-500',
              )}
              style={{ width: `${pct}%` }}
            />
          </div>
        ) : null}
        {ai.cap_reached ? (
          <p role="alert" className="text-xs text-destructive">
            O teto do mês foi atingido: a IA fica parada até o mês virar ou até você aumentar o teto abaixo.
          </p>
        ) : null}
      </div>
      </div>
    </div>
  )
}
