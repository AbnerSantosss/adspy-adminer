import * as React from 'react'
import * as SheetPrimitive from '@radix-ui/react-dialog'
import { X } from '@phosphor-icons/react'
import { GuardaFoco } from '@/components/ui/dialog'
import { cn } from '@/lib/utils'

/** Painel lateral (feito sobre o Dialog do Radix). */
const Sheet = SheetPrimitive.Root
const SheetTrigger = SheetPrimitive.Trigger
const SheetClose = SheetPrimitive.Close

interface SheetContentProps extends React.ComponentPropsWithoutRef<typeof SheetPrimitive.Content> {
  /** De que lado o painel entra. O padrão é a direita; o menu do celular usa a esquerda. */
  side?: 'left' | 'right'
}

const SheetContent = React.forwardRef<React.ElementRef<typeof SheetPrimitive.Content>, SheetContentProps>(
  ({ className, children, side = 'right', onCloseAutoFocus, ...props }, ref) => {
  // Quem tinha o foco quando o painel abriu: sem `SheetTrigger`, o Radix não devolve o foco sozinho.
  const anterior = React.useRef<HTMLElement | null>(null)
  return (
  <SheetPrimitive.Portal>
    <SheetPrimitive.Overlay className="fixed inset-0 z-50 animate-fade-in bg-black/60 data-[state=closed]:animate-fade-out" />
    <SheetPrimitive.Content
      ref={ref}
      className={cn(
        'fixed inset-y-0 z-50 flex h-full w-full max-w-md flex-col gap-4 overflow-y-auto bg-background p-6 shadow-lg',
        // Entra em 300 ms (ease-saida) e sai em 220 ms (ease-recolhe); o Radix espera o fim para desmontar.
        side === 'right'
          ? 'right-0 animate-slide-in-right border-l data-[state=closed]:animate-slide-out-right'
          : 'left-0 animate-slide-in-left border-r data-[state=closed]:animate-slide-out-left',
        className,
      )}
      onCloseAutoFocus={(evento) => {
        onCloseAutoFocus?.(evento)
        const alvo = anterior.current
        if (!evento.defaultPrevented && alvo?.isConnected && alvo !== document.body) {
          evento.preventDefault()
          alvo.focus()
        }
      }}
      {...props}
    >
      <GuardaFoco alvoRef={anterior} />
      {children}
      <SheetPrimitive.Close className="absolute right-4 top-4 rounded-sm opacity-70 transition-opacity hover:opacity-100 focus:outline-none focus:ring-2 focus:ring-ring">
        <X weight="bold" className="size-4" />
        <span className="sr-only">Fechar</span>
      </SheetPrimitive.Close>
    </SheetPrimitive.Content>
  </SheetPrimitive.Portal>
  )
  },
)
SheetContent.displayName = 'SheetContent'

const SheetHeader = ({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={cn('flex flex-col space-y-1.5', className)} {...props} />
)
SheetHeader.displayName = 'SheetHeader'

const SheetFooter = ({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={cn('mt-auto flex flex-col-reverse gap-2 sm:flex-row sm:justify-end', className)} {...props} />
)
SheetFooter.displayName = 'SheetFooter'

const SheetTitle = React.forwardRef<
  React.ElementRef<typeof SheetPrimitive.Title>,
  React.ComponentPropsWithoutRef<typeof SheetPrimitive.Title>
>(({ className, ...props }, ref) => (
  <SheetPrimitive.Title ref={ref} className={cn('text-lg font-semibold', className)} {...props} />
))
SheetTitle.displayName = 'SheetTitle'

const SheetDescription = React.forwardRef<
  React.ElementRef<typeof SheetPrimitive.Description>,
  React.ComponentPropsWithoutRef<typeof SheetPrimitive.Description>
>(({ className, ...props }, ref) => (
  <SheetPrimitive.Description
    ref={ref}
    className={cn('text-sm text-muted-foreground', className)}
    {...props}
  />
))
SheetDescription.displayName = 'SheetDescription'

export { Sheet, SheetTrigger, SheetClose, SheetContent, SheetHeader, SheetFooter, SheetTitle, SheetDescription }
