import { normalizarPaises } from './market'
import type { AbaRapida } from './selos'
import type { SortKey, StatusFilter } from './types'

/** Filtros da grade de criativos. Moram na URL (query string). */
export interface CreativeFilters {
  q: string
  /** Mercado: lista de países. Vazia = todos. Vem do seletor "Mercado" do topo. */
  country: string[]
  status: StatusFilter
  badge: string[]
  format: string[]
  sort: SortKey
  page: number
  /** Chave "Mostrar não qualificados". */
  includeUnqualified: boolean
  /** Tipo de destino; só vale com `includeUnqualified` ligado. */
  destination: string
  minDays: number | null
  maxDays: number | null
  minAds: number | null
  minReplicas: number | null
  favorite: boolean
  /** Só criativos de uma página anunciante (id interno). */
  pageId: number | null
  /** Só criativos de um produto (id interno). */
  productId: number | null
  /** Só criativos de um concorrente (id interno). */
  competitorId: number | null
  /** Só criativos que começaram a partir desta data (AAAA-MM-DD). */
  startedAfter: string
  checkout: string
  infoPlatform: string
  storePlatform: string
  vslPlayer: string
  /** Só criativos com o vídeo já arquivado no disco. */
  hasVideoArchived: boolean
  /** Só criativos que a IA já analisou. */
  hasAnalysis: boolean
  /** Só criativos com a fala transcrita. */
  hasTranscript: boolean
  /** Só criativos de uma coleção (id interno). */
  collectionId: number | null
  /* ---- plano v3 ---- */
  /** dropshipping | infoproduto | outros ('' = todos). */
  offerType: string
  /** Gatilhos de oferta agressiva no texto (frete grátis, pague na entrega…). */
  trigger: string[]
  /** Assunto do nicho adulto (impotência, calvície…); 'todos' = o nicho inteiro, '' = sem filtro. */
  adultNiche: string
  /** Assunto do nicho black de saúde e bem-estar (emagrecimento, diabetes…); 'todos' = o nicho inteiro, '' = sem filtro. */
  healthNiche: string
  /** Categoria da página anunciante (nicho que a Meta informa). */
  pageCategory: string[]
  language: string[]
  /** Texto do botão do anúncio. */
  cta: string
  /** lida | com_erro | nao_lida ('' = todas). */
  landingStatus: string
  /** Faixa mínima de impressões publicada pela Meta (índice). */
  minImpressionsIndex: number | null
  minPageLikes: number | null
  /** Crescimento mínimo em 7 dias, em %. */
  minGrowthPct: number | null
  /** Só os que cresceram de verdade (7 dias ou 72 horas). */
  growing: boolean
  /** Só os que têm alcance na Europa publicado. */
  hasEuReach: boolean
  /* ---- plano v4 ---- */
  /** Categoria do produto (chave de `lib/categories`). */
  category: string
  /** Esconde infoproduto, serviço local, imóveis, finanças e apostas. */
  excludeNoise: boolean
  /** Preço do produto convertido para reais. */
  minPriceBrl: number | null
  maxPriceBrl: number | null
}

/** 24 por página: a grade fecha em 2, 3, 4 ou 6 colunas e a página não pesa. */
export const PAGE_SIZE = 24

export const DEFAULT_FILTERS: CreativeFilters = {
  q: '',
  country: [],
  status: 'active',
  badge: [],
  format: [],
  sort: 'score',
  page: 1,
  includeUnqualified: false,
  destination: 'all',
  minDays: null,
  maxDays: null,
  minAds: null,
  minReplicas: null,
  favorite: false,
  pageId: null,
  productId: null,
  competitorId: null,
  startedAfter: '',
  checkout: '',
  infoPlatform: '',
  storePlatform: '',
  vslPlayer: '',
  hasVideoArchived: false,
  hasAnalysis: false,
  hasTranscript: false,
  collectionId: null,
  offerType: '',
  trigger: [],
  adultNiche: '',
  healthNiche: '',
  pageCategory: [],
  language: [],
  cta: '',
  landingStatus: '',
  minImpressionsIndex: null,
  minPageLikes: null,
  minGrowthPct: null,
  growing: false,
  hasEuReach: false,
  category: '',
  excludeNoise: false,
  minPriceBrl: null,
  maxPriceBrl: null,
}

