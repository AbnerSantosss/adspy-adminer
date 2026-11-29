import { api, qs } from '@/lib/api'
import type { FocoSensivel } from '@/lib/sensitive'
import type { PageRef, ProductRef, SensitiveOfferLanding } from '@/lib/types'

/**
 * "Escalando agora" (plano v7): por país, os nichos sensíveis mais quentes e as ofertas com mais
 * chance de modelar e vender rápido. Contrato em `backend/adspy/schemas/sensitive_hot.py`.
 * Regra do usuário: país é filtro, um país por vez, nunca "todos". Ver [[plano-v7-escalando-e-digitais]].
 */

// ------------------------------------------------------------------ tipos (espelho do backend)

/** Um país do seletor, com o tamanho do que há nele (só criativos sensíveis ativos). */
export interface HotCountry {
  /** ISO de duas letras, maiúsculo. */
  country: string
  creatives: number
  offers: number
  active_ads: number
}

/** Um nicho sensível dentro do país escolhido. */
export interface HotNiche {
  niche: string
  offers: number
  creatives: number
  advertisers: number
  active_ads: number
  /** Criativos vistos pela primeira vez nos últimos 7 dias. */
  new_creatives_7d: number
  /** Média ponderada por anúncios ativos. */
  growth_7d_pct: number | null
  /** 0 a 100: o quanto o nicho está aquecendo neste país. */
  heat: number
}

/** `GET /sensitive/hot/overview?country=US`. */
export interface HotOverview {
  country: string
  /** Todos os países com sensível ativo, do maior para o menor. */
  countries: HotCountry[]
  /** Nichos do país escolhido, do mais quente para o menos. */
  niches: HotNiche[]
  generated_at: string
}

export type VelocidadeHot = 'rapido' | 'medio' | 'dificil'

/** Uma oferta escalando no país escolhido. Os números contam só os criativos daquele país. */
export interface HotOffer {
  /** `p:<product_id>` | `l:<landing_page_id>` | `g:<page_id interno>`. */
  key: string
  title: string
  domain: string | null
  product: ProductRef | null
  landing: SensitiveOfferLanding | null
  /** Anunciante com mais anúncios ativos na oferta. */
  page: PageRef | null
  /** Nicho principal mais comum. */
  niche: string | null
  niches: string[]
  creatives: number
  advertisers: number
  active_ads: number
  new_creatives_7d: number
  growth_7d_pct: number | null
  growth_72h_delta: number
  /** Dias desde o primeiro criativo visto neste país. */
  days_active: number
  first_seen: string
  last_seen: string
  /** Todos os países onde a oferta aparece. */
  countries: string[]
  funnel_types: string[]
  checkout: string | null
  has_vsl: boolean
  price_brl: number | null
  concepts: string[]
  hooks: string[]
  /** 0 a 100: chance de modelar e vender rápido. */
  model_score: number
  speed: VelocidadeHot
  /** Frases curtas: por que a nota subiu. */
  reasons: string[]
  /** Frases curtas: o que segura a nota. */
  warnings: string[]
  do_not_model: boolean
  top_creative_id: number
  thumb_url: string | null
}

/** `GET /sensitive/hot/offers`. */
export interface HotOfferList {
  country: string
  items: HotOffer[]
  total: number
  page: number
  page_size: number
}

export type OrdemHot = 'nota' | 'crescimento' | 'novos' | 'ativos' | 'recentes'

/** Parâmetros de `GET /sensitive/hot/offers` (`country` é obrigatório: um país por vez). */
export interface ParamsHotOffers {
  country: string
  niche?: string
  funnel?: string
  speed?: VelocidadeHot | ''
  min_active_ads?: number
  max_days?: number
  hide_do_not_model?: boolean
  q?: string
  sort?: OrdemHot
  page?: number
  page_size?: number
}

// ------------------------------------------------------------------ chamadas

export const getHotOverview = (country: string) =>
  api<HotOverview>(`/sensitive/hot/overview${qs({ country })}`)

export const getHotOffers = (params: ParamsHotOffers) =>
  api<HotOfferList>(`/sensitive/hot/offers${qs({ ...params })}`)

// ------------------------------------------------------------------ rótulos

export const TAMANHO_DA_PAGINA_HOT = 24

export const VELOCIDADES: { value: VelocidadeHot; label: string; ajuda: string }[] = [
  { value: 'rapido', label: 'Rápido', ajuda: 'Dá para modelar e começar a vender logo.' },
  { value: 'medio', label: 'Médio', ajuda: 'Dá para modelar, mas pede mais trabalho ou mais cuidado.' },
  { value: 'dificil', label: 'Difícil', ajuda: 'Muito trabalho ou risco alto para copiar agora.' },
]

export const ROTULO_VELOCIDADE: Record<VelocidadeHot, string> = {
  rapido: 'Rápido',
  medio: 'Médio',
  dificil: 'Difícil',
}

/** Tom da etiqueta de velocidade (mesmos tons de `Etiqueta` em `Comuns`). */
export const TOM_VELOCIDADE: Record<VelocidadeHot, 'sucesso' | 'aviso' | 'perigo'> = {
  rapido: 'sucesso',
  medio: 'aviso',
  dificil: 'perigo',
}

export const ORDENS_HOT: { value: OrdemHot; label: string }[] = [
  { value: 'nota', label: 'Melhor para modelar' },
  { value: 'crescimento', label: 'Crescendo mais' },
  { value: 'novos', label: 'Mais criativos novos' },
  { value: 'ativos', label: 'Mais anúncios no ar' },
  { value: 'recentes', label: 'Vistas por último' },
]

/** Países que aparecem sempre no começo do seletor (mesmo sem nada coletado). */
export const PAISES_FIXOS = ['US', 'FR'] as const

