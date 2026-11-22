import type { HTMLAttributes, ReactNode } from 'react'
import { cn } from '@/lib/utils'

/**
 * Bloco de esqueleto com brilho suave que passa por cima (classe `.esqueleto` do index.css). Com
 * movimento reduzido, o brilho vira uma respiração lenta de opacidade.
 */
export function Skeleton({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div aria-hidden="true" className={cn('esqueleto rounded-md', className)} {...props} />
}

/**
 * Esqueleto em linha, para dentro de um texto (ex.: o contador "1.234 criativos encontrados"). É um
 * `span`, então pode ficar dentro de `<p>`; o leitor de tela ouve o `label`.
 */
export function SkeletonInline({ className, label = 'Carregando…' }: { className?: string; label?: string }) {
  return (
    <>
      <span aria-hidden="true" className={cn('esqueleto inline-block h-[1em] w-32 rounded align-[-0.15em]', className)} />
      <span className="sr-only">{label}</span>
    </>
  )
}

interface SkeletonListProps {
  /** Quantas linhas. Padrão 4. */
  count?: number
  /** Linha com ícone/caixa à esquerda (lista de escolha). */
  leading?: boolean
  /** Linha com uma segunda linha de texto menor (título + detalhe). */
  twoLines?: boolean
  /** Linha com um botão à direita (ex.: Editar). */
  trailing?: boolean
  className?: string
  label?: string
}

/** Lista simples (escolha de coleção, cadastro de produtos...): linhas com a mesma altura das reais. */
export function SkeletonList({ count = 4, leading, twoLines, trailing, className, label = 'Carregando…' }: SkeletonListProps) {
  const larguras = ['w-2/3', 'w-1/2', 'w-3/5', 'w-2/5', 'w-1/2', 'w-3/4']
  return (
    <div role="status" aria-label={label} className={cn('grid gap-1', className)}>
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="flex items-center gap-3 px-2 py-2.5">
          {leading ? <Skeleton className="size-4 shrink-0 rounded" /> : null}
          <div className="min-w-0 flex-1 space-y-1.5">
            <Skeleton className={cn('h-4', larguras[i % larguras.length])} />
            {twoLines ? <Skeleton className="h-3 w-1/3" /> : null}
          </div>
          {trailing ? <Skeleton className="h-9 w-20 shrink-0" /> : <Skeleton className="h-3 w-14 shrink-0" />}
        </div>
      ))}
    </div>
  )
}

export type SkeletonVariant = 'card' | 'video' | 'produto' | 'grafico' | 'relatorio' | 'analise' | 'linha-tabela'

interface SkeletonBlockProps {
  /** Forma do conteúdo que vai chegar. */
  variant: SkeletonVariant
  /** Quantas repetições (cartões, linhas da tabela...). Padrão 1. */
  count?: number
  /** Colunas da `linha-tabela` (padrão 5). */
  columns?: number
  className?: string
  /** Texto para leitor de tela (padrão "Carregando…"). */
  label?: string
}

/**
 * Esqueleto com a cara do layout que vai chegar, para a tela não "pular" quando os dados chegam.
 * Os cartões repetidos (`card`, `video`, `produto`) saem como irmãos: coloque dentro da sua grade.
 */
export function SkeletonBlock({ variant, count = 1, columns = 5, className, label = 'Carregando…' }: SkeletonBlockProps) {
  const itens = Array.from({ length: count }, (_, i) => i)
  if (variant === 'linha-tabela') {
    return (
      <div role="status" aria-label={label} className={cn('divide-y', className)}>
        {itens.map((i) => (
          <div key={i} className="grid items-center gap-4 px-3 py-3" style={{ gridTemplateColumns: `2fr repeat(${Math.max(1, columns - 1)}, 1fr)` }}>
            <div className="flex items-center gap-3">
              <Skeleton className="size-8 shrink-0 rounded-full" />
              <Skeleton className="h-4 w-3/4" />
            </div>
            {Array.from({ length: Math.max(1, columns - 1) }, (_, j) => (
              <Skeleton key={j} className="h-4 w-2/3" />
            ))}
          </div>
        ))}
      </div>
    )
  }
  return (
    <>
      {itens.map((i) => (
        <div key={i} role={i === 0 ? 'status' : undefined} aria-label={i === 0 ? label : undefined} className={cn(FORMAS[variant].casca, className)}>
          {FORMAS[variant].miolo}
        </div>
      ))}
    </>
  )
}

