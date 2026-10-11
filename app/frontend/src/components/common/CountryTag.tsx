import { countryName } from '@/lib/format'
import { cn } from '@/lib/utils'

interface CountryTagProps {
  /** Código do país com duas letras (BR, US...). */
  code: string
  /** Mostra também o nome do país por extenso, ao lado da etiqueta. */
  withName?: boolean
  className?: string
}

const ETIQUETA = 'inline-block rounded-sm bg-muted px-1 text-2xs font-semibold uppercase leading-4 text-muted-foreground'

/**
 * País em etiqueta com a sigla. Substitui o emoji de bandeira, que o Windows não desenha.
 * O nome por extenso fica no `title` (e ao lado, com `withName`).
 */
export function CountryTag({ code, withName, className }: CountryTagProps) {
  const sigla = code.toUpperCase()
  const nome = countryName(sigla)
  if (!withName) {
    return (
      <span data-country={sigla} title={nome} className={cn(ETIQUETA, className)}>
        {sigla}
      </span>
    )
  }
  return (
    <span className={cn('inline-flex items-center gap-1 whitespace-nowrap', className)}>
      <span data-country={sigla} title={nome} className={ETIQUETA}>
        {sigla}
      </span>
      {nome !== sigla ? nome : null}
    </span>
  )
}

interface CountryTagsProps {
  codes: string[]
  /** Quantas etiquetas mostrar; o resto vira "+N". Sem limite, mostra todas. */
  max?: number
  className?: string
}

/** Várias etiquetas de país em linha. */
export function CountryTags({ codes, max, className }: CountryTagsProps) {
  const visiveis = max === undefined ? codes : codes.slice(0, max)
  const resto = codes.length - visiveis.length
  if (visiveis.length === 1 && resto === 0) return <CountryTag code={visiveis[0]} className={className} />
  return (
    <span className={cn('inline-flex flex-wrap items-center gap-1', className)}>
      {visiveis.map((c) => (
        <CountryTag key={c} code={c} />
      ))}
      {resto > 0 ? <span title={codes.slice(visiveis.length).map(countryName).join(', ')}>+{resto}</span> : null}
    </span>
  )
}
