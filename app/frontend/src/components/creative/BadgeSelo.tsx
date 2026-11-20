import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { SELOS } from '@/lib/selos'
import type { Badge } from '@/lib/types'
import { cn } from '@/lib/utils'
import { Archive, Flask, SealCheck, TrendUp, Trophy } from '@phosphor-icons/react'

/** Ícone de cada selo (use no lugar do emoji de `SELOS[...].emoji`). */
export const SELO_ICONES = { campeao: Trophy, ascensao: TrendUp, validado: SealCheck, teste: Flask, ex_campeao: Archive }
const ICONES = SELO_ICONES

interface BadgeSeloProps {
  badge: Badge | null | undefined
  /** Números do criativo, usados para explicar o selo ao passar o mouse. */
  days?: number | null
  variations?: number | null
  /** Frase pronta da regra que deu o selo (`badge_rule` da API). Sem ela, mostra a regra padrão. */
  rule?: string | null
  className?: string
}

export function BadgeSelo({ badge, days, variations, rule, className }: BadgeSeloProps) {
  if (!badge || !(badge in SELOS)) return null
  const info = SELOS[badge]
  const Icon = ICONES[badge]
  const numeros: string[] = []
  if (days !== null && days !== undefined) numeros.push(`${days} ${days === 1 ? 'dia ativo' : 'dias ativo'}`)
  if (variations !== null && variations !== undefined)
    numeros.push(`${variations} ${variations === 1 ? 'variação' : 'variações'}`)

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          className={cn(
            'inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-bold',
            info.className,
            className,
          )}
        >
          <Icon weight="bold" className="size-3.5" aria-hidden="true" />
          {info.label}
        </span>
      </TooltipTrigger>
      <TooltipContent>
        <p className="font-medium">{info.label}</p>
        <p className="mt-0.5 text-muted-foreground">{info.regra}</p>
        {rule ? <p className="mt-1">Neste criativo: {rule}</p> : null}
        {!rule && numeros.length ? <p className="mt-1">Este criativo: {numeros.join(' e ')}.</p> : null}
      </TooltipContent>
    </Tooltip>
  )
}
