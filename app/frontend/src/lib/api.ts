export class ApiError extends Error {
  status: number
  detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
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
    try {
      const body = (await resp.json()) as { detail?: unknown }
      if (typeof body.detail === 'string' && body.detail) detail = body.detail
      else if (Array.isArray(body.detail)) detail = mensagemPadrao(422)
    } catch {
      /* corpo sem JSON: usa a mensagem padrão */
    }
    throw new ApiError(resp.status, detail)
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
