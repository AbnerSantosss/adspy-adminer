import type { AnatomyBlock } from './types'

/** Cor de cada tipo de bloco da estrutura do anúncio (a IA escolhe o nome; aqui só agrupamos por palavra). */
const CORES: { palavras: string[]; classe: string }[] = [
  { palavras: ['gancho', 'abertura', 'hook'], classe: 'bg-amber-500 text-amber-950' },
  { palavras: ['problema', 'dor', 'agita'], classe: 'bg-red-500 text-white' },
  { palavras: ['solucao', 'solução', 'mecanismo', 'produto', 'apresenta'], classe: 'bg-sky-500 text-sky-950' },
  { palavras: ['prova', 'depoimento', 'resultado', 'demonstra'], classe: 'bg-emerald-500 text-emerald-950' },
  { palavras: ['oferta', 'preco', 'preço', 'bonus', 'bônus'], classe: 'bg-violet-500 text-white' },
  { palavras: ['garantia', 'risco'], classe: 'bg-teal-500 text-teal-950' },
  { palavras: ['urgencia', 'urgência', 'escassez'], classe: 'bg-orange-500 text-orange-950' },
  { palavras: ['chamada', 'cta', 'fechamento', 'acao', 'ação'], classe: 'bg-pink-500 text-pink-950' },
]

const CINZA = 'bg-zinc-500 text-white'

export function corDoBloco(nome: string): string {
  const n = nome.toLowerCase()
  return CORES.find((c) => c.palavras.some((p) => n.includes(p)))?.classe ?? CINZA
}

/** Blocos válidos, em ordem de tempo, com a duração já calculada (mínimo de 0,5 s para o bloco ser clicável). */
export function blocosDaEstrutura(estrutura: AnatomyBlock[] | null | undefined) {
  const lista = (estrutura ?? [])
    .filter((b) => Number.isFinite(b.inicio_s) && Number.isFinite(b.fim_s))
    .sort((a, b) => a.inicio_s - b.inicio_s)
    .map((b) => ({ ...b, duracao: Math.max(0.5, b.fim_s - b.inicio_s) }))
  const total = lista.reduce((soma, b) => soma + b.duracao, 0)
  return { blocos: lista, total }
}
