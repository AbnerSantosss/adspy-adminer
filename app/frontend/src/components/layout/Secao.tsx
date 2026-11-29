import { useId, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

/**
 * Tons de seção. Cada um dá um fundo próprio ao bloco, para a tela não depender só de linhas:
 * - faixa: superfície neutra com malha de pontos (padrão, para grades e listas de cartões);
 * - destaque: teal da marca (o bloco mais importante da tela);
 * - quente: laranja (o que está esquentando, crescendo, urgente);
 * - positivo: verde (pronto para usar, aprovado, validado);
 * - aviso: âmbar (pede atenção antes de usar);
 * - filtros: superfície discreta para busca e filtros;
 * - plana: sem fundo, só o cabeçalho (para blocos pequenos dentro de outra seção).
 */
export type TomDaSecao = 'faixa' | 'destaque' | 'quente' | 'positivo' | 'aviso' | 'filtros' | 'plana'

interface SecaoProps {
  tom?: TomDaSecao
  titulo?: ReactNode
  descricao?: ReactNode
  /** Ícone já montado, ex.: <Flame size={18} />. Vai dentro de um quadrado com a cor do tom. */
  icone?: ReactNode
  /** Número ou texto curto ao lado do título, ex.: "24 ofertas". */
  contagem?: ReactNode
  /** Botões ou links à direita do cabeçalho. */
  acao?: ReactNode
  /** Menos respiro por dentro (blocos pequenos). */
  compacta?: boolean
  className?: string
  id?: string
  'aria-label'?: string
  children: ReactNode
}

/* Nomes por extenso: o Tailwind só mantém no CSS as classes que encontra escritas no código. */
const CLASSE_DO_TOM: Record<TomDaSecao, string> = {
  faixa: 'secao--faixa',
  destaque: 'secao--destaque',
  quente: 'secao--quente',
  positivo: 'secao--positivo',
  aviso: 'secao--aviso',
  filtros: 'secao--filtros',
  plana: 'secao--plana',
}

export function Secao({ tom = 'faixa', titulo, descricao, icone, contagem, acao, compacta, className, id, children, ...resto }: SecaoProps) {
  const idDoTitulo = useId()
  const temCabecalho = Boolean(titulo || acao)
  return (
    <section
      id={id}
      className={cn('secao', CLASSE_DO_TOM[tom], compacta && 'secao--compacta', className)}
      aria-labelledby={titulo ? idDoTitulo : undefined}
      aria-label={titulo ? undefined : resto['aria-label']}
    >
      {temCabecalho ? (
        <div className="secao-cabecalho">
          <div className="flex min-w-0 flex-1 basis-72 items-center gap-3">
            {icone ? <span className="secao-icone" aria-hidden="true">{icone}</span> : null}
            <div className="min-w-0">
              {titulo ? (
                <h2 id={idDoTitulo} className="secao-titulo">
                  {titulo}
                  {contagem !== undefined && contagem !== null ? <span className="secao-contagem">{contagem}</span> : null}
                </h2>
              ) : null}
              {descricao ? <p className="secao-descricao">{descricao}</p> : null}
            </div>
          </div>
          {acao ? <div className="flex flex-wrap items-center gap-2">{acao}</div> : null}
        </div>
      ) : null}
      {children}
    </section>
  )
}
