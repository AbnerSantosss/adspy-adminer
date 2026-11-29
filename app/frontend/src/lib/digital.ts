import { api, qs } from '@/lib/api'
import type { PageRef, ProductRef, SensitiveFacetValue, SensitiveOfferLanding } from '@/lib/types'

/**
 * Produtos digitais (plano v7): ofertas que vendem ebook, guia, receita ou desafio, e ângulos de
 * anúncio que viram ebook. País é filtro: toda chamada olha um país só (`country`).
 * Contrato: `backend/adspy/schemas/digital.py`. Ver [[plano-v7-escalando-e-digitais]].
 */

export type DigitalOrigin = 'digital' | 'angulo'
export type DigitalSpeed = 'rapido' | 'medio' | 'dificil'
export type DigitalSort = 'modelar' | 'crescimento' | 'recentes' | 'anunciantes' | 'ativos'

export interface DigitalCountry {
  /** ISO de duas letras, maiúsculo. */
  country: string
  creatives: number
  offers: number
}

/** `GET /digital/facets`: contagens dos filtros, já dentro do país escolhido. */
export interface DigitalFacets {
  country: string
  total_offers: number
  total_creatives: number
  /** Todos os países com produto digital ativo. */
  countries: DigitalCountry[]
  origins: SensitiveFacetValue[]
  formats: SensitiveFacetValue[]
  niches: SensitiveFacetValue[]
  platforms: SensitiveFacetValue[]
  langs: SensitiveFacetValue[]
  generated_at: string
}

/** Uma oferta digital (ou um ângulo que vira ebook). Os números contam só o país pedido. */
export interface DigitalOffer {
  /** `p:<product_id>`, `l:<landing_page_id>` ou `g:<page_id interno>`. */
  key: string
  title: string
  domain: string | null
  product: ProductRef | null
  landing: SensitiveOfferLanding | null
  /** Anunciante com mais anúncios ativos na oferta. */
  page: PageRef | null
  origin: DigitalOrigin
  format: string
  niche: string | null
  lang: string | null
  platform: string | null
  checkout: string | null
  has_vsl: boolean
  price: number | null
  currency: string | null
  price_brl: number | null
  creatives: number
  advertisers: number
  active_ads: number
  new_creatives_7d: number
  growth_7d_pct: number | null
  days_active: number
  first_seen: string
  last_seen: string
  countries: string[]
  /** 0 a 100: facilidade de virar ebook. */
  ebook_score: number
  /** 0 a 100: ebook_score + tração do anúncio no país. */
  model_score: number
  speed: DigitalSpeed
  ebook_idea: string | null
  reasons: string[]
  warnings: string[]
  signals: string[]
  hook: string | null
  top_creative_id: number
  thumb_url: string | null
}

export interface DigitalOfferList {
  country: string
  items: DigitalOffer[]
  total: number
  page: number
  page_size: number
}

export interface DigitalStatus {
  classified: number
  pending: number
  running: boolean
  last_run_at: string | null
}

export interface DigitalBackfillOut {
  enqueued: boolean
  job_id: number | null
}

// ---------------------------------------------------------------- chamadas

/** Parâmetros de `GET /digital/offers`. `country` é obrigatório: um país por vez. */
export interface DigitalOffersParams {
  country: string
  origin?: DigitalOrigin | ''
  format?: string
  niche?: string
  platform?: string
  lang?: string
  min_ebook_score?: number | null
  max_price_brl?: number | null
  q?: string
  sort?: DigitalSort
  page?: number
  page_size?: number
}

export const getDigitalOffers = (params: DigitalOffersParams) =>
  api<DigitalOfferList>(`/digital/offers${qs({ ...params })}`)

export const getDigitalFacets = (country: string) => api<DigitalFacets>(`/digital/facets${qs({ country })}`)

export const getDigitalStatus = () => api<DigitalStatus>('/digital/status')

export const postDigitalBackfill = (full = false) =>
  api<DigitalBackfillOut>(`/digital/backfill${qs({ full })}`, { method: 'POST' })

// ---------------------------------------------------------------- rótulos

export const TAMANHO_DA_PAGINA_DIGITAL = 24

/** Países que vêm sempre primeiro no seletor, mesmo sem oferta; depois o Brasil. */
export const PAISES_FIXOS = ['US', 'FR'] as const
export const PAIS_PADRAO = 'US'

export const ROTULO_ORIGEM: Record<DigitalOrigin, string> = {
  digital: 'Já é digital',
  angulo: 'Vira ebook',
}

