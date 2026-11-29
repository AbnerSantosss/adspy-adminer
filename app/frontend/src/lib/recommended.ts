import type { RecommendedParams } from '@/lib/api'
import type { RecommendedSortKey } from '@/lib/types'

/**
 * Filtros da tela Recomendados (`GET /products/recommended`), guardados na URL. Ver
 * [[plano-v4-inteligencia-de-oportunidades]].
 */
export interface RecommendedFilters {
  q: string
  category: string
  /** Nota mínima (padrão 55, o mínimo de "recomendado"). */
  minOpportunity: number
  /** '' = qualquer; 'sinal' ou 'comprovada'. */
  evidence: '' | 'sinal' | 'comprovada'
  /** Adequação ao Brasil mínima, em % (0 = qualquer). */
  minBrFit: number
  /** Saturação máxima, em % (100 = qualquer). */
  maxSaturation: number
  minPriceBrl: number | null
  maxPriceBrl: number | null
  hasPrice: boolean
  minCpaMax: number | null
  favorite: boolean
  /** Mostra também infoproduto, serviço local, finanças e apostas. */
  includeNoise: boolean
  /** "Pronto para o Brasil": nota alta, campeão lá fora, pouco anunciado aqui, margem e sem barreira. */
  readyBr: boolean
  sort: RecommendedSortKey
  page: number
}

export const RECOMMENDED_PAGE_SIZE = 24

export const DEFAULT_RECOMMENDED_FILTERS: RecommendedFilters = {
  q: '',
  category: '',
  minOpportunity: 55,
  evidence: '',
  minBrFit: 0,
  maxSaturation: 100,
  minPriceBrl: null,
  maxPriceBrl: null,
  hasPrice: false,
  minCpaMax: null,
  favorite: false,
  includeNoise: false,
  readyBr: false,
  sort: 'opportunity',
  page: 1,
}

/** Nota mínima do "Pronto para o Brasil" (a API não deixa abaixo disso). */
export const PRONTO_BR_NOTA = 55

/** O que o "Pronto para o Brasil" exige, na ordem em que a tela explica. */
export const PRONTO_BR_CRITERIOS = [
  `Nota de oportunidade de ${PRONTO_BR_NOTA} ou mais, mesmo que a nota mínima escolhida seja menor.`,
  'Campeão lá fora: roda em outro país, com 2 ou mais anunciantes ou no ar há 30 dias ou mais.',
  'Pouco anunciado aqui: no máximo 2 anunciantes no Brasil e saturação de até 50%.',
  'Margem que fecha: pela conta de preço, sobra dinheiro para pagar o anúncio.',
  'Aviso de Anatel ou Inmetro não tira o produto daqui: só aparece no cartão.',
]

export const RECOMMENDED_SORT_OPTIONS: { value: RecommendedSortKey; label: string }[] = [
  { value: 'opportunity', label: 'Maior nota' },
  { value: 'confidence', label: 'Mais confiança' },
  { value: 'br_fit', label: 'Mais adequado ao Brasil' },
  { value: 'saturation', label: 'Menos saturado' },
  { value: 'cpa_max', label: 'Maior CPA máximo' },
  { value: 'price_brl', label: 'Maior preço' },
  { value: 'active_ads', label: 'Mais anúncios ativos' },
  { value: 'newest', label: 'Nota mais recente' },
]

export const NOTA_MINIMA_OPCOES = [
  { value: 0, label: 'Qualquer nota' },
  { value: 40, label: 'A partir de 40' },
  { value: 50, label: 'A partir de 50 (validar)' },
  { value: 55, label: 'A partir de 55 (padrão)' },
  { value: 60, label: 'A partir de 60' },
  { value: 70, label: 'A partir de 70 (modelar)' },
]

const ORDENS = new Set(RECOMMENDED_SORT_OPTIONS.map((o) => o.value))

function num(v: string | null): number | null {
  if (v === null || v.trim() === '') return null
  const n = Number(v)
  return Number.isFinite(n) && n >= 0 ? n : null
}

const limitar = (n: number, min: number, max: number) => Math.min(max, Math.max(min, n))

