import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Janela de consulta periódica: depois de enfileirar uma tarefa, a tela consulta de novo
 * a cada 5 s por até 2 minutos (plano-frontend §3, regra 7).
 */
export const INTERVALO_CONSULTA_MS = 5000
export const JANELA_CONSULTA_MS = 120_000

export function useRefreshWindow(duracaoMs = JANELA_CONSULTA_MS) {
  const [ativa, setAtiva] = useState(false)
  const timer = useRef<number | undefined>(undefined)

  const iniciar = useCallback(() => {
    window.clearTimeout(timer.current)
    setAtiva(true)
    timer.current = window.setTimeout(() => setAtiva(false), duracaoMs)
  }, [duracaoMs])

  const parar = useCallback(() => {
    window.clearTimeout(timer.current)
    setAtiva(false)
  }, [])

  useEffect(() => () => window.clearTimeout(timer.current), [])

  return { ativa, iniciar, parar }
}
