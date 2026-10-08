import { useMemo, useSyncExternalStore } from 'react'

/**
 * Mercado escolhido no topo da tela (plano v3, A-05). Vale para Criativos, Quentes, Lojas e Hoje.
 * Fica guardado no navegador; lista vazia quer dizer "todos os mercados".
 */
const CHAVE = 'adspy.mercado'
const EVENTO = 'adspy:mercado'

/** Mercados conhecidos, na ordem de prioridade do projeto. Serve de reserva se a API não responder. */
export const MERCADOS_PADRAO: { group: string; label: string; countries: string[] }[] = [
  { group: 'br', label: 'Brasil', countries: ['BR'] },
  { group: 'us', label: 'Estados Unidos', countries: ['US'] },
  { group: 'latam', label: 'América Latina', countries: ['MX', 'CO', 'CL', 'PE', 'AR'] },
  { group: 'europe', label: 'Europa', countries: ['PT', 'ES', 'IT', 'DE', 'FR'] },
  { group: 'others', label: 'Outros', countries: ['CA', 'GB', 'AU'] },
]

export function normalizarPaises(valores: string[]): string[] {
  const limpos = valores
    .flatMap((v) => v.split(','))
    .map((v) => v.trim().toUpperCase())
    .filter((v) => /^[A-Z]{2}$/.test(v))
  return [...new Set(limpos)]
}

function ler(): string {
  try {
    return normalizarPaises([window.localStorage.getItem(CHAVE) ?? '']).join(',')
  } catch {
    return ''
  }
}

function assinar(aoMudar: () => void) {
  window.addEventListener(EVENTO, aoMudar)
  window.addEventListener('storage', aoMudar)
  return () => {
    window.removeEventListener(EVENTO, aoMudar)
    window.removeEventListener('storage', aoMudar)
  }
}

/** Leitura direta, para usar fora de componentes (efeitos, eventos). */
export function lerMercado(): string[] {
  const texto = ler()
  return texto ? texto.split(',') : []
}

export function gravarMercado(paises: string[]) {
  const valor = normalizarPaises(paises).join(',')
  try {
    if (valor) window.localStorage.setItem(CHAVE, valor)
    else window.localStorage.removeItem(CHAVE)
  } catch {
    /* navegador sem armazenamento: o mercado vale só até recarregar */
  }
  window.dispatchEvent(new Event(EVENTO))
}

/** Países do mercado escolhido (vazio = todos). A lista é estável enquanto o mercado não muda. */
export function useMarket(): string[] {
  const texto = useSyncExternalStore(assinar, ler, () => '')
  return useMemo(() => (texto ? texto.split(',') : []), [texto])
}

export function mesmoMercado(a: string[], b: string[]): boolean {
  return a.length === b.length && [...a].sort().join(',') === [...b].sort().join(',')
}
