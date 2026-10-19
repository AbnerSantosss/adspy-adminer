/**
 * Categorias de produto do plano v4 (espelho de `adspy.taxonomy.LABELS`). A API não tem rota que
 * liste as categorias, por isso a lista fica aqui. Categorias de ruído (infoproduto, serviço
 * local, imóveis, finanças e apostas) nunca viram `category`: ficam de fora.
 */

export interface Categoria {
  key: string
  label: string
  /** Nicho prioritário (configuração `priority_categories`). */
  prioritaria?: boolean
}

export const CATEGORIAS: readonly Categoria[] = [
  { key: 'desempenho_masculino', label: 'Desempenho masculino', prioritaria: true },
  { key: 'calvicie', label: 'Calvície e queda de cabelo', prioritaria: true },
  { key: 'emagrecimento', label: 'Emagrecimento', prioritaria: true },
  { key: 'beleza_skincare', label: 'Beleza e skincare' },
  { key: 'saude_dor_articular', label: 'Saúde, dor e articulações' },
  { key: 'casa_utilidades', label: 'Casa e utilidades' },
  { key: 'pet', label: 'Pet' },
  { key: 'fitness', label: 'Fitness' },
  { key: 'infantil', label: 'Infantil e bebê' },
  { key: 'eletronicos_gadgets', label: 'Eletrônicos e gadgets' },
  { key: 'moda_acessorios', label: 'Moda e acessórios' },
  { key: 'sono_ansiedade', label: 'Sono e ansiedade' },
  { key: 'diabetes_glicemia', label: 'Diabetes e glicemia' },
  { key: 'visao_audicao', label: 'Visão e audição' },
  { key: 'outros', label: 'Outros' },
]

const POR_CHAVE = new Map(CATEGORIAS.map((c) => [c.key, c]))

/** Nome da categoria em português (a chave crua quando não conhecida). */
export function nomeDaCategoria(key: string | null | undefined): string | null {
  if (!key) return null
  return POR_CHAVE.get(key)?.label ?? key.replace(/_/g, ' ')
}

export function categoriaPrioritaria(key: string | null | undefined): boolean {
  return !!key && !!POR_CHAVE.get(key)?.prioritaria
}

/** Limites do veredito de regra (configuração `opportunity_thresholds`). */
export const LIMITES_OPORTUNIDADE = { modelar: 70, validar: 50, recomendado: 55 } as const

/** Faixas para `ScoreBar`/`faixaDaNota`: abaixo de 50 fraca, 50-69 média, 70+ forte. */
export const FAIXAS_OPORTUNIDADE = { media: 50, alta: 70 } as const
