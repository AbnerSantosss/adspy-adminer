import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'

type Valor = string | number | boolean

/**
 * Guarda os filtros de uma tela na URL (`?q=…&pagina=2`), em vez de só na memória.
 * Assim dá para recarregar, voltar e compartilhar a tela do jeito que ela estava.
 * Valores iguais ao padrão não entram na URL; booleanos viram "1". Outros parâmetros
 * da URL (como o mercado) são preservados.
 */
export function useUrlFilters<T extends Record<string, Valor>>(padrao: T): [T, (mudanca: Partial<T>) => void] {
  const [sp, setSp] = useSearchParams()

  const valores: Record<string, Valor> = {}
  for (const chave of Object.keys(padrao)) {
    const d = padrao[chave]
    const bruto = sp.get(chave)
    if (bruto === null) valores[chave] = d
    else if (typeof d === 'number') {
      const n = Number(bruto)
      valores[chave] = Number.isFinite(n) ? n : d
    } else if (typeof d === 'boolean') valores[chave] = bruto === '1'
    else valores[chave] = bruto
  }

  const mudar = useCallback(
    (mudanca: Partial<T>) => {
      const proximo = new URLSearchParams(sp)
      for (const [chave, valor] of Object.entries(mudanca)) {
        if (valor === undefined || valor === padrao[chave] || valor === '') proximo.delete(chave)
        else proximo.set(chave, typeof valor === 'boolean' ? '1' : String(valor))
      }
      setSp(proximo, { replace: true })
    },
    [sp, setSp, padrao],
  )

  return [valores as T, mudar]
}
