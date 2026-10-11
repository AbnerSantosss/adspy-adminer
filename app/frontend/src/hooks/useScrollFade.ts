import { useCallback, useEffect, useState } from 'react'

const BASE = '[--fade:2.5rem]'
const ESQUERDA = '[mask-image:linear-gradient(to_right,transparent,black_var(--fade))]'
const DIREITA = '[mask-image:linear-gradient(to_left,transparent,black_var(--fade))]'
const AMBOS =
  '[mask-image:linear-gradient(to_right,transparent,black_var(--fade),black_calc(100%-var(--fade)),transparent)]'

/**
 * Sinal visual de rolagem lateral: esmaece a borda do lado em que ainda há conteúdo escondido.
 * Devolve `[ref, classe]`: a `ref` vai no elemento que rola; a classe é a máscara (vazia quando não há o que rolar).
 * A máscara fica presa à caixa do elemento, então serve para qualquer cor de fundo.
 */
export function useScrollFade<T extends HTMLElement = HTMLDivElement>() {
  const [el, setEl] = useState<T | null>(null)
  const [lados, setLados] = useState({ esquerda: false, direita: false })
  const guardarElemento = useCallback((no: T | null) => setEl(no), [])

  useEffect(() => {
    if (!el) return
    const medir = () => {
      const esquerda = el.scrollLeft > 1
      const direita = el.scrollLeft + el.clientWidth < el.scrollWidth - 1
      setLados((antes) => (antes.esquerda === esquerda && antes.direita === direita ? antes : { esquerda, direita }))
    }
    // O tamanho do conteúdo muda sem o elemento mudar (contagens que chegam depois, linhas novas).
    const tamanho = new ResizeObserver(medir)
    const observar = () => {
      tamanho.disconnect()
      tamanho.observe(el)
      for (const filho of el.children) tamanho.observe(filho)
    }
    const filhos = new MutationObserver(() => {
      observar()
      medir()
    })
    observar()
    filhos.observe(el, { childList: true })
    el.addEventListener('scroll', medir, { passive: true })
    medir()
    return () => {
      tamanho.disconnect()
      filhos.disconnect()
      el.removeEventListener('scroll', medir)
    }
  }, [el])

  const fadeClassName =
    lados.esquerda && lados.direita
      ? `${BASE} ${AMBOS}`
      : lados.direita
        ? `${BASE} ${DIREITA}`
        : lados.esquerda
          ? `${BASE} ${ESQUERDA}`
          : ''

  return [guardarElemento, fadeClassName] as const
}