export function parseRecommendedFilters(sp: URLSearchParams): RecommendedFilters {
  const d = DEFAULT_RECOMMENDED_FILTERS
  const ev = sp.get('evidence')
  const sort = sp.get('sort') as RecommendedSortKey | null
  return {
    q: sp.get('q')?.trim() ?? '',
    category: sp.get('category') ?? '',
    minOpportunity: limitar(num(sp.get('min_opportunity')) ?? d.minOpportunity, 0, 100),
    evidence: ev === 'sinal' || ev === 'comprovada' ? ev : '',
    minBrFit: limitar(num(sp.get('min_br_fit')) ?? 0, 0, 100),
    maxSaturation: limitar(num(sp.get('max_saturation')) ?? 100, 0, 100),
    minPriceBrl: num(sp.get('min_price_brl')),
    maxPriceBrl: num(sp.get('max_price_brl')),
    hasPrice: sp.get('has_price') === 'true',
    minCpaMax: num(sp.get('min_cpa_max')),
    favorite: sp.get('favorite') === 'true',
    includeNoise: sp.get('include_noise') === 'true',
    readyBr: sp.get('ready_br') === 'true',
    sort: sort && ORDENS.has(sort) ? sort : d.sort,
    page: Math.max(1, Math.floor(num(sp.get('page')) ?? 1)),
  }
}

export function recommendedFiltersToSearchParams(f: RecommendedFilters): URLSearchParams {
  const d = DEFAULT_RECOMMENDED_FILTERS
  const sp = new URLSearchParams()
  if (f.q) sp.set('q', f.q)
  if (f.category) sp.set('category', f.category)
  if (f.minOpportunity !== d.minOpportunity) sp.set('min_opportunity', String(f.minOpportunity))
  if (f.evidence) sp.set('evidence', f.evidence)
  if (f.minBrFit > 0) sp.set('min_br_fit', String(f.minBrFit))
  if (f.maxSaturation < 100) sp.set('max_saturation', String(f.maxSaturation))
  if (f.minPriceBrl !== null) sp.set('min_price_brl', String(f.minPriceBrl))
  if (f.maxPriceBrl !== null) sp.set('max_price_brl', String(f.maxPriceBrl))
  if (f.hasPrice) sp.set('has_price', 'true')
  if (f.minCpaMax !== null) sp.set('min_cpa_max', String(f.minCpaMax))
  if (f.favorite) sp.set('favorite', 'true')
  if (f.includeNoise) sp.set('include_noise', 'true')
  if (f.readyBr) sp.set('ready_br', 'true')
  if (f.sort !== d.sort) sp.set('sort', f.sort)
  if (f.page > 1) sp.set('page', String(f.page))
  return sp
}

/** Parâmetros da API. `mercado` (países do topo) vira `country`. Percentuais viram 0-1. */
export function recommendedFiltersToApiParams(f: RecommendedFilters, mercado: string[] = []): RecommendedParams {
  const p: RecommendedParams = {
    min_opportunity: f.minOpportunity,
    sort: f.sort,
    page: f.page,
    page_size: RECOMMENDED_PAGE_SIZE,
  }
  if (f.q) p.q = f.q
  if (f.category) p.category = [f.category]
  if (f.evidence) p.evidence = [f.evidence]
  if (f.minBrFit > 0) p.min_br_fit = f.minBrFit / 100
  if (f.maxSaturation < 100) p.max_saturation = f.maxSaturation / 100
  if (f.minPriceBrl !== null) p.min_price_brl = f.minPriceBrl
  if (f.maxPriceBrl !== null) p.max_price_brl = f.maxPriceBrl
  if (f.hasPrice) p.has_price = true
  if (f.minCpaMax !== null) p.min_cpa_max = f.minCpaMax
  if (f.favorite) p.favorite = true
  if (f.includeNoise) p.exclude_noise = false
  if (f.readyBr) p.ready_br = true
  if (mercado.length) p.country = mercado
  return p
}

/** Filtros que ficam no painel "Mais filtros" (fora a busca, a categoria, a nota e a ordem). */
export function moreRecommendedFilterCount(f: RecommendedFilters): number {
  let n = 0
  if (f.evidence) n++
  if (f.minBrFit > 0) n++
  if (f.maxSaturation < 100) n++
  if (f.minPriceBrl !== null || f.maxPriceBrl !== null) n++
  if (f.hasPrice) n++
  if (f.minCpaMax !== null) n++
  if (f.favorite) n++
  if (f.includeNoise) n++
  return n
}

export function activeRecommendedFilterCount(f: RecommendedFilters): number {
  const d = DEFAULT_RECOMMENDED_FILTERS
  let n = moreRecommendedFilterCount(f)
  if (f.q) n++
  if (f.category) n++
  if (f.minOpportunity !== d.minOpportunity) n++
  if (f.readyBr) n++
  return n
}
