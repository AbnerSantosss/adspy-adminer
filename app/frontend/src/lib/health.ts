import { formatTime } from '@/lib/format'
import type { HealthStatus } from '@/lib/types'

export type CorSaude = 'verde' | 'amarelo' | 'vermelho' | 'cinza'

/** Depois de quantas horas sem coleta o indicador vira "atrasada" (palavras-chave rodam a cada 24 h). */
const HORAS_ATE_ATRASO = 26

/** Traduz o retorno de `GET /api/health` na cor e no texto do indicador do topo. */
export function interpretarSaude(
  health: HealthStatus | undefined,
  semConexao: boolean,
  agora: Date = new Date(),
): { cor: CorSaude; texto: string } {
  if (semConexao) return { cor: 'cinza', texto: 'sem conexão com a API' }
  if (!health) return { cor: 'cinza', texto: 'verificando a coleta…' }

  if (health.db === false) return { cor: 'vermelho', texto: 'banco de dados fora do ar' }

  const pausa = health.collect_paused_until ? new Date(health.collect_paused_until) : null
  if (pausa && !Number.isNaN(pausa.getTime()) && pausa > agora) {
    return { cor: 'vermelho', texto: `coleta bloqueada até ${formatTime(pausa)}` }
  }

  const status = health.last_collect_status
  if ((health.failing_streak ?? 0) >= 3 || status === 'error' || status === 'blocked') {
    return { cor: 'vermelho', texto: 'coleta com falhas' }
  }

  if (!health.last_collect_at) return { cor: 'cinza', texto: 'sem coleta ainda' }

  const ultima = new Date(health.last_collect_at)
  const horas = (agora.getTime() - ultima.getTime()) / 3_600_000
  if (horas > HORAS_ATE_ATRASO) return { cor: 'amarelo', texto: 'coleta atrasada' }
  if (health.status === 'degraded') return { cor: 'amarelo', texto: 'coleta com avisos' }

  return { cor: 'verde', texto: `coleta ok · última às ${formatTime(ultima)}` }
}
