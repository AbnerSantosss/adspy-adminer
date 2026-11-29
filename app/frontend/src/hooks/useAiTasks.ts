import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { MotivoIa } from '@/components/common/ErrorState'
import { ApiError, getAiProviders, getAiResults, runProductAi, runTranslateAdapt, runVision } from '@/lib/api'
import type { AiErrorKind, AiResultsOut, AiTaskId, ProductAiTask } from '@/lib/types'

/**
 * Tarefas de IA sob demanda (plano v4 T2): veredito e resumo executivo do produto, tradução e
 * adaptação do criativo. O pedido vai para a fila; `useAiResults` acompanha até ficar pronto.
 */

type Assunto = 'product' | 'creative'

const chaveResultados = (tipo: Assunto, id: number) => ['ai-results', tipo, id] as const

/** Intervalo da consulta enquanto houver pedido na fila ou rodando. */
const ESPERA_MS = 3_000

/**
 * Último resultado de cada tarefa e os pedidos em andamento. Enquanto houver pedido `pending` ou
 * `running`, consulta de novo a cada 3 s; depois para sozinho.
 */
export function useAiResults(tipo: Assunto, id: number | null | undefined, task?: AiTaskId) {
  return useQuery({
    queryKey: [...chaveResultados(tipo, id ?? 0), task ?? 'todas'],
    queryFn: () => getAiResults(tipo, id as number, task),
    enabled: typeof id === 'number' && id > 0,
    staleTime: 10_000,
    retry: false,
    refetchInterval: (query) => (emAndamento(query.state.data) ? ESPERA_MS : false),
  })
}

/** Há pedido na fila ou rodando (para mostrar "Analisando…"). */
export function emAndamento(data: AiResultsOut | undefined, task?: AiTaskId): boolean {
  return (data?.jobs ?? []).some(
    (j) => (j.status === 'pending' || j.status === 'running') && (!task || j.task === task),
  )
}

function invalidarResultados(qc: ReturnType<typeof useQueryClient>, tipo: Assunto, id: number) {
  qc.invalidateQueries({ queryKey: chaveResultados(tipo, id) })
  qc.invalidateQueries({ queryKey: ['health'] }) // o gasto do mês muda
}

/** Pede o veredito (`opportunity-verdict`) ou o resumo (`executive-summary`) de um produto. */
export function useRunProductAi(productId: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ task, force = false }: { task: ProductAiTask; force?: boolean }) =>
      runProductAi(productId, task, force),
    onSuccess: () => invalidarResultados(qc, 'product', productId),
  })
}

/** Pede a tradução e adaptação para o Brasil de um criativo. */
export function useRunVision(creativeId: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ force = false }: { force?: boolean } = {}) => runVision(creativeId, force),
    onSuccess: () => invalidarResultados(qc, 'creative', creativeId),
  })
}

export function useRunTranslateAdapt(creativeId: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ force = false }: { force?: boolean } = {}) => runTranslateAdapt(creativeId, force),
    onSuccess: () => invalidarResultados(qc, 'creative', creativeId),
  })
}

/** Fornecedores de IA (sem chaves) e quem atende cada tarefa. */
export function useAiProviders() {
  return useQuery({
    queryKey: ['ai-providers'],
    queryFn: getAiProviders,
    staleTime: 30_000,
    retry: false,
  })
}

/**
 * Motivo do erro de IA para o `ErrorState` (`iaReason`). `rede` não tem texto próprio lá: vira
 * `outro` (mensagem genérica, com a frase da API como detalhe).
 */
export function motivoIa(kind: AiErrorKind | undefined): MotivoIa | undefined {
  if (!kind) return undefined
  return kind === 'rede' ? 'outro' : kind
}

/** Motivo do erro de IA de um erro qualquer (só `ApiError` com `ai_error` tem). */
export function motivoIaDoErro(err: unknown): MotivoIa | undefined {
  return err instanceof ApiError ? motivoIa(err.aiError) : undefined
}
