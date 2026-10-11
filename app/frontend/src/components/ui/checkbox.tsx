import * as React from 'react'
import { cn } from '@/lib/utils'

/**
 * Caixa de marcar enxuta, baseada no <input type="checkbox"> nativo (teclado e leitor de tela já funcionam).
 * No celular e no tablet (tela de toque), o invólucro estende a área de toque para 44×44 px sem mudar o desenho da caixa.
 */
const Checkbox = React.forwardRef<HTMLInputElement, Omit<React.InputHTMLAttributes<HTMLInputElement>, 'type'>>(
  ({ className, ...props }, ref) => (
    <span
      className="relative inline-flex shrink-0 before:absolute before:left-1/2 before:top-1/2 before:hidden before:size-11 before:-translate-x-1/2 before:-translate-y-1/2 before:cursor-pointer before:content-[''] toque:before:block"
      onClick={(e) => {
        // Toque na folga em volta da caixa: repassa para ela. O preventDefault evita que um <label> em volta marque de novo.
        if (e.target !== e.currentTarget) return
        e.preventDefault()
        e.currentTarget.querySelector('input')?.click()
      }}
    >
      <input
        ref={ref}
        type="checkbox"
        className={cn(
          'relative size-4 shrink-0 cursor-pointer rounded border border-input bg-background accent-[hsl(var(--primary))] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50',
          className,
        )}
        {...props}
      />
    </span>
  ),
)
Checkbox.displayName = 'Checkbox'

export { Checkbox }