const FORMAS: Record<Exclude<SkeletonVariant, 'linha-tabela'>, { casca: string; miolo: ReactNode }> = {
  // Cartão genérico: título, duas linhas e um rodapé.
  card: {
    casca: 'flex flex-col gap-3 rounded-lg border bg-card p-4',
    miolo: (
      <>
        <Skeleton className="h-5 w-2/3" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-5/6" />
        <Skeleton className="mt-2 h-8 w-28" />
      </>
    ),
  },
  // Cartão de criativo: selo, miniatura 4:4.1, nota, anunciante, números e rodapé.
  video: {
    casca: 'flex flex-col gap-2.5 rounded-lg border bg-card p-3',
    miolo: (
      <>
        <div className="flex min-h-8 items-center">
          <Skeleton className="h-5 w-24 rounded-full" />
        </div>
        <Skeleton className="aspect-[4/4.1] w-full" />
        <Skeleton className="h-7 w-full" />
        <div className="flex flex-col gap-1">
          <Skeleton className="h-4 w-2/3" />
          <Skeleton className="h-3 w-1/2" />
        </div>
        <div className="grid grid-cols-4 gap-2">
          {[0, 1, 2, 3].map((j) => (
            <Skeleton key={j} className="h-9" />
          ))}
        </div>
        <div className="flex flex-col gap-1.5 border-t border-border/60 pt-2">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-3/4" />
        </div>
      </>
    ),
  },
  // Cartão de produto: imagem 64 px com nome e preço, termômetro, contagens e três miniaturas.
  produto: {
    casca: 'flex flex-col gap-3 rounded-lg border bg-card p-3',
    miolo: (
      <>
        <div className="flex gap-3">
          <Skeleton className="size-16 shrink-0" />
          <div className="flex-1 space-y-2">
            <Skeleton className="h-4 w-3/4" />
            <Skeleton className="h-3 w-1/2" />
            <Skeleton className="h-4 w-1/3" />
          </div>
        </div>
        <Skeleton className="h-8 w-full" />
        <Skeleton className="h-3 w-2/3" />
        <div className="grid grid-cols-3 gap-2">
          {[0, 1, 2].map((j) => (
            <Skeleton key={j} className="aspect-[4/5]" />
          ))}
        </div>
      </>
    ),
  },
  // Gráfico: título, eixo com barras de alturas variadas e legenda.
  grafico: {
    casca: 'flex flex-col gap-4 rounded-lg border bg-card p-4',
    miolo: (
      <>
        <div className="flex items-center justify-between">
          <Skeleton className="h-5 w-40" />
          <Skeleton className="h-7 w-24" />
        </div>
        <div className="flex h-48 items-end gap-2 border-b border-l border-border/60 pb-1 pl-1">
          {[42, 64, 38, 80, 56, 72, 30, 88, 60, 46, 70, 52].map((h, j) => (
            <Skeleton key={j} className="flex-1 rounded-sm" style={{ height: `${h}%` }} />
          ))}
        </div>
        <div className="flex gap-4">
          <Skeleton className="h-3 w-20" />
          <Skeleton className="h-3 w-24" />
        </div>
      </>
    ),
  },
  // Relatório: título, parágrafos e uma tabela curta de números.
  relatorio: {
    casca: 'flex flex-col gap-4 rounded-lg border bg-card p-5',
    miolo: (
      <>
        <Skeleton className="h-6 w-1/2" />
        <div className="space-y-2">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-11/12" />
          <Skeleton className="h-4 w-4/5" />
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[0, 1, 2, 3].map((j) => (
            <div key={j} className="space-y-1.5 rounded-md bg-elevado p-3">
              <Skeleton className="h-3 w-2/3" />
              <Skeleton className="h-6 w-1/2" />
            </div>
          ))}
        </div>
        <div className="space-y-2">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-3/4" />
        </div>
      </>
    ),
  },
  // Análise de IA: nota com barra, veredito e lista de motivos.
  analise: {
    casca: 'flex flex-col gap-4 rounded-lg border bg-card p-4',
    miolo: (
      <>
        <div className="flex items-center gap-4">
          <Skeleton className="size-14 shrink-0 rounded-full" />
          <div className="flex-1 space-y-2">
            <Skeleton className="h-5 w-1/3" />
            <Skeleton className="h-2 w-full rounded-full" />
          </div>
        </div>
        <Skeleton className="h-8 w-32 rounded-full" />
        <div className="space-y-2.5">
          {[90, 75, 82, 60].map((w, j) => (
            <div key={j} className="flex items-center gap-2">
              <Skeleton className="size-4 shrink-0 rounded-full" />
              <Skeleton className="h-4" style={{ width: `${w}%` }} />
            </div>
          ))}
        </div>
      </>
    ),
  },
}