/** Só ordens que o sistema mede de verdade (plano v3, E-05). */
export const SORT_OPTIONS: { value: SortKey; label: string }[] = [
  { value: 'score', label: 'Nota' },
  { value: 'growth', label: 'Maior crescimento' },
  { value: 'active_ads', label: 'Mais variações' },
  { value: 'days', label: 'Mais dias ativo' },
  { value: 'newest', label: 'Mais recentes' },
  { value: 'replicas', label: 'Mais copiados' },
  { value: 'impressions', label: 'Mais impressões (dado da Meta)' },
  { value: 'eu_reach', label: 'Maior alcance na Europa' },
]

export const STATUS_OPTIONS: { value: StatusFilter; label: string }[] = [
  { value: 'active', label: 'Ativos' },
  { value: 'inactive', label: 'Pausados' },
  { value: 'all', label: 'Todos' },
]

export const DESTINATION_OPTIONS: { value: string; label: string }[] = [
  { value: 'all', label: 'Todos os destinos' },
  { value: 'site', label: 'Site' },
  { value: 'whatsapp', label: 'WhatsApp' },
  { value: 'social', label: 'Redes sociais' },
  { value: 'app', label: 'Aplicativo' },
  { value: 'marketplace', label: 'Loja online (marketplace)' },
  { value: 'sem_link', label: 'Sem link' },
]

export const OFFER_TYPE_OPTIONS: { value: string; label: string }[] = [
  { value: 'dropshipping', label: 'Dropshipping' },
  { value: 'infoproduto', label: 'Infoproduto' },
  { value: 'outros', label: 'Outros' },
]

export const LANDING_STATUS_OPTIONS: { value: string; label: string }[] = [
  { value: 'lida', label: 'Página de venda lida' },
  { value: 'com_erro', label: 'Página de venda com erro' },
  { value: 'nao_lida', label: 'Página de venda ainda não lida' },
]

const SORTS = SORT_OPTIONS.map((o) => o.value)
const STATUSES = STATUS_OPTIONS.map((o) => o.value)
const OFFER_TYPES = OFFER_TYPE_OPTIONS.map((o) => o.value)
const LANDING_STATUSES = LANDING_STATUS_OPTIONS.map((o) => o.value)

function intOrNull(value: string | null): number | null {
  if (value === null || value === '') return null
  const n = Number.parseInt(value, 10)
  return Number.isFinite(n) && n >= 0 ? n : null
}

function listParam(sp: URLSearchParams, key: string): string[] {
  return sp
    .getAll(key)
    .flatMap((v) => v.split(','))
    .map((v) => v.trim())
    .filter(Boolean)
}

/** URL → filtros (valores inválidos caem no padrão). */
export function parseFilters(sp: URLSearchParams): CreativeFilters {
  const status = sp.get('status') as StatusFilter | null
  const sort = sp.get('sort') as SortKey | null
  const page = intOrNull(sp.get('page'))
  const tipo = sp.get('offer_type') ?? ''
  const leitura = sp.get('landing_status') ?? ''
  return {
    q: sp.get('q')?.trim() ?? '',
    country: normalizarPaises(sp.getAll('country')),
    status: status && STATUSES.includes(status) ? status : DEFAULT_FILTERS.status,
    badge: listParam(sp, 'badge'),
    format: listParam(sp, 'format'),
    sort: sort && SORTS.includes(sort) ? sort : DEFAULT_FILTERS.sort,
    page: page && page > 0 ? page : 1,
    includeUnqualified: sp.get('include_unqualified') === 'true',
    destination: sp.get('destination') || DEFAULT_FILTERS.destination,
    minDays: intOrNull(sp.get('min_days')),
    maxDays: intOrNull(sp.get('max_days')),
    // as receitas prontas gravam `min_active_ads`; a tela antiga gravava `min_ads`
    minAds: intOrNull(sp.get('min_ads')) ?? intOrNull(sp.get('min_active_ads')),
    minReplicas: intOrNull(sp.get('min_replicas')),
    favorite: sp.get('favorite') === 'true',
    pageId: intOrNull(sp.get('page_id')),
    productId: intOrNull(sp.get('product_id')),
    competitorId: intOrNull(sp.get('competitor_id')),
    startedAfter: /^\d{4}-\d{2}-\d{2}$/.test(sp.get('started_after') ?? '') ? (sp.get('started_after') as string) : '',
    checkout: sp.get('checkout') ?? '',
    infoPlatform: sp.get('info_platform') ?? '',
    storePlatform: sp.get('store_platform') ?? '',
    vslPlayer: sp.get('vsl_player') ?? '',
    hasVideoArchived: sp.get('has_video_archived') === 'true',
    hasAnalysis: sp.get('has_analysis') === 'true',
    hasTranscript: sp.get('has_transcript') === 'true',
    collectionId: intOrNull(sp.get('collection_id')),
    offerType: OFFER_TYPES.includes(tipo) ? tipo : '',
    trigger: listParam(sp, 'trigger'),
    adultNiche: sp.get('adult_niche') ?? '',
    healthNiche: sp.get('health_niche') ?? '',
    // categoria pode ter vírgula no nome: não quebra por vírgula
    pageCategory: sp.getAll('page_category').map((v) => v.trim()).filter(Boolean),
    language: listParam(sp, 'language').map((v) => v.toLowerCase()),
    cta: sp.get('cta') ?? '',
    landingStatus: LANDING_STATUSES.includes(leitura) ? leitura : '',
    minImpressionsIndex: intOrNull(sp.get('min_impressions_index')),
    minPageLikes: intOrNull(sp.get('min_page_likes')),
    minGrowthPct: intOrNull(sp.get('min_growth_pct')),
    growing: sp.get('growing') === 'true',
    hasEuReach: sp.get('has_eu_reach') === 'true',
    category: sp.get('category') ?? '',
    excludeNoise: sp.get('exclude_noise') === 'true',
    minPriceBrl: intOrNull(sp.get('min_price_brl')),
    maxPriceBrl: intOrNull(sp.get('max_price_brl')),
  }
}