export const PAIS_PADRAO = 'US'

/**
 * Ordem do seletor: EUA e França primeiro (mesmo com zero), depois Brasil, depois do maior para o
 * menor em ofertas (desempate por anúncios no ar).
 */
export function ordenarPaises(lista: HotCountry[]): HotCountry[] {
  const porCodigo = new Map(lista.map((c) => [c.country.toUpperCase(), c]))
  const vazio = (country: string): HotCountry => ({ country, creatives: 0, offers: 0, active_ads: 0 })
  const inicio: HotCountry[] = PAISES_FIXOS.map((c) => porCodigo.get(c) ?? vazio(c))
  const br = porCodigo.get('BR')
  if (br) inicio.push(br)
  const usados = new Set(inicio.map((c) => c.country.toUpperCase()))
  const resto = lista
    .filter((c) => !usados.has(c.country.toUpperCase()))
    .sort((a, b) => b.offers - a.offers || b.active_ads - a.active_ads || a.country.localeCompare(b.country))
  return [...inicio, ...resto]
}

/** Crescimento em texto: "+35%", "−12%", "estável". null = sem dado. */
export function textoCrescimento(pct: number | null | undefined): string | null {
  if (pct === null || pct === undefined || !Number.isFinite(pct)) return null
  const r = Math.round(pct)
  if (r === 0) return 'estável'
  const n = new Intl.NumberFormat('pt-BR').format(Math.abs(r))
  return r > 0 ? `+${n}%` : `−${n}%`
}

/** Variação em 72 h em texto: "+4 em 72 h". 0 = nada. */
export function textoDelta72h(delta: number): string | null {
  if (!delta) return null
  const n = new Intl.NumberFormat('pt-BR').format(Math.abs(delta))
  return `${delta > 0 ? '+' : '−'}${n} em 72 h`
}

/** Para onde "Ver criativos" leva: produto, página de venda ou anunciante (pela chave da oferta). */
export function focoDaOfertaHot(o: HotOffer): FocoSensivel | null {
  const nome = o.title?.trim() || o.domain || 'Oferta sem nome'
  if (o.product) return { tipo: 'product_id', id: o.product.id, nome }
  if (o.landing) return { tipo: 'landing_page_id', id: o.landing.id, nome }
  if (o.page) return { tipo: 'page_id', id: o.page.id, nome: o.page.name || nome }
  const [tipo, bruto] = o.key.split(':')
  const id = Number(bruto)
  if (!Number.isInteger(id) || id <= 0) return null
  if (tipo === 'p') return { tipo: 'product_id', id, nome }
  if (tipo === 'l') return { tipo: 'landing_page_id', id, nome }
  if (tipo === 'g') return { tipo: 'page_id', id, nome }
  return null
}

// ------------------------------------------------------------------ estado na URL

/**
 * Chaves próprias da visão na URL (não colidem com as de `lib/sensitive.ts`):
 * `pais`, `hn` nicho, `hv` velocidade, `ho` ordem, `hp` página, `hq` busca e `hm=1` para mostrar
 * também as ofertas "não modelar" (por padrão ficam escondidas).
 */
export const CHAVES_HOT = ['pais', 'hn', 'hv', 'ho', 'hp', 'hq', 'hm'] as const

export interface EstadoHot {
  pais: string
  niche: string
  speed: VelocidadeHot | ''
  sort: OrdemHot
  page: number
  q: string
  /** true = esconder as ofertas "não modelar" (padrão). */
  esconderNaoModelar: boolean
}

const VELOCIDADES_VALIDAS = new Set<string>(VELOCIDADES.map((v) => v.value))
const ORDENS_VALIDAS = new Set<string>(ORDENS_HOT.map((o) => o.value))

export function lerEstadoHot(sp: URLSearchParams): EstadoHot {
  const pais = (sp.get('pais') ?? '').trim().toUpperCase()
  const speed = sp.get('hv') ?? ''
  const sort = sp.get('ho') ?? ''
  const page = Number(sp.get('hp'))
  return {
    pais: /^[A-Z]{2}$/.test(pais) ? pais : PAIS_PADRAO,
    niche: (sp.get('hn') ?? '').trim(),
    speed: VELOCIDADES_VALIDAS.has(speed) ? (speed as VelocidadeHot) : '',
    sort: ORDENS_VALIDAS.has(sort) ? (sort as OrdemHot) : 'nota',
    page: Number.isInteger(page) && page > 1 ? page : 1,
    q: (sp.get('hq') ?? '').trim(),
    esconderNaoModelar: sp.get('hm') !== '1',
  }
}

/** Grava o estado da visão numa cópia de `atual`, sem mexer nos outros parâmetros (ex.: `visao`). */
export function gravarEstadoHot(atual: URLSearchParams, e: EstadoHot): URLSearchParams {
  const sp = new URLSearchParams(atual)
  for (const c of CHAVES_HOT) sp.delete(c)
  sp.set('pais', e.pais)
  if (e.niche) sp.set('hn', e.niche)
  if (e.speed) sp.set('hv', e.speed)
  if (e.sort !== 'nota') sp.set('ho', e.sort)
  if (e.page > 1) sp.set('hp', String(e.page))
  if (e.q) sp.set('hq', e.q)
  if (!e.esconderNaoModelar) sp.set('hm', '1')
  return sp
}

export function estadoParaApi(e: EstadoHot): ParamsHotOffers {
  return {
    country: e.pais,
    niche: e.niche || undefined,
    speed: e.speed || undefined,
    hide_do_not_model: e.esconderNaoModelar,
    q: e.q || undefined,
    sort: e.sort,
    page: e.page,
    page_size: TAMANHO_DA_PAGINA_HOT,
  }
}
