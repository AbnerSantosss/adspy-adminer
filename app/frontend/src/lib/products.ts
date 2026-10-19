import type { ProductSortKey, TempBand } from './types'

/** Faixas de temperatura (criativos-campeoes-e-modelagem §6). Cor por faixa, via variáveis de tema (index.css). */
export interface BandInfo {
  value: TempBand
  label: string
  /** Faixa em °C, para a legenda. */
  faixa: string
  /** Cor da barra. */
  bar: string
  /** Cor do texto do número. */
  text: string
}

export const BANDAS: Record<TempBand, BandInfo> = {
  teste: { value: 'teste', label: 'Em teste', faixa: '0 a 49 °C', bar: 'bg-muted-foreground', text: 'text-muted-foreground' },
  aquecendo: {
    value: 'aquecendo',
    label: 'Aquecendo',
    faixa: '50 a 74 °C',
    bar: 'bg-aviso',
    text: 'text-aviso',
  },
  muito_quente: {
    value: 'muito_quente',
    label: 'Muito quente',
    faixa: '75 a 89 °C',
    bar: 'bg-quente',
    text: 'text-quente',
  },
  fervendo: { value: 'fervendo', label: 'Fervendo', faixa: '90 a 100 °C', bar: 'bg-perigo', text: 'text-perigo' },
}

export function bandaDaTemperatura(t: number | null | undefined): TempBand {
  if (t === null || t === undefined || Number.isNaN(t)) return 'teste'
  if (t >= 90) return 'fervendo'
  if (t >= 75) return 'muito_quente'
  if (t >= 50) return 'aquecendo'
  return 'teste'
}

export function infoDaBanda(band: string | null | undefined, t?: number | null): BandInfo {
  if (band && band in BANDAS) return BANDAS[band as TempBand]
  return BANDAS[bandaDaTemperatura(t)]
}

export const PRODUCT_SORT_OPTIONS: { value: ProductSortKey; label: string }[] = [
  { value: 'temperature', label: 'Temperatura' },
  { value: 'active_ads', label: 'Mais anúncios' },
  { value: 'active_creatives', label: 'Mais criativos' },
  { value: 'growth', label: 'Maior crescimento' },
  { value: 'newest', label: 'Mais recentes' },
  { value: 'opportunity', label: 'Nota de oportunidade' },
]

export const OPORTUNIDADE_MINIMA_OPCOES: { value: number; label: string }[] = [
  { value: 0, label: 'Qualquer nota' },
  { value: 40, label: 'A partir de 40' },
  { value: 50, label: 'A partir de 50 (validar)' },
  { value: 55, label: 'A partir de 55 (recomendado)' },
  { value: 70, label: 'A partir de 70 (modelar)' },
]

export const TEMPERATURA_MINIMA_OPCOES: { value: number; label: string }[] = [
  { value: 0, label: 'Qualquer temperatura' },
  { value: 50, label: 'A partir de 50 °C (aquecendo)' },
  { value: 75, label: 'A partir de 75 °C (muito quente)' },
  { value: 90, label: 'A partir de 90 °C (fervendo)' },
]

export const PRODUCT_PAGE_SIZE = 24

/** Filtros da tela Quentes. Moram na URL. */
export interface ProductFilters {
  q: string
  country: string
  minTemp: number
  minPrice: number | null
  maxPrice: number | null
  checkout: string
  infoPlatform: string
  storePlatform: string
  vslPlayer: string
  niche: string
  favorite: boolean
  /** Plano v4: categoria do produto (chave de `lib/categories`). */
  category: string
  /** Esconde infoproduto, serviço local, imóveis, finanças e apostas. */
  excludeNoise: boolean
  /** Preço convertido para reais. */
  minPriceBrl: number | null
  maxPriceBrl: number | null
  /** Nota de oportunidade mínima (0 = qualquer). */
  minOpportunity: number
  sort: ProductSortKey
  page: number
}

export const DEFAULT_PRODUCT_FILTERS: ProductFilters = {
  q: '',
  country: '',
  minTemp: 0,
  minPrice: null,
  maxPrice: null,
  checkout: '',
  infoPlatform: '',
  storePlatform: '',
  vslPlayer: '',
  niche: '',
  favorite: false,
  category: '',
  excludeNoise: false,
  minPriceBrl: null,
  maxPriceBrl: null,
  minOpportunity: 0,
  sort: 'temperature',
  page: 1,
}

const SORTS = PRODUCT_SORT_OPTIONS.map((o) => o.value)

function numOrNull(value: string | null): number | null {
  if (value === null || value === '') return null
  const n = Number(value.replace(',', '.'))
  return Number.isFinite(n) && n >= 0 ? n : null
}

