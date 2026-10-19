import type {
  AiErrorKind,
  AiProvidersOut,
  AiResultsOut,
  AiRunOut,
  AiTaskId,
  CampaignResult,
  CampaignResultIn,
  CampaignResultList,
  CampaignResultPatch,
  OpportunityDetail,
  PricingIn,
  PricingOut,
  ProductAiTask,
  RecommendedList,
  RecommendedSortKey,
  SimulateIn,
  SimulateOut,
} from '@/lib/types'

const AI_ERRORS: readonly AiErrorKind[] = ['chave', 'saldo', 'teto', 'desligada', 'rede', 'outro']

export class ApiError extends Error {
  status: number
  detail: string
  /** Motivo do erro de IA (`ai_error` no corpo), quando a API informa. */
  aiError?: AiErrorKind

  constructor(status: number, detail: string, aiError?: AiErrorKind) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.aiError = aiError
  }
}

type Primitive = string | number | boolean | null | undefined

/** Monta uma query string ignorando valores vazios; listas viram parâmetros repetidos. */
export function qs(params: Record<string, Primitive | Primitive[]>): string {
  const sp = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (Array.isArray(value)) {
      for (const v of value) {
        if (v !== null && v !== undefined && v !== '') sp.append(key, String(v))
      }
    } else if (value !== null && value !== undefined && value !== '') {
      sp.set(key, String(value))
    }
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

function mensagemPadrao(status: number): string {
  if (status === 0) return 'Não consegui falar com o servidor. Confira se a API está ligada.'
  if (status === 404) return 'Não encontrei o que você pediu.'
  if (status === 409) return 'Essa ação não pode ser feita agora.'
  if (status === 422) return 'Os dados enviados não são válidos.'
  if (status >= 500) return 'O servidor teve um problema. Tente de novo em instantes.'
  return 'Algo deu errado. Tente de novo.'
}

/** Chama a API (prefixo `/api`) e devolve JSON tipado. Em erro lança `ApiError` com o `detail` da API. */
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const url = path.startsWith('/api') ? path : `/api${path.startsWith('/') ? '' : '/'}${path}`
  const headers = new Headers(init?.headers)
  if (init?.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  if (!headers.has('Accept')) headers.set('Accept', 'application/json')

  let resp: Response
  try {
    resp = await fetch(url, { ...init, headers })
  } catch {
    throw new ApiError(0, mensagemPadrao(0))
  }

  if (!resp.ok) {
    let detail = mensagemPadrao(resp.status)
    let aiError: AiErrorKind | undefined
    try {
      const body = (await resp.json()) as { detail?: unknown; ai_error?: unknown }
      if (AI_ERRORS.includes(body.ai_error as AiErrorKind)) aiError = body.ai_error as AiErrorKind
      if (typeof body.detail === 'string' && body.detail) detail = body.detail
      else if (Array.isArray(body.detail)) detail = mensagemPadrao(422)
    } catch {
      /* corpo sem JSON: usa a mensagem padrão */
    }
    throw new ApiError(resp.status, detail, aiError)
  }

  if (resp.status === 204) return undefined as T
  const text = await resp.text()
  return (text ? JSON.parse(text) : undefined) as T
}

/** Atalhos com corpo JSON. */
export const apiJson = {
  post: <T>(path: string, body?: unknown) =>
    api<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) }),
  patch: <T>(path: string, body: unknown) =>
    api<T>(path, { method: 'PATCH', body: JSON.stringify(body) }),
  put: <T>(path: string, body: unknown) =>
    api<T>(path, { method: 'PUT', body: JSON.stringify(body) }),
  del: <T = void>(path: string) => api<T>(path, { method: 'DELETE' }),
}

// ------------------------------------------------------------------ tarefas de IA (plano v4 T2)
// Erros: 409 com `aiError` (`desligada`, `teto`...) quando a IA não pode rodar agora; 404 para
// produto/criativo inexistente. Com `force`, refaz mesmo com resultado guardado (paga de novo).

/** Pede o veredito ou o resumo executivo de um produto. */
export const runProductAi = (productId: number, task: ProductAiTask, force = false) =>
  apiJson.post<AiRunOut>(`/products/${productId}/ai/${task}`, { force })

/** Pede a tradução e adaptação para o Brasil de um criativo. */
export const runTranslateAdapt = (creativeId: number, force = false) =>
  apiJson.post<AiRunOut>(`/creatives/${creativeId}/ai/translate-adapt`, { force })

/** Último resultado de cada tarefa de IA do produto/criativo e os pedidos em andamento. */
export const getAiResults = (subjectType: 'product' | 'creative', subjectId: number, task?: AiTaskId) =>
  api<AiResultsOut>(`/ai/results${qs({ subject_type: subjectType, subject_id: subjectId, task })}`)

/** Fornecedores de IA (sem chaves) e o fornecedor que atende cada tarefa. */
export const getAiProviders = () => api<AiProvidersOut>('/ai/providers')

// ------------------------------------------------------------------ oportunidade (plano v4 T1/T4)

/** Filtros de `GET /products/recommended` (nomes da API). */
export type RecommendedParams = {
  q?: string
  category?: string[]
  min_opportunity?: number
  evidence?: string[]
  max_risk?: string
  min_br_fit?: number
  max_saturation?: number
  min_price_brl?: number
  max_price_brl?: number
  has_price?: boolean
  min_cpa_max?: number
  country?: string[]
  exclude_noise?: boolean
  favorite?: boolean
  sort?: RecommendedSortKey
  page?: number
  page_size?: number
}

/** Produtos recomendados (nota de oportunidade acima do mínimo, sem ruído). */
export const getRecommended = (params: RecommendedParams) =>
  api<RecommendedList>(`/products/recommended${qs(params)}`)

/** Tudo que explica a nota, o veredito e o resumo do produto. */
export const getOpportunity = (productId: number) =>
  api<OpportunityDetail>(`/products/${productId}/opportunity`)

/** Conta de precificação de agora (custos informados + padrões). */
export const getPricing = (productId: number) => api<PricingOut>(`/products/${productId}/pricing`)

/** Troca os custos informados (`{}` volta tudo para o padrão) e recalcula a nota. */
export const putPricing = (productId: number, body: PricingIn) =>
  apiJson.put<PricingOut>(`/products/${productId}/pricing`, body)

/** Conta avulsa, sem gravar. */
export const simulatePricing = (body: SimulateIn) =>
  apiJson.post<SimulateOut>('/pricing/simulate', body)

/** Resultados reais de campanha (filtra por produto ou criativo). */
export const listCampaignResults = (params: {
  product_id?: number
  creative_id?: number
  page?: number
  page_size?: number
}) => api<CampaignResultList>(`/campaign-results${qs(params)}`)

export const createCampaignResult = (body: CampaignResultIn) =>
  apiJson.post<CampaignResult>('/campaign-results', body)

export const updateCampaignResult = (id: number, body: CampaignResultPatch) =>
  apiJson.patch<CampaignResult>(`/campaign-results/${id}`, body)

export const deleteCampaignResult = (id: number) => apiJson.del(`/campaign-results/${id}`)
