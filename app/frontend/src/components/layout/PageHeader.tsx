import type { CSSProperties, ReactNode } from 'react'
import { useLocation } from 'react-router-dom'

/** Artes de banner em `public/images/banners/<arte>.webp` (uma por área do app). */
export type ArteDoBanner =
  | 'hoje' | 'biblioteca' | 'produtos' | 'recomendados' | 'sensiveis' | 'digitais'
  | 'lojas' | 'concorrentes' | 'modelar' | 'ferramentas'

const ARTE_POR_ROTA: Array<[prefixo: string, arte: ArteDoBanner]> = [
  ['/criativos', 'biblioteca'],
  ['/modelar', 'modelar'],
  ['/produtos', 'produtos'],
  ['/recomendados', 'recomendados'],
  ['/sensiveis', 'sensiveis'],
  ['/digitais', 'digitais'],
  ['/lojas', 'lojas'],
  ['/concorrentes', 'concorrentes'],
  ['/paginas', 'concorrentes'],
  ['/colecoes', 'ferramentas'],
  ['/esteira', 'ferramentas'],
  ['/coleta', 'ferramentas'],
  ['/config', 'ferramentas'],
]

function arteDaRota(caminho: string): ArteDoBanner {
  if (caminho === '/') return 'hoje'
  return ARTE_POR_ROTA.find(([prefixo]) => caminho === prefixo || caminho.startsWith(`${prefixo}/`))?.[1] ?? 'hoje'
}

interface PageHeaderProps {
  title: string
  description?: ReactNode
  /** Botões à direita do título. */
  actions?: ReactNode
  /** Arte do banner. Sem ela, vem da rota atual. */
  arte?: ArteDoBanner
}

/**
 * Cabeçalho das telas: banner escuro (nos dois temas) com a arte da área à direita.
 * A classe `dark` aqui é de propósito: dentro do banner valem os tokens do tema escuro,
 * então texto e botões continuam legíveis sobre a arte também no tema claro.
 */
export function PageHeader({ title, description, actions, arte }: PageHeaderProps) {
  const { pathname } = useLocation()
  const estilo = { '--banner-arte': `url('/images/banners/${arte ?? arteDaRota(pathname)}.webp?v=3')` } as CSSProperties
  return (
    <div
      className={`page-heading dark mb-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2${actions ? ' has-actions' : ''}`}
      style={estilo}
    >
      <div className="page-heading-vidro min-w-0">
        <div className="page-heading-texto">
          <h1 className="text-2xl font-semibold tracking-tight sm:text-[26px]">{title}</h1>
          {description ? <p className="mt-0.5 text-sm">{description}</p> : null}
        </div>
        {actions ? <div className="page-heading-acoes flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
    </div>
  )
}
