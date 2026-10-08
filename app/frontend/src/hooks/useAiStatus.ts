import { useHealth } from '@/hooks/useHealth'

export type SituacaoIa = 'desconhecida' | 'ligada' | 'desligada' | 'teto'

/** Situação da IA a partir de `GET /api/health`. Sem o bloco `ai`, não afirma nada (não mostra aviso). */
export function useAiStatus() {
  const { data } = useHealth()
  const ai = data?.ai
  const situacao: SituacaoIa = !ai ? 'desconhecida' : !ai.enabled ? 'desligada' : ai.cap_reached ? 'teto' : 'ligada'
  return { ai, situacao, bloqueada: situacao === 'desligada' || situacao === 'teto' }
}
