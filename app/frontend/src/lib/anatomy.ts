import type { AnatomyBlock } from './types'

/**
 * Cor de cada tipo de bloco da estrutura do anúncio (a IA escolhe o nome; aqui só agrupamos por palavra).
 * As cores são variáveis de tema (`--bloco-*` em index.css): claras no tema claro, médias no escuro,
 * sempre com texto escuro por cima.
 */
const CORES: { palavras: string[]; classe: string }[] = [
  { palavras: ['gancho', 'abertura', 'hook'], classe: 'bg-bloco-gancho text-bloco-foreground' },
  { palavras: ['problema', 'dor', 'agita'], classe: 'bg-bloco-problema text-bloco-foreground' },
  { palavras: ['solucao', 'solução', 'mecanismo', 'produto', 'apresenta'], classe: 'bg-bloco-solucao text-bloco-foreground' },
  { palavras: ['prova', 'depoimento', 'resultado', 'demonstra'], classe: 'bg-bloco-prova text-bloco-foreground' },
  { palavras: ['oferta', 'preco', 'preço', 'bonus', 'bônus'], classe: 'bg-bloco-oferta text-bloco-foreground' },
  { palavras: ['garantia', 'risco'], classe: 'bg-bloco-garantia text-bloco-foreground' },
  { palavras: ['urgencia', 'urgência', 'escassez'], classe: 'bg-bloco-urgencia text-bloco-foreground' },
  { palavras: ['chamada', 'cta', 'fechamento', 'acao', 'ação'], classe: 'bg-bloco-chamada text-bloco-foreground' },
]

const CINZA = 'bg-bloco-outro text-bloco-foreground'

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
