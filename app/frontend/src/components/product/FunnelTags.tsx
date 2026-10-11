import { ShieldWarning } from '@phosphor-icons/react'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import type { FunnelTagsData } from '@/lib/types'
import { cn } from '@/lib/utils'

interface FunnelTagsProps {
  funnel: FunnelTagsData | null | undefined
  /** Se o funil ainda não foi lido mas o produto já tem checkout conhecido. */
  fallbackCheckout?: string | null
  className?: string
}

function Etiqueta({ texto, ajuda, className }: { texto: string; ajuda: string; className?: string }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          className={cn(
            'inline-flex max-w-full items-center truncate rounded-full border bg-muted/60 px-2 py-0.5 text-2xs font-medium leading-4 text-foreground',
            className,
          )}
        >
          {texto}
        </span>
      </TooltipTrigger>
      <TooltipContent>{ajuda}</TooltipContent>
    </Tooltip>
  )
}

/** Etiquetas compactas do funil: checkout, plataforma de infoproduto, plataforma de loja e player de vídeo. */
export function FunnelTags({ funnel, fallbackCheckout, className }: FunnelTagsProps) {
  const checkout = funnel?.checkout ?? fallbackCheckout ?? null
  const itens: { texto: string; ajuda: string }[] = []
  if (checkout) itens.push({ texto: checkout, ajuda: `Checkout (onde a compra é feita): ${checkout}` })
  if (funnel?.info_platform)
    itens.push({ texto: funnel.info_platform, ajuda: `Plataforma de infoproduto: ${funnel.info_platform}` })
  if (funnel?.store_platform)
    itens.push({ texto: funnel.store_platform, ajuda: `Plataforma da loja: ${funnel.store_platform}` })
  if (funnel?.vsl_player)
    itens.push({ texto: `Vídeo: ${funnel.vsl_player}`, ajuda: `Player do vídeo de vendas: ${funnel.vsl_player}` })

  if (itens.length === 0 && !funnel?.cloaker_suspect) return null
  return (
    <div className={cn('flex flex-wrap items-center gap-1', className)}>
      {itens.map((i) => (
        <Etiqueta key={i.texto} texto={i.texto} ajuda={i.ajuda} />
      ))}
      {funnel?.cloaker_suspect ? (
        <Tooltip>
          <TooltipTrigger asChild>
            <span className="inline-flex items-center gap-1 rounded-full border border-red-500/40 bg-red-500/10 px-2 py-0.5 text-2xs font-medium leading-4 text-red-600 dark:text-red-400">
              <ShieldWarning weight="bold" className="size-3" />
              Suspeita de cloaker
            </span>
          </TooltipTrigger>
          <TooltipContent>
            A página que o robô viu pode ser diferente da que o público vê. Confira abrindo o link do anúncio.
          </TooltipContent>
        </Tooltip>
      ) : null}
    </div>
  )
}