/** Filtros → URL. Só grava o que difere do padrão, para o link ficar curto. */
export function filtersToSearchParams(f: CreativeFilters): URLSearchParams {
  const sp = new URLSearchParams()
  if (f.q) sp.set('q', f.q)
  for (const c of f.country) sp.append('country', c)
  if (f.status !== DEFAULT_FILTERS.status) sp.set('status', f.status)
  for (const b of f.badge) sp.append('badge', b)
  for (const fm of f.format) sp.append('format', fm)
  if (f.sort !== DEFAULT_FILTERS.sort) sp.set('sort', f.sort)
  if (f.page > 1) sp.set('page', String(f.page))
  if (f.includeUnqualified) {
    sp.set('include_unqualified', 'true')
    if (f.destination !== DEFAULT_FILTERS.destination) sp.set('destination', f.destination)
  }
  if (f.minDays !== null) sp.set('min_days', String(f.minDays))
  if (f.maxDays !== null) sp.set('max_days', String(f.maxDays))
  if (f.minAds !== null) sp.set('min_ads', String(f.minAds))
  if (f.minReplicas !== null) sp.set('min_replicas', String(f.minReplicas))
  if (f.favorite) sp.set('favorite', 'true')
  if (f.pageId !== null) sp.set('page_id', String(f.pageId))
  if (f.productId !== null) sp.set('product_id', String(f.productId))
  if (f.competitorId !== null) sp.set('competitor_id', String(f.competitorId))
  if (f.startedAfter) sp.set('started_after', f.startedAfter)
  if (f.checkout) sp.set('checkout', f.checkout)
  if (f.infoPlatform) sp.set('info_platform', f.infoPlatform)
  if (f.storePlatform) sp.set('store_platform', f.storePlatform)
  if (f.vslPlayer) sp.set('vsl_player', f.vslPlayer)
  if (f.hasVideoArchived) sp.set('has_video_archived', 'true')
  if (f.hasAnalysis) sp.set('has_analysis', 'true')
  if (f.hasTranscript) sp.set('has_transcript', 'true')
  if (f.collectionId !== null) sp.set('collection_id', String(f.collectionId))
  if (f.offerType) sp.set('offer_type', f.offerType)
  for (const t of f.trigger) sp.append('trigger', t)
  if (f.adultNiche) sp.set('adult_niche', f.adultNiche)
  if (f.healthNiche) sp.set('health_niche', f.healthNiche)
  for (const c of f.pageCategory) sp.append('page_category', c)
  for (const l of f.language) sp.append('language', l)
  if (f.cta) sp.set('cta', f.cta)
  if (f.landingStatus) sp.set('landing_status', f.landingStatus)
  if (f.minImpressionsIndex !== null) sp.set('min_impressions_index', String(f.minImpressionsIndex))
  if (f.minPageLikes !== null) sp.set('min_page_likes', String(f.minPageLikes))
  if (f.minGrowthPct !== null) sp.set('min_growth_pct', String(f.minGrowthPct))
  if (f.growing) sp.set('growing', 'true')
  if (f.hasEuReach) sp.set('has_eu_reach', 'true')
  if (f.category) sp.set('category', f.category)
  if (f.excludeNoise) sp.set('exclude_noise', 'true')
  if (f.minPriceBrl !== null) sp.set('min_price_brl', String(f.minPriceBrl))
  if (f.maxPriceBrl !== null) sp.set('max_price_brl', String(f.maxPriceBrl))
  return sp
}

