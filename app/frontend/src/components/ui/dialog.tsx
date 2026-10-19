import * as React from 'react'
import * as DialogPrimitive from '@radix-ui/react-dialog'
import { X } from '@phosphor-icons/react'
import { cn } from '@/lib/utils'

const Dialog = DialogPrimitive.Root
const DialogTrigger = DialogPrimitive.Trigger
const DialogPortal = DialogPrimitive.Portal
const DialogClose = DialogPrimitive.Close

const DialogOverlay = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Overlay>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Overlay>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Overlay
    ref={ref}
    className={cn('fixed inset-0 z-50 animate-fade-in bg-black/70 data-[state=closed]:animate-fade-out', className)}
    {...props}
  />
))
DialogOverlay.displayName = DialogPrimitive.Overlay.displayName

/**
 * Para onde o foco deve voltar. Se a janela foi aberta por um item de menu (Radix DropdownMenu), o
 * item some junto com o menu; nesse caso o alvo é o botão que abriu o menu, que o Radix liga ao
 * menu por `aria-labelledby`.
 */
function alvoDoFoco(ativo: Element | null): HTMLElement | null {
  if (!(ativo instanceof HTMLElement)) return null
  const menu = ativo.closest<HTMLElement>('[role="menu"][aria-labelledby]')
  if (menu) {
    const gatilho = document.getElementById(menu.getAttribute('aria-labelledby') ?? '')
    if (gatilho) return gatilho
  }
  return ativo
}

/**
 * Guarda quem tinha o foco quando a janela abriu. Só é montado com a janela aberta e anota já no
 * primeiro desenho, antes de qualquer `autoFocus` de campo levar o foco embora.
 */
function GuardaFoco({ alvoRef }: { alvoRef: React.MutableRefObject<HTMLElement | null> }) {
  const [anterior] = React.useState(() => alvoDoFoco(document.activeElement))
  React.useEffect(() => {
    alvoRef.current = anterior
  }, [alvoRef, anterior])
  return null
}

const DialogContent = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Content>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Content>
>(({ className, children, onCloseAutoFocus, ...props }, ref) => {
  // Quem tinha o foco quando a janela abriu. Sem `DialogTrigger` (janela aberta por estado), o Radix
  // não sabe para onde devolver o foco ao fechar e ele cairia no `body`.
  const anterior = React.useRef<HTMLElement | null>(null)
  return (
  <DialogPortal>
    <DialogOverlay />
    <DialogPrimitive.Content
      ref={ref}
      className={cn(
        'fixed left-1/2 top-1/2 z-50 grid max-h-[90vh] grid-cols-[minmax(0,1fr)] w-[calc(100%-1rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 gap-4 overflow-y-auto rounded-lg border bg-background p-6 shadow-lg animate-zoom-in-98 data-[state=closed]:animate-zoom-out-98',
        className,
      )}
      onCloseAutoFocus={(evento) => {
        onCloseAutoFocus?.(evento)
        const alvo = anterior.current
        if (!evento.defaultPrevented && alvo?.isConnected && alvo !== document.body) {
          // Impede o Radix de levar o foco depois para o item de menu, que já não existe.
          evento.preventDefault()
          alvo.focus()
        }
      }}
      {...props}
    >
      <GuardaFoco alvoRef={anterior} />
      {children}
      <DialogPrimitive.Close className="absolute right-4 top-4 rounded-sm opacity-70 transition-opacity hover:opacity-100 focus:outline-none focus:ring-2 focus:ring-ring">
        <X weight="bold" className="size-4" />
        <span className="sr-only">Fechar</span>
      </DialogPrimitive.Close>
    </DialogPrimitive.Content>
  </DialogPortal>
  )
})
DialogContent.displayName = DialogPrimitive.Content.displayName

const DialogHeader = ({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={cn('flex flex-col space-y-1.5 text-left', className)} {...props} />
)
DialogHeader.displayName = 'DialogHeader'

const DialogFooter = ({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={cn('flex flex-col-reverse gap-2 sm:flex-row sm:justify-end', className)} {...props} />
)
DialogFooter.displayName = 'DialogFooter'

const DialogTitle = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Title>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Title>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Title
    ref={ref}
    className={cn('text-lg font-semibold leading-none tracking-tight', className)}
    {...props}
  />
))
DialogTitle.displayName = DialogPrimitive.Title.displayName

const DialogDescription = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Description>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Description>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Description
    ref={ref}
    className={cn('text-sm text-muted-foreground', className)}
    {...props}
  />
))
DialogDescription.displayName = DialogPrimitive.Description.displayName

export {
  GuardaFoco,
  Dialog,
  DialogPortal,
  DialogOverlay,
  DialogClose,
  DialogTrigger,
  DialogContent,
  DialogHeader,
  DialogFooter,
  DialogTitle,
  DialogDescription,
}
