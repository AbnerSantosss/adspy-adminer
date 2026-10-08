import { Fragment, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

/**
 * Renderizador mínimo de Markdown, sem biblioteca: títulos (#), listas (- * 1.), citações (>),
 * linha (---), tabelas simples (|), negrito, itálico e código em linha. Nunca injeta HTML.
 */

function emLinha(texto: string, chave: string): ReactNode[] {
  const partes: ReactNode[] = []
  const re = /(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*\s][^*]*\*|_[^_\s][^_]*_)/g
  let ultimo = 0
  let n = 0
  for (const m of texto.matchAll(re)) {
    const i = m.index ?? 0
    if (i > ultimo) partes.push(texto.slice(ultimo, i))
    const t = m[0]
    const k = `${chave}-${n++}`
    if (t.startsWith('**') || t.startsWith('__')) {
      partes.push(<strong key={k}>{emLinha(t.slice(2, -2), k)}</strong>)
    } else if (t.startsWith('`')) {
      partes.push(
        <code key={k} className="rounded bg-muted px-1 py-0.5 text-[0.85em]">
          {t.slice(1, -1)}
        </code>,
      )
    } else {
      partes.push(<em key={k}>{t.slice(1, -1)}</em>)
    }
    ultimo = i + t.length
  }
  if (ultimo < texto.length) partes.push(texto.slice(ultimo))
  return partes
}

type Bloco =
  | { tipo: 'titulo'; nivel: number; texto: string }
  | { tipo: 'lista'; ordenada: boolean; itens: string[] }
  | { tipo: 'citacao'; linhas: string[] }
  | { tipo: 'paragrafo'; linhas: string[] }
  | { tipo: 'tabela'; linhas: string[][] }
  | { tipo: 'regua' }

const reLista = /^\s*([-*+]|\d+[.)])\s+(.*)$/
const reTitulo = /^(#{1,6})\s+(.*)$/
const celulas = (l: string) =>
  l
    .trim()
    .replace(/^\||\|$/g, '')
    .split('|')
    .map((c) => c.trim())

function analisarMarkdown(md: string): Bloco[] {
  const linhas = md.replace(/\r\n?/g, '\n').split('\n')
  const blocos: Bloco[] = []
  let i = 0
  while (i < linhas.length) {
    const linha = linhas[i]
    if (linha.trim() === '') {
      i++
      continue
    }
    const t = reTitulo.exec(linha)
    if (t) {
      blocos.push({ tipo: 'titulo', nivel: t[1].length, texto: t[2].trim() })
      i++
      continue
    }
    if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(linha)) {
      blocos.push({ tipo: 'regua' })
      i++
      continue
    }
    if (linha.trim().startsWith('|')) {
      const tabela: string[][] = []
      while (i < linhas.length && linhas[i].trim().startsWith('|')) {
        const c = celulas(linhas[i])
        if (!c.every((x) => /^:?-{2,}:?$/.test(x))) tabela.push(c)
        i++
      }
      blocos.push({ tipo: 'tabela', linhas: tabela })
      continue
    }
    if (reLista.test(linha)) {
      const ordenada = /^\s*\d/.test(linha)
      const itens: string[] = []
      while (i < linhas.length && reLista.test(linhas[i])) {
        itens.push((reLista.exec(linhas[i]) as RegExpExecArray)[2])
        i++
      }
      blocos.push({ tipo: 'lista', ordenada, itens })
      continue
    }
    if (linha.trim().startsWith('>')) {
      const q: string[] = []
      while (i < linhas.length && linhas[i].trim().startsWith('>')) {
        q.push(linhas[i].replace(/^\s*>\s?/, ''))
        i++
      }
      blocos.push({ tipo: 'citacao', linhas: q })
      continue
    }
    const p: string[] = []
    while (
      i < linhas.length &&
      linhas[i].trim() !== '' &&
      !reTitulo.test(linhas[i]) &&
      !reLista.test(linhas[i]) &&
      !linhas[i].trim().startsWith('>') &&
      !linhas[i].trim().startsWith('|')
    ) {
      p.push(linhas[i])
      i++
    }
    blocos.push({ tipo: 'paragrafo', linhas: p })
  }
  return blocos
}

const TITULO: Record<number, string> = {
  1: 'mt-4 text-lg font-semibold',
  2: 'mt-4 text-base font-semibold',
  3: 'mt-3 text-sm font-semibold',
}

function Linhas({ linhas, chave }: { linhas: string[]; chave: string }) {
  return (
    <>
      {linhas.map((l, j) => (
        <Fragment key={j}>
          {j > 0 ? <br /> : null}
          {emLinha(l, `${chave}-${j}`)}
        </Fragment>
      ))}
    </>
  )
}

export function MarkdownLite({ texto, className }: { texto: string; className?: string }) {
  const blocos = analisarMarkdown(texto)
  return (
    <div className={cn('grid gap-2 text-sm leading-relaxed', className)}>
      {blocos.map((b, i) => {
        const k = `b${i}`
        switch (b.tipo) {
          case 'titulo':
            return (
              <p
                key={k}
                role="heading"
                aria-level={Math.min(b.nivel + 2, 6)}
                className={TITULO[b.nivel] ?? 'mt-2 text-sm font-semibold'}
              >
                {emLinha(b.texto, k)}
              </p>
            )
          case 'lista': {
            const Tag = b.ordenada ? 'ol' : 'ul'
            return (
              <Tag key={k} className={cn('grid gap-1 pl-5', b.ordenada ? 'list-decimal' : 'list-disc')}>
                {b.itens.map((it, j) => (
                  <li key={j}>{emLinha(it, `${k}-${j}`)}</li>
                ))}
              </Tag>
            )
          }
          case 'citacao':
            return (
              <blockquote key={k} className="border-l-2 pl-3 text-muted-foreground">
                <Linhas linhas={b.linhas} chave={k} />
              </blockquote>
            )
          case 'regua':
            return <hr key={k} className="my-2" />
          case 'tabela':
            return (
              <div key={k} className="overflow-x-auto">
                <table className="w-full border-collapse text-xs">
                  <tbody>
                    {b.linhas.map((linha, r) => (
                      <tr key={r} className={r === 0 ? 'bg-muted/60 font-medium' : undefined}>
                        {linha.map((c, j) => (
                          <td key={j} className="border px-2 py-1 align-top">
                            {emLinha(c, `${k}-${r}-${j}`)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          default:
            return (
              <p key={k}>
                <Linhas linhas={b.linhas} chave={k} />
              </p>
            )
        }
      })}
    </div>
  )
}
