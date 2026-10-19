import * as React from 'react'
import * as TabsPrimitive from '@radix-ui/react-tabs'
import { TabIndicator } from '@/lib/motion'
import { cn } from '@/lib/utils'

const Tabs = TabsPrimitive.Root

interface TabsListProps extends React.ComponentPropsWithoutRef<typeof TabsPrimitive.List> {
  /**
   * Fundo da aba ativa que desliza entre as abas (indicador "líquido", movimento-hyperframes §4).
   * Padrão ligado. Desligue em listas cujas abas já têm fundo e borda próprios quando ativas.
   */
  indicator?: boolean
}

const TabsList = React.forwardRef<React.ElementRef<typeof TabsPrimitive.List>, TabsListProps>(
  ({ className, indicator = true, children, ...props }, ref) => {
    // A lista precisa do próprio ref para medir a aba ativa, sem perder o ref de quem usa
    // (as abas do criativo usam um ref de função para o esmaecer da rolagem).
    const listaRef = React.useRef<HTMLDivElement | null>(null)
    const juntarRefs = React.useCallback(
      (no: HTMLDivElement | null) => {
        listaRef.current = no
        if (typeof ref === 'function') ref(no)
        else if (ref) ref.current = no
      },
      [ref],
    )
    return (
      <TabsPrimitive.List
        ref={juntarRefs}
        data-indicador={indicator ? '' : undefined}
        className={cn(
          'group/abas relative inline-flex h-9 items-center justify-start rounded-lg bg-muted p-1 text-muted-foreground',
          className,
        )}
        {...props}
      >
        {indicator ? <TabIndicator listRef={listaRef} /> : null}
        {children}
      </TabsPrimitive.List>
    )
  },
)
TabsList.displayName = TabsPrimitive.List.displayName

const TabsTrigger = React.forwardRef<
  React.ElementRef<typeof TabsPrimitive.Trigger>,
  React.ComponentPropsWithoutRef<typeof TabsPrimitive.Trigger>
>(({ className, ...props }, ref) => (
  <TabsPrimitive.Trigger
    ref={ref}
    className={cn(
      // `relative` deixa a aba acima da camada do indicador. Com indicador, o fundo da ativa é dele.
      'relative inline-flex items-center justify-center whitespace-nowrap rounded-md px-3 py-1 text-sm font-medium transition-colors duration-estado ease-troca focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 data-[state=active]:bg-background data-[state=active]:text-foreground data-[state=active]:shadow group-data-[indicador]/abas:data-[state=active]:bg-transparent group-data-[indicador]/abas:data-[state=active]:shadow-none',
      className,
    )}
    {...props}
  />
))
TabsTrigger.displayName = TabsPrimitive.Trigger.displayName

const TabsContent = React.forwardRef<
  React.ElementRef<typeof TabsPrimitive.Content>,
  React.ComponentPropsWithoutRef<typeof TabsPrimitive.Content>
>(({ className, ...props }, ref) => (
  <TabsPrimitive.Content
    ref={ref}
    className={cn('entrada-aba mt-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring', className)}
    {...props}
  />
))
TabsContent.displayName = TabsPrimitive.Content.displayName

export { Tabs, TabsList, TabsTrigger, TabsContent }
