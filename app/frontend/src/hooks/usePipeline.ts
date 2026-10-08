import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { api, apiJson, ApiError } from '@/lib/api'
import { moverNoQuadro } from '@/lib/pipeline'
import type { PipelineBoard, PipelineCard, PipelineCreateInput, PipelinePatch } from '@/lib/types'

export function usePipeline() {
  return useQuery({
    queryKey: ['pipeline'],
    queryFn: () => api<PipelineBoard>('/pipeline'),
    staleTime: 15_000,
    retry: false,
  })
}

export function useCreatePipelineCard() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (input: PipelineCreateInput) => apiJson.post<PipelineCard>('/pipeline', input),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['pipeline'] }),
  })
}

/** Salva etapa, posição, prioridade ou nota. Mover de etapa atualiza o quadro na hora e desfaz se a API recusar. */
export function useUpdatePipelineCard() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, patch }: { id: number; patch: PipelinePatch }) =>
      apiJson.patch<PipelineCard>(`/pipeline/${id}`, patch),
    onMutate: async ({ id, patch }) => {
      await qc.cancelQueries({ queryKey: ['pipeline'] })
      const anterior = qc.getQueryData<PipelineBoard>(['pipeline'])
      if (anterior) {
        let novo: PipelineBoard = anterior
        if (patch.stage !== undefined) {
          novo = moverNoQuadro(anterior, id, patch.stage, patch.position ?? Number.MAX_SAFE_INTEGER)
        } else if (patch.priority !== undefined || patch.notes !== undefined) {
          novo = {
            ...anterior,
            stages: anterior.stages.map((s) => ({
              ...s,
              cards: s.cards.map((c) =>
                c.id === id
                  ? {
                      ...c,
                      ...(patch.priority !== undefined ? { priority: patch.priority } : {}),
                      ...(patch.notes !== undefined ? { notes: patch.notes } : {}),
                    }
                  : c,
              ),
            })),
          }
        }
        qc.setQueryData(['pipeline'], novo)
      }
      return { anterior }
    },
    onError: (_erro, _vars, ctx) => {
      if (ctx?.anterior) qc.setQueryData(['pipeline'], ctx.anterior)
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: ['pipeline'] })
    },
  })
}

export function useDeletePipelineCard() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => apiJson.del(`/pipeline/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['pipeline'] }),
  })
}

/** "Mandar para a esteira" a partir de um criativo ou de um produto, com os avisos em português. */
export function useSendToPipeline() {
  const criar = useCreatePipelineCard()
  const navigate = useNavigate()

  async function enviar(alvo: { productId?: number; creativeId?: number }) {
    const verEsteira = { label: 'Ver esteira', onClick: () => navigate('/esteira') }
    try {
      await criar.mutateAsync({
        ...(alvo.productId !== undefined ? { product_id: alvo.productId } : {}),
        ...(alvo.creativeId !== undefined ? { creative_id: alvo.creativeId } : {}),
      })
      toast.success('Enviado para a esteira.', { action: verEsteira })
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        toast.info('Já está na esteira.', { action: verEsteira })
      } else {
        toast.error(err instanceof ApiError ? err.detail : 'Não consegui enviar para a esteira. Tente de novo.')
      }
    }
  }

  return { enviar, pendente: criar.isPending }
}