export const DICA_ORIGEM: Record<DigitalOrigin, string> = {
  digital: 'A oferta já vende um produto digital (ebook, guia, curso curto).',
  angulo: 'O anúncio vende outra coisa, mas a ideia dá um bom ebook.',
}

export const ROTULO_VELOCIDADE: Record<DigitalSpeed, string> = {
  rapido: 'Rápido',
  medio: 'Médio',
  dificil: 'Difícil',
}

export const DICA_VELOCIDADE: Record<DigitalSpeed, string> = {
  rapido: 'Dá para modelar e começar a vender logo.',
  medio: 'Dá para modelar, mas pede um pouco mais de trabalho.',
  dificil: 'Difícil de modelar ou de vender rápido.',
}

/** Tom da etiqueta (classes de `Etiqueta` em `components/sensitive/Comuns`). */
export const TOM_VELOCIDADE: Record<DigitalSpeed, 'sucesso' | 'aviso' | 'perigo'> = {
  rapido: 'sucesso',
  medio: 'aviso',
  dificil: 'perigo',
}

const FORMATOS_DIGITAIS: Record<string, string> = {
  ebook: 'Ebook',
  guia: 'Guia',
  receita: 'Receitas',
  receitas: 'Receitas',
  protocolo: 'Protocolo',
  desafio: 'Desafio',
  planner: 'Planner',
  checklist: 'Checklist',
  curso: 'Curso curto',
  minicurso: 'Minicurso',
  programa: 'Programa',
  plano: 'Plano',
  cardapio: 'Cardápio',
  workbook: 'Caderno de exercícios',
  audiobook: 'Audiolivro',
  template: 'Modelo pronto',
  outro: 'Outro',
}

/** "guia_pratico" → "Guia pratico" quando a chave não é conhecida. */
function humanizar(chave: string): string {
  const t = chave.replace(/[_-]+/g, ' ').trim()
  return t ? t.charAt(0).toUpperCase() + t.slice(1) : chave
}

export function rotuloFormato(chave: string | null | undefined): string {
  if (!chave) return 'Sem formato'
  return FORMATOS_DIGITAIS[chave.toLowerCase()] ?? humanizar(chave)
}

export const ROTULO_ORDEM: Record<DigitalSort, string> = {
  modelar: 'Melhor para modelar',
  crescimento: 'Crescendo mais',
  recentes: 'Mais recentes',
  anunciantes: 'Mais anunciantes',
  ativos: 'Mais anúncios no ar',
}

export const ORDENS: DigitalSort[] = ['modelar', 'crescimento', 'recentes', 'anunciantes', 'ativos']

export function rotuloPlataforma(chave: string | null | undefined): string {
  if (!chave) return 'Sem plataforma'
  return humanizar(chave)
}

// ---------------------------------------------------------------- filtros na URL

/**
 * Filtros da tela, todos no endereço (dá para guardar e voltar):
 * `?pais=US&origem=angulo&formato=ebook&nicho=&plataforma=&preco=50&q=&ordem=modelar&pagina=2`.
 * `pais` nunca fica vazio: sem ele, vale `PAIS_PADRAO`.
 */
export interface FiltrosDigitais {
  pais: string
  origem: DigitalOrigin | ''
  formato: string
  nicho: string
  plataforma: string
  /** Língua do anúncio (`pt`, `en`, `es`, `fr`); vazio = todas. */
  lingua: string
  precoMax: number | null
  q: string
  ordem: DigitalSort
  pagina: number
}

function inteiroOuNulo(v: string | null): number | null {
  if (!v) return null
  const n = Number.parseInt(v, 10)
  return Number.isFinite(n) && n > 0 ? n : null
}

export function lerFiltrosDigitais(sp: URLSearchParams): FiltrosDigitais {
  const pais = (sp.get('pais') ?? '').trim().toUpperCase()
  const origem = sp.get('origem')
  const ordem = sp.get('ordem') as DigitalSort | null
  return {
    pais: /^[A-Z]{2}$/.test(pais) ? pais : PAIS_PADRAO,
    origem: origem === 'digital' || origem === 'angulo' ? origem : '',
    formato: sp.get('formato')?.trim() ?? '',
    nicho: sp.get('nicho')?.trim() ?? '',
    plataforma: sp.get('plataforma')?.trim() ?? '',
    lingua: /^[a-z]{2}$/.test(sp.get('lingua')?.trim().toLowerCase() ?? '') ? sp.get('lingua')!.trim().toLowerCase() : '',
    precoMax: inteiroOuNulo(sp.get('preco')),
    q: sp.get('q')?.trim() ?? '',
    ordem: ordem && ORDENS.includes(ordem) ? ordem : 'modelar',
    pagina: inteiroOuNulo(sp.get('pagina')) ?? 1,
  }
}

