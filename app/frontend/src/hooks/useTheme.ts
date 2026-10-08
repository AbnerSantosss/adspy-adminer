import { useCallback, useEffect, useState } from 'react'

export type Tema = 'escuro' | 'claro'
const CHAVE = 'adspy-tema'

function lerTema(): Tema {
  try {
    return localStorage.getItem(CHAVE) === 'claro' ? 'claro' : 'escuro'
  } catch {
    return 'escuro'
  }
}

function aplicar(tema: Tema) {
  document.documentElement.classList.toggle('dark', tema === 'escuro')
}

/** Tema escuro por padrão; a escolha fica gravada no localStorage. */
export function useTheme() {
  const [tema, setTema] = useState<Tema>(lerTema)

  useEffect(() => {
    aplicar(tema)
  }, [tema])

  const alternar = useCallback(() => {
    setTema((atual) => {
      const novo: Tema = atual === 'escuro' ? 'claro' : 'escuro'
      try {
        localStorage.setItem(CHAVE, novo)
      } catch {
        /* sem armazenamento: a troca vale só nesta sessão */
      }
      return novo
    })
  }, [])

  return { tema, alternar }
}