type ApiParams = Record<string, string | number | boolean | string[]>

/** Só os filtros (sem ordem nem página). Serve para a lista e para a contagem das abas. */
function filtrosDaApi(f: CreativeFilters): ApiParams {
  const params: ApiParams = { status: f.status }
  if (f.q) params.q = f.q
  if (f.country.length) params.country = f.country
  if (f.badge.length) params.badge = f.badge
  if (f.format.length) params.format = f.format
  if (f.includeUnqualified) {
    params.include_unqualified = true
    // "all" = sem restrição de tipo de destino
    if (f.destination !== 'all') params.destination = f.destination
  }
  if (f.minDays !== null) params.min_days = f.minDays
  if (f.maxDays !== null) params.max_days = f.maxDays
  if (f.minAds !== null) params.min_ads = f.minAds
  if (f.minReplicas !== null) params.min_replicas = f.minReplicas
  if (f.favorite) params.favorite = true
  if (f.pageId !== null) params.page_id = f.pageId
  if (f.productId !== null) params.product_id = f.productId
  if (f.competitorId !== null) params.competitor_id = f.competitorId
  if (f.startedAfter) params.started_after = f.startedAfter
  if (f.checkout) params.checkout = f.checkout
  if (f.infoPlatform) params.info_platform = f.infoPlatform
  if (f.storePlatform) params.store_platform = f.storePlatform
  if (f.vslPlayer) params.vsl_player = f.vslPlayer
  if (f.hasVideoArchived) params.has_video_archived = true
  if (f.hasAnalysis) params.has_analysis = true
  if (f.hasTranscript) params.has_transcript = true
  if (f.collectionId !== null) params.collection_id = f.collectionId
  if (f.offerType) params.offer_type = f.offerType
  if (f.trigger.length) params.trigger = f.trigger
  if (f.adultNiche) params.adult_niche = f.adultNiche
  if (f.healthNiche) params.health_niche = f.healthNiche
  if (f.pageCategory.length) params.page_category = f.pageCategory
  if (f.language.length) params.language = f.language
  if (f.cta) params.cta = f.cta
  if (f.landingStatus) params.landing_status = f.landingStatus
  if (f.minImpressionsIndex !== null) params.min_impressions_index = f.minImpressionsIndex
  if (f.minPageLikes !== null) params.min_page_likes = f.minPageLikes
  if (f.minGrowthPct !== null) params.min_growth_pct = f.minGrowthPct
  if (f.growing) params.growing = true
  if (f.hasEuReach) params.has_eu_reach = true
  if (f.category) params.category = [f.category]
  if (f.excludeNoise) params.exclude_noise = true
  if (f.minPriceBrl !== null) params.min_price_brl = f.minPriceBrl
  if (f.maxPriceBrl !== null) params.max_price_brl = f.maxPriceBrl
  return params
}

/** Filtros → parâmetros enviados a `GET /api/creatives`. */
export function filtersToApiParams(f: CreativeFilters): ApiParams {
  return { ...filtrosDaApi(f), sort: f.sort, page: f.page, page_size: PAGE_SIZE }
}

/**
 * Filtros → parâmetros de `GET /api/creatives/counts`. Tira o que a aba atual ligou,
 * para a contagem das outras abas não herdar formato ou tipo de oferta dela.
 */
export function filtersToCountParams(f: CreativeFilters): ApiParams {
  const params = filtrosDaApi({ ...f, ...limpezaDaAba(abaRapidaAtual(f)) })
  delete params.status
  return params
}

/** Quantos filtros (fora mercado, ordenação e página) estão ligados. */
export function activeFilterCount(f: CreativeFilters): number {
  let n = moreFilterCount(f)
  if (f.q) n++
  if (f.status !== DEFAULT_FILTERS.status) n++
  if (f.format.length) n++
  if (f.offerType) n++
  if (f.adultNiche) n++
  if (f.healthNiche) n++
  if (f.language.length) n++
  if (f.pageId !== null) n++
  if (f.productId !== null) n++
  if (f.competitorId !== null) n++
  if (f.startedAfter) n++
  return n
}

