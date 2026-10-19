import type { ReactNode } from 'react'
import { CircleNotch } from '@phosphor-icons/react'
import { cn } from '@/lib/utils'

interface FilterPendingBarProps {
  /** Mostra a barra (ex.: `isPlaceholderData` ou `isFetching && !isLoading`). */
  pending: boolean
  /** Texto do selo (padrão "Aplicando filtro…"). */
  label?: string
  className?: string
}

/**
 * Barra fina indeterminada + selo "Aplicando filtro…" no topo da lista enquanto a nova página
 * de resultados chega. Ocupa altura zero: não empurra o conteúdo. Fica sempre no DOM para o
 * aviso de leitor de tela (aria-live) funcionar.
 */
export function FilterPendingBar({ pending, label = 'Aplicando filtro…', className }: FilterPendingBarProps) {
  return (
    <div className={cn('pointer-events-none sticky top-0 z-10 h-0', className)}>
      <div
        aria-live="polite"
        className={cn(
          'transition-opacity duration-estado ease-saida',
          pending ? 'opacity-100' : 'opacity-0',
        )}
      >
        {pending ? (
          <>
            <div className="barra-indeterminada rounded-full" />
            <div className="flex justify-center pt-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border bg-card px-3 py-1 text-corpo font-medium text-foreground shadow-elevado">
                <CircleNotch weight="bold" className="size-3.5 animate-spin text-primary" aria-hidden="true" />
                {label}
              </span>
            </div>
          </>
        ) : null}
      </div>
    </div>
  )
}

interface FilterPendingProps extends FilterPendingBarProps {
  children: ReactNode
}

/**
 * Envolve a lista: mostra a `FilterPendingBar` e esmaece um pouco os resultados antigos enquanto
 * os novos chegam (`aria-busy`). Substitui o antigo `isPlaceholderData && 'opacity-60'`.
 */
export function FilterPending({ pending, label, className, children }: FilterPendingProps) {
  return (
    <div className={cn('relative', className)} aria-busy={pending}>
      <FilterPendingBar pending={pending} label={label} />
      {/* Esmaecer é troca de estado (vai e volta), então usa a curva simétrica `ease-troca`. */}
      <div className={cn('transition-opacity duration-estado ease-troca', pending && 'opacity-70')}>{children}</div>
    </div>
  )
}