export function gravarFiltrosDigitais(f: FiltrosDigitais): URLSearchParams {
  const sp = new URLSearchParams()
  sp.set('pais', f.pais)
  if (f.origem) sp.set('origem', f.origem)
  if (f.formato) sp.set('formato', f.formato)
  if (f.nicho) sp.set('nicho', f.nicho)
  if (f.plataforma) sp.set('plataforma', f.plataforma)
  if (f.lingua) sp.set('lingua', f.lingua)
  if (f.precoMax !== null) sp.set('preco', String(f.precoMax))
  if (f.q) sp.set('q', f.q)
  if (f.ordem !== 'modelar') sp.set('ordem', f.ordem)
  if (f.pagina > 1) sp.set('pagina', String(f.pagina))
  return sp
}

/** Algum filtro além do país e da ordem? (para o estado vazio oferecer "Limpar filtros"). */
export function temFiltroDigital(f: FiltrosDigitais): boolean {
  return !!(f.origem || f.formato || f.nicho || f.plataforma || f.lingua || f.precoMax !== null || f.q)
}

/** Mantém só o país (e a ordem): o resto volta ao padrão. */
export function limparFiltrosDigitais(f: FiltrosDigitais): FiltrosDigitais {
  return { ...f, origem: '', formato: '', nicho: '', plataforma: '', lingua: '', precoMax: null, q: '', pagina: 1 }
}

export function filtrosDigitaisParaApi(f: FiltrosDigitais): DigitalOffersParams {
  return {
    country: f.pais,
    origin: f.origem,
    format: f.formato || undefined,
    niche: f.nicho || undefined,
    platform: f.plataforma || undefined,
    lang: f.lingua || undefined,
    max_price_brl: f.precoMax,
    q: f.q || undefined,
    sort: f.ordem,
    page: f.pagina,
    page_size: TAMANHO_DA_PAGINA_DIGITAL,
  }
}

/**
 * Ordem dos países no seletor: EUA e França sempre primeiro (mesmo com zero), depois o Brasil,
 * depois os outros por número de ofertas. O país escolhido entra na lista mesmo sem dado.
 */
export function ordenarPaises(lista: DigitalCountry[] | undefined, escolhido: string): DigitalCountry[] {
  const porSigla = new Map<string, DigitalCountry>()
  for (const c of lista ?? []) porSigla.set(c.country.toUpperCase(), { ...c, country: c.country.toUpperCase() })
  const vazio = (country: string): DigitalCountry => ({ country, creatives: 0, offers: 0 })
  const fixos = PAISES_FIXOS.map((p) => porSigla.get(p) ?? vazio(p))
  const resto = [...porSigla.values()]
    .filter((c) => !(PAISES_FIXOS as readonly string[]).includes(c.country))
    .sort((a, b) => {
      if (a.country === 'BR') return -1
      if (b.country === 'BR') return 1
      return b.offers - a.offers || b.creatives - a.creatives || a.country.localeCompare(b.country)
    })
  const todos = [...fixos, ...resto]
  if (!todos.some((c) => c.country === escolhido)) todos.push(vazio(escolhido))
  return todos
}

/** Título da oferta: o que o backend manda, com reserva no produto e na página de venda. */
export function tituloDaOfertaDigital(o: DigitalOffer): string {
  return (
    o.title?.trim() ||
    o.product?.title?.trim() ||
    o.landing?.title?.trim() ||
    o.domain ||
    o.landing?.domain ||
    'Oferta sem nome'
  )
}

/**
 * Para onde "Ver anúncios" leva: a biblioteca (`/criativos`) filtrada pelo produto, ou pelo
 * anunciante quando não há produto (ofertas `l:` e `g:`), sempre no país escolhido.
 */
export function linkDosAnuncios(o: DigitalOffer, pais: string): string | null {
  const sp = new URLSearchParams()
  if (o.product) sp.set('product_id', String(o.product.id))
  else if (o.page) sp.set('page_id', String(o.page.id))
  else return null
  sp.set('country', pais)
  return `/criativos?${sp.toString()}`
}