/** Quantos filtros do painel "Mais filtros" estão ligados. */
export function moreFilterCount(f: CreativeFilters): number {
  let n = 0
  if (f.badge.length) n++
  if (f.includeUnqualified) n++
  if (f.minDays !== null || f.maxDays !== null) n++
  if (f.minAds !== null) n++
  if (f.minReplicas !== null) n++
  if (f.favorite) n++
  if (f.checkout) n++
  if (f.infoPlatform) n++
  if (f.storePlatform) n++
  if (f.vslPlayer) n++
  if (f.hasVideoArchived) n++
  if (f.hasAnalysis) n++
  if (f.hasTranscript) n++
  if (f.collectionId !== null) n++
  if (f.trigger.length) n++
  if (f.pageCategory.length) n++
  if (f.cta) n++
  if (f.landingStatus) n++
  if (f.minImpressionsIndex !== null) n++
  if (f.minPageLikes !== null) n++
  if (f.minGrowthPct !== null) n++
  if (f.growing) n++
  if (f.hasEuReach) n++
  if (f.category) n++
  if (f.excludeNoise) n++
  if (f.minPriceBrl !== null || f.maxPriceBrl !== null) n++
  return n
}

/* ---------- Abas rápidas (mesma lista de `QUICK_TABS` no back-end) ---------- */

export const EM_ALTA_MAX_DIAS = 14
export const EM_ALTA_MIN_VARIACOES = 3
export const ESCALANDO_MIN_DIAS = 7
export const ESCALANDO_MIN_VARIACOES = 3

type PatchDeAba = Pick<
  CreativeFilters,
  'status' | 'badge' | 'growing' | 'minAds' | 'minDays' | 'maxDays'
> &
  Partial<Pick<CreativeFilters, 'format' | 'offerType'>>

const BASE: PatchDeAba = {
  status: 'active',
  badge: [],
  growing: false,
  minAds: null,
  minDays: null,
  maxDays: null,
}

const ABAS: Record<AbaRapida, PatchDeAba> = {
  campeoes: { ...BASE, badge: ['campeao'] },
  escalando: { ...BASE, growing: true, minAds: ESCALANDO_MIN_VARIACOES, minDays: ESCALANDO_MIN_DIAS },
  em_alta: { ...BASE, growing: true, minAds: EM_ALTA_MIN_VARIACOES, maxDays: EM_ALTA_MAX_DIAS },
  ascensao: { ...BASE, badge: ['ascensao'] },
  validados: { ...BASE, badge: ['validado'] },
  agressivas: { ...BASE, format: ['video'], offerType: 'dropshipping', minAds: 5, minDays: 3, maxDays: 45 },
  vsl_agressiva: { ...BASE, offerType: 'infoproduto', minAds: 3 },
  todos: { ...BASE },
  acervo: { ...BASE, status: 'inactive' },
}

// da mais específica para a mais geral: "todos" só ganha quando nenhuma outra combina
const ORDEM_DE_TESTE: AbaRapida[] = [
  'agressivas',
  'vsl_agressiva',
  'escalando',
  'em_alta',
  'campeoes',
  'ascensao',
  'validados',
  'acervo',
  'todos',
]

function igual(a: unknown, b: unknown): boolean {
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((v, i) => v === b[i])
  return a === b
}

/** Qual aba rápida combina com os filtros atuais (null = filtros personalizados). */
export function abaRapidaAtual(f: CreativeFilters): AbaRapida | null {
  for (const aba of ORDEM_DE_TESTE) {
    const patch = ABAS[aba] as Record<string, unknown>
    const filtros = f as unknown as Record<string, unknown>
    if (Object.keys(patch).every((k) => igual(filtros[k], patch[k]))) return aba
  }
  return null
}

/** O que a aba atual ligou fora da base (formato, tipo de oferta) e precisa sair ao trocar de aba. */
function limpezaDaAba(aba: AbaRapida | null): Partial<CreativeFilters> {
  const limpeza: Partial<CreativeFilters> = {}
  if (!aba) return limpeza
  if (ABAS[aba].format) limpeza.format = []
  if (ABAS[aba].offerType) limpeza.offerType = ''
  return limpeza
}

/** Filtros que cada aba rápida liga. Mercado, idioma e busca ficam como estão. */
export function patchDaAba(aba: AbaRapida, atual?: CreativeFilters): Partial<CreativeFilters> {
  return { ...(atual ? limpezaDaAba(abaRapidaAtual(atual)) : {}), ...ABAS[aba] }
}
