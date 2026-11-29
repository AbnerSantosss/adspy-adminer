import { CheckCircle, ProhibitInset, Warning, type Icon } from '@phosphor-icons/react'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import type { ModelingVerdict, ModelingVerdictLevel } from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * Selo do veredito de modelagem: dá para modelar, modelar com cuidado ou não modelar, com os
 * motivos no balão. A regra fica no servidor (`adspy.modeling.verdict`); aqui é só a leitura.
 */

const VISUAL: Record<ModelingVerdictLevel, { tom: string; icone: Icon; abertura: string; fecho?: string }> = {
  pode: {
    tom: 'bg-success/15 text-success',
    icone: CheckCircle,
    abertura: 'O app não encontrou alegação proibida neste anúncio.',
    fecho: 'O veredito lê o texto do anúncio e da página. Vale ver o vídeo antes de copiar.',
  },
  cuidado: {
    tom: 'bg-aviso/15 text-aviso',
    icone: Warning,
    abertura: 'Dá para modelar a ideia, mas mude isto antes de anunciar:',
  },
  nao: {
    tom: 'bg-perigo/15 text-perigo',
    icone: ProhibitInset,
    abertura: 'Não copie este anúncio.',
    fecho: 'Dá para pedir um roteiro novo em conformidade na página do anúncio.',
  },
}

export function SeloVeredito({
  veredito,
  className,
}: {
  veredito: ModelingVerdict | null | undefined
  className?: string
}) {
  if (!veredito) return null
  const v = VISUAL[veredito.level] ?? VISUAL.cuidado
  const Icone = v.icone
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          tabIndex={0}
          className={cn(
            'inline-flex cursor-help items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-2xs font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
            v.tom,
            className,
          )}
        >
          <Icone weight="bold" className="size-3" aria-hidden="true" />
          {veredito.label}
        </span>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs">
        <p className="font-medium">{v.abertura}</p>
        {veredito.reasons.length ? (
          <ul className="mt-1 list-disc pl-4">
            {veredito.reasons.map((m) => (
              <li key={m}>{m}</li>
            ))}
          </ul>
        ) : null}
        {v.fecho ? <p className="mt-1">{v.fecho}</p> : null}
      </TooltipContent>
    </Tooltip>
  )
}
