import type { ReactNode } from 'react'
import { ProhibitInset, ShieldWarning, TextAa, UserCheck } from '@phosphor-icons/react'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { formatNumber } from '@/lib/format'
import {
  capitalizar,
  defDoRisco,
  METODOS,
  porcentoDaCerteza,
  ROTULO_NIVEL,
  STATUS_GAP,
  TOM_NIVEL,
} from '@/lib/sensitive'
import type { CreativeSensitiveBlock, SensitiveGapStatus, SensitiveRiskFlag } from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * Pedaços pequenos da tela de nichos sensíveis: chip de filtro com contagem, selo "não modelar",
 * bandeiras de risco, certeza da classificação e etiqueta do "Lá fora × Brasil".
 * Ver [[plano-v5-nichos-sensiveis]].
 */

const CHIP =
  'inline-flex min-h-8 items-center gap-1 rounded-full border px-3 text-sm transition-colors duration-rapida ease-saida focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50'

/** Chip de filtro (liga e desliga) com a contagem ao lado. */
export function Chip({
  ativo,
  onClick,
  children,
  contagem,
  icone,
  title,
  className,
}: {
  ativo: boolean
  onClick: () => void
  children: ReactNode
  /** undefined = as contagens ainda não chegaram (não mostra número). */
  contagem?: number
  icone?: ReactNode
  title?: string
  className?: string
}) {
  const zerado = contagem === 0 && !ativo
  return (
    <button
      type="button"
      aria-pressed={ativo}
      onClick={onClick}
      title={title}
      className={cn(
        CHIP,
        ativo
          ? 'border-primary bg-primary/10 font-medium text-primary'
          : zerado
            ? 'border-dashed text-muted-foreground hover:border-primary/50'
            : 'hover:border-primary/50',
        className,
      )}
    >
      {icone}
      <span className="min-w-0 truncate">{children}</span>
      {typeof contagem === 'number' ? (
        <span className={cn('tabular-nums text-xs', ativo ? 'text-primary' : 'text-muted-foreground')}>
          {formatNumber(contagem)}
        </span>
      ) : null}
    </button>
  )
}

/** Selo vermelho "Não modelar" com os motivos no balão. */
export function SeloNaoModelar({ motivos, className }: { motivos: string[]; className?: string }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          tabIndex={0}
          className={cn(
            'inline-flex cursor-help items-center gap-1 rounded-full bg-perigo/15 px-2 py-0.5 text-2xs font-semibold text-perigo focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
            className,
          )}
        >
          <ProhibitInset weight="bold" className="size-3" aria-hidden="true" />
          Não modelar
        </span>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs">
        <p className="font-medium">Não copie este anúncio.</p>
        {motivos.length ? (
          <ul className="mt-1 list-disc pl-4">
            {motivos.map((m) => (
              <li key={m}>{m}</li>
            ))}
          </ul>
        ) : null}
        <p className="mt-1">Dá para pedir um roteiro novo em conformidade na página do anúncio.</p>
      </TooltipContent>
    </Tooltip>
  )
}

/** Selo "Escrita disfarçada" (troca de letras por números para fugir da revisão). */
export function SeloDisfarce({ className }: { className?: string }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          tabIndex={0}
          className={cn(
            'inline-flex cursor-help items-center gap-1 rounded-full bg-aviso/15 px-2 py-0.5 text-2xs font-semibold text-aviso focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
            className,
          )}
        >
          <TextAa weight="bold" className="size-3" aria-hidden="true" />
          Escrita disfarçada
        </span>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs">
        O anúncio troca letras por números ou símbolos (por exemplo "v1agra") para escapar da revisão da Meta.
      </TooltipContent>
    </Tooltip>
  )
}

const PESO_NIVEL = { alto: 0, medio: 1, baixo: 2 } as const

