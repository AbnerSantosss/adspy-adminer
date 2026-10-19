import type { AiJob, AiResult, AiResultsOut, AiTaskId } from '@/lib/types'

/** Onde está uma tarefa de IA de um produto ou criativo. */
export type EstadoTarefaIa = 'nada' | 'fila' | 'rodando' | 'pronto' | 'falhou'

export interface SituacaoTarefaIa<T> {
  estado: EstadoTarefaIa
  /** Último resultado bom (pode ser antigo mesmo quando o pedido novo falhou). */
  resultado: AiResult<T> | null
  job: AiJob | null
  /** Frase do erro (já sem chave), quando falhou. */
  erro: string | null
  /** Há resultado, mas os dados mudaram desde então (`current=false`). */
  desatualizado: boolean
}

/** Lê o estado de uma tarefa a partir de `GET .../ai` (itens e pedidos). */
export function situacaoDaTarefaIa<T>(data: AiResultsOut | undefined, task: AiTaskId): SituacaoTarefaIa<T> {
  const item = data?.items.find((i) => i.task === task) ?? null
  const job = data?.jobs.find((j) => j.task === task) ?? null
  const bom = item && item.status === 'ok' && item.output ? (item as AiResult<T>) : null
  let estado: EstadoTarefaIa = 'nada'
  let erro: string | null = null
  if (job?.status === 'pending') estado = 'fila'
  else if (job?.status === 'running') estado = 'rodando'
  else if (job?.status === 'failed' && (!item || item.created_at < job.created_at)) {
    estado = 'falhou'
    erro = job.last_error
  } else if (item?.status === 'erro') {
    estado = 'falhou'
    erro = item.error
  } else if (bom) estado = 'pronto'
  return { estado, resultado: bom, job, erro, desatualizado: !!bom && !bom.current }
}
