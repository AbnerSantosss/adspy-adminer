import { createContext, useContext } from 'react'

/** O mínimo que o painel "Mais deste anunciante" precisa saber da página. */
export interface AnuncianteAlvo {
  id: number
  name: string
}

export type AbrirAnunciante = (alvo: AnuncianteAlvo) => void

/**
 * Abre o painel "Mais deste anunciante". O valor é uma função estável, então quem usa o contexto
 * (os cartões da grade) não redesenha quando o painel abre ou fecha.
 */
export const AdvertiserSheetContext = createContext<AbrirAnunciante>(() => {})

export function useAdvertiserSheet(): AbrirAnunciante {
  return useContext(AdvertiserSheetContext)
}