/** Bandeiras de risco, as mais graves primeiro. */
export function BandeirasDeRisco({
  flags,
  max = 3,
  className,
}: {
  flags: SensitiveRiskFlag[] | undefined
  max?: number
  className?: string
}) {
  const lista = [...(flags ?? [])].sort(
    (a, b) => (PESO_NIVEL[a.level] ?? 1) - (PESO_NIVEL[b.level] ?? 1) || Number(b.blocks) - Number(a.blocks),
  )
  if (!lista.length) return null
  const visiveis = lista.slice(0, max)
  const resto = lista.slice(max)
  return (
    <div className={cn('flex flex-wrap gap-1', className)}>
      {visiveis.map((r) => {
        const def = defDoRisco(r.flag)
        const nivel = r.level ?? def.nivel
        const rotulo = capitalizar(r.label || def.label)
        return (
          <Tooltip key={r.flag}>
            <TooltipTrigger asChild>
              <span
                tabIndex={0}
                className={cn(
                  'inline-flex max-w-full cursor-help items-center gap-1 rounded-full border px-2 py-0.5 text-2xs font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                  TOM_NIVEL[nivel] ?? TOM_NIVEL.medio,
                )}
              >
                <ShieldWarning weight="bold" className="size-3 shrink-0" aria-hidden="true" />
                <span className="truncate">{rotulo}</span>
              </span>
            </TooltipTrigger>
            <TooltipContent className="max-w-xs">
              <p>
                {rotulo} ({ROTULO_NIVEL[nivel] ?? 'risco médio'})
                {r.blocks ? '. Por isso o anúncio é "não modelar".' : '.'}
              </p>
              {r.terms?.length ? <p className="mt-1">Acendeu com: {r.terms.map((t) => `"${t}"`).join(', ')}.</p> : null}
            </TooltipContent>
          </Tooltip>
        )
      })}
      {resto.length ? (
        <Tooltip>
          <TooltipTrigger asChild>
            <span
              tabIndex={0}
              className="inline-flex cursor-help items-center rounded-full border px-2 py-0.5 text-2xs text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              +{resto.length}
            </span>
          </TooltipTrigger>
          <TooltipContent className="max-w-xs">
            {resto.map((r) => capitalizar(r.label || defDoRisco(r.flag).label)).join(' · ')}
          </TooltipContent>
        </Tooltip>
      ) : null}
    </div>
  )
}

/** Certeza da classificação: "91%", "Duvidoso" ou "Corrigido por você". */
export function Certeza({
  bloco,
  className,
}: {
  bloco: Pick<CreativeSensitiveBlock, 'score' | 'status' | 'method' | 'user_verdict'>
  className?: string
}) {
  if (bloco.user_verdict || bloco.method === 'manual') {
    return (
      <span className={cn('inline-flex items-center gap-1 whitespace-nowrap text-2xs font-medium text-success', className)}>
        <UserCheck weight="bold" className="size-3" aria-hidden="true" />
        Corrigido por você
      </span>
    )
  }
  const pct = porcentoDaCerteza(bloco.score)
  const metodo = METODOS[bloco.method] ?? ''
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          tabIndex={0}
          className={cn(
            'inline-flex cursor-help items-center gap-1 whitespace-nowrap text-2xs tabular-nums focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
            bloco.status === 'duvidoso' ? 'font-semibold text-aviso' : 'text-muted-foreground',
            className,
          )}
        >
          {bloco.status === 'duvidoso' ? 'Duvidoso · ' : ''}
          {pct} de certeza
        </span>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs">
        {bloco.status === 'duvidoso'
          ? 'O sistema não tem certeza de que é deste nicho. Confirme ou corrija abaixo.'
          : 'Quanto o sistema confia que o anúncio é deste nicho.'}
        {metodo ? ` Classificado ${metodo}.` : ''}
      </TooltipContent>
    </Tooltip>
  )
}

/** Etiqueta do "Lá fora × Brasil" (só lá fora, chegando, já roda, saturado). */
export function EtiquetaGap({ status, className }: { status: SensitiveGapStatus; className?: string }) {
  const def = STATUS_GAP[status] ?? STATUS_GAP.presente
  return (
    <span
      title={def.ajuda}
      className={cn(
        'inline-flex items-center whitespace-nowrap rounded-full border px-2 py-0.5 text-2xs font-semibold',
        def.tom,
        className,
      )}
    >
      {def.label}
    </span>
  )
}
