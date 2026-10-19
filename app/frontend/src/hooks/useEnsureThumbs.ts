import { useCallback, useEffect, useState, useSyncExternalStore } from 'react'
import { api } from '@/lib/api'

/**
 * Miniatura sob demanda: só dos cartões que aparecem na tela.
 *
 * Cada miniatura sem imagem avisa quando entra na tela (IntersectionObserver). Os pedidos dos
 * cartões visíveis se juntam num lote só (até 60 ids) para `POST /api/media/thumbs/ensure`, que
 * põe o download na fila com prioridade alta. Os ids que continuam baixando são perguntados de
 * novo algumas vezes (4 s, 10 s e 20 s); o endereço que chega fica guardado aqui e vale para
 * todas as telas, sem recarregar as listas.
 */

export type ThumbState = 'ok' | 'carregando' | 'indisponivel'

interface EnsureThumbsOut {
  queued: number
  already_ok: number
  no_source: number
  failed: number
  thumbs: Record<string, string>
  pending: number[]
  unavailable: number[]
}

interface Entrada {
  estado: ThumbState
  url?: string
}

const LOTE_MAX = 60
const ESPERA_LOTE_MS = 150
/** Novas perguntas para quem continua baixando (no máximo 3). */
const REPETICOES_MS = [4_000, 10_000, 20_000]

const mapa = new Map<number, Entrada>()
const ouvintes = new Set<() => void>()
let fila: number[] = []
let timer: ReturnType<typeof setTimeout> | null = null

function avisar() {
  for (const f of ouvintes) f()
}

function inscrever(f: () => void) {
  ouvintes.add(f)
  return () => {
    ouvintes.delete(f)
  }
}

function aplicar(resp: EnsureThumbsOut) {
  for (const [id, url] of Object.entries(resp.thumbs ?? {})) {
    if (url) mapa.set(Number(id), { estado: 'ok', url })
  }
  for (const id of resp.unavailable ?? []) mapa.set(id, { estado: 'indisponivel' })
}

async function pedir(ids: number[], tentativa: number) {
  for (let i = 0; i < ids.length; i += LOTE_MAX) {
    const parte = ids.slice(i, i + LOTE_MAX)
    try {
      const resp = await api<EnsureThumbsOut>('/media/thumbs/ensure', {
        method: 'POST',
        body: JSON.stringify({ creative_ids: parte }),
      })
      aplicar(resp)
      const pendentes = (resp.pending ?? []).filter((id) => mapa.get(id)?.estado === 'carregando')
      if (pendentes.length) {
        if (tentativa < REPETICOES_MS.length) {
          setTimeout(() => void pedir(pendentes, tentativa + 1), REPETICOES_MS[tentativa])
        } else {
          // demorou demais: bloco neutro agora; a próxima atualização da lista traz a imagem
          for (const id of pendentes) mapa.set(id, { estado: 'indisponivel' })
        }
      }
    } catch {
      for (const id of parte) {
        if (mapa.get(id)?.estado === 'carregando') mapa.set(id, { estado: 'indisponivel' })
      }
    }
    avisar()
  }
}

function despachar() {
  timer = null
  const ids = fila
  fila = []
  if (ids.length) void pedir(ids, 0)
}

/** Pede a miniatura de um criativo (uma vez por sessão da página; pedidos repetidos são ignorados). */
export function solicitarMiniatura(creativeId: number) {
  if (mapa.has(creativeId)) return
  mapa.set(creativeId, { estado: 'carregando' })
  fila.push(creativeId)
  avisar()
  if (fila.length >= LOTE_MAX) {
    if (timer) clearTimeout(timer)
    despachar()
  } else if (!timer) {
    timer = setTimeout(despachar, ESPERA_LOTE_MS)
  }
}

/**
 * Miniatura de um criativo com pedido sob demanda.
 *
 * - `src` é o endereço que a lista já trouxe (pode faltar);
 * - sem `src`, quando o elemento do `ref` entra na tela, o criativo entra no próximo lote;
 * - devolve o endereço a usar e o estado: `carregando` (mostrar brilho), `indisponivel` (bloco
 *   neutro) ou `ok`.
 */
export function useEnsureThumb<T extends Element = HTMLDivElement>(
  creativeId: number | null | undefined,
  src: string | null | undefined,
) {
  const [el, setEl] = useState<T | null>(null)
  const ref = useCallback((node: T | null) => setEl(node), [])
  const entrada = useSyncExternalStore(
    inscrever,
    () => (creativeId ? mapa.get(creativeId) : undefined),
    () => undefined,
  )
  const precisa = !src && !!creativeId

  useEffect(() => {
    if (!precisa || !creativeId || !el || mapa.has(creativeId)) return
    if (typeof IntersectionObserver === 'undefined') {
      solicitarMiniatura(creativeId)
      return
    }
    const obs = new IntersectionObserver(
      (itens) => {
        if (itens.some((i) => i.isIntersecting)) {
          solicitarMiniatura(creativeId)
          obs.disconnect()
        }
      },
      { rootMargin: '200px' },
    )
    obs.observe(el)
    return () => obs.disconnect()
  }, [precisa, creativeId, el])

  if (src) return { ref, src, estado: 'ok' as ThumbState }
  if (!creativeId) return { ref, src: null, estado: 'indisponivel' as ThumbState }
  if (entrada?.estado === 'ok' && entrada.url) return { ref, src: entrada.url, estado: 'ok' as ThumbState }
  // ainda não entrou na tela: brilho, para não piscar o bloco neutro antes do pedido
  return { ref, src: null, estado: (entrada?.estado ?? 'carregando') as ThumbState }
}