export function parseProductFilters(sp: URLSearchParams): ProductFilters {
  const sort = sp.get('sort') as ProductSortKey | null
  const page = numOrNull(sp.get('page'))
  return {
    q: sp.get('q')?.trim() ?? '',
    country: (sp.get('country') ?? '').toUpperCase(),
    minTemp: Math.min(100, numOrNull(sp.get('min_temp')) ?? 0),
    minPrice: numOrNull(sp.get('min_price')),
    maxPrice: numOrNull(sp.get('max_price')),
    checkout: sp.get('checkout') ?? '',
    infoPlatform: sp.get('info_platform') ?? '',
    storePlatform: sp.get('store_platform') ?? '',
    vslPlayer: sp.get('vsl_player') ?? '',
    niche: sp.get('niche') ?? '',
    favorite: sp.get('favorite') === 'true',
    category: sp.get('category') ?? '',
    excludeNoise: sp.get('exclude_noise') === 'true',
    minPriceBrl: numOrNull(sp.get('min_price_brl')),
    maxPriceBrl: numOrNull(sp.get('max_price_brl')),
    minOpportunity: Math.min(100, numOrNull(sp.get('min_opportunity')) ?? 0),
    sort: sort && SORTS.includes(sort) ? sort : DEFAULT_PRODUCT_FILTERS.sort,
    page: page && page >= 1 ? Math.floor(page) : 1,
  }
}

export function productFiltersToSearchParams(f: ProductFilters): URLSearchParams {
  const sp = new URLSearchParams()
  if (f.q) sp.set('q', f.q)
  if (f.country) sp.set('country', f.country)
  if (f.minTemp > 0) sp.set('min_temp', String(f.minTemp))
  if (f.minPrice !== null) sp.set('min_price', String(f.minPrice))
  if (f.maxPrice !== null) sp.set('max_price', String(f.maxPrice))
  if (f.checkout) sp.set('checkout', f.checkout)
  if (f.infoPlatform) sp.set('info_platform', f.infoPlatform)
  if (f.storePlatform) sp.set('store_platform', f.storePlatform)
  if (f.vslPlayer) sp.set('vsl_player', f.vslPlayer)
  if (f.niche) sp.set('niche', f.niche)
  if (f.favorite) sp.set('favorite', 'true')
  if (f.category) sp.set('category', f.category)
  if (f.excludeNoise) sp.set('exclude_noise', 'true')
  if (f.minPriceBrl !== null) sp.set('min_price_brl', String(f.minPriceBrl))
  if (f.maxPriceBrl !== null) sp.set('max_price_brl', String(f.maxPriceBrl))
  if (f.minOpportunity > 0) sp.set('min_opportunity', String(f.minOpportunity))
  if (f.sort !== DEFAULT_PRODUCT_FILTERS.sort) sp.set('sort', f.sort)
  if (f.page > 1) sp.set('page', String(f.page))
  return sp
}

/** `mercado` é o mercado escolhido no topo; ganha do `country` antigo da URL. */
export function productFiltersToApiParams(
  f: ProductFilters,
  mercado: string[] = [],
): Record<string, string | number | boolean | string[]> {
  const params: Record<string, string | number | boolean | string[]> = {
    sort: f.sort,
    page: f.page,
    page_size: PRODUCT_PAGE_SIZE,
  }
  if (f.q) params.q = f.q
  if (mercado.length) params.country = mercado
  else if (f.country) params.country = f.country
  if (f.minTemp > 0) params.min_temp = f.minTemp
  if (f.minPrice !== null) params.min_price = f.minPrice
  if (f.maxPrice !== null) params.max_price = f.maxPrice
  if (f.checkout) params.checkout = f.checkout
  if (f.infoPlatform) params.info_platform = f.infoPlatform
  if (f.storePlatform) params.store_platform = f.storePlatform
  if (f.vslPlayer) params.vsl_player = f.vslPlayer
  if (f.niche) params.niche = f.niche
  if (f.favorite) params.favorite = true
  if (f.category) params.category = [f.category]
  if (f.excludeNoise) params.exclude_noise = true
  if (f.minPriceBrl !== null) params.min_price_brl = f.minPriceBrl
  if (f.maxPriceBrl !== null) params.max_price_brl = f.maxPriceBrl
  if (f.minOpportunity > 0) params.min_opportunity = f.minOpportunity
  return params
}

/** Quantos filtros (fora ordenação e página) estão ligados. */
export function activeProductFilterCount(f: ProductFilters): number {
  let n = 0
  if (f.q) n++
  if (f.minTemp > 0) n++
  if (f.minPrice !== null || f.maxPrice !== null) n++
  if (f.checkout) n++
  if (f.infoPlatform) n++
  if (f.storePlatform) n++
  if (f.vslPlayer) n++
  if (f.niche) n++
  if (f.favorite) n++
  if (f.category) n++
  if (f.excludeNoise) n++
  if (f.minPriceBrl !== null || f.maxPriceBrl !== null) n++
  if (f.minOpportunity > 0) n++
  return n
}

/** Nome mostrado do produto: título, ou domínio, ou o número. */
export function nomeDoProduto(p: { title: string | null; domain: string | null; id: number }): string {
  return p.title?.trim() || p.domain || `Produto ${p.id}`
}
