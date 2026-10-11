import { useEffect, useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { useCreative } from '@/hooks/useCreatives'
import { INTERVALO_CONSULTA_MS, useRefreshWindow } from '@/hooks/useRefreshWindow'
import { ApiError, apiJson } from '@/lib/api'
import type { CreativeDetail, CreativeListItem, JobQueuedResult, Paginated } from '@/lib/types'

/** Baixar um vídeo pode esperar a fila: a tela consulta por até 10 minutos. */
export const JANELA_DOWNLOAD_MS = 10 * 60_000

type Fim = 'full' | 'failed' | null

/** Terminou? 'full' quando o vídeo chegou; 'failed' quando falhou agora (não valia antes). */
function resultado(antes: string | null, dados: CreativeDetail | undefined): Fim {
  const s = dados?.creative.media_status ?? null
  if (s === 'full') return 'full'
  if (s === 'failed' && antes !== 'failed') return 'failed'
  return null
}

interface AcaoDoAviso {
  label: string
  onClick: () => void
}

/**
 * Download do vídeo sob demanda (`POST /creatives/{id}/archive`), usado pelo play da grade e
 * pelo player do dossiê. Depois de pedir, consulta o criativo a cada 5 s até o vídeo chegar
 * (`media_status = 'full'`), falhar ou passar 10 minutos. Ao chegar, avisa "Vídeo pronto" e
 * marca o criativo como baixado nas listas já carregadas.
 *
 * `acaoPronto`: botão opcional do aviso "Vídeo pronto" (a grade usa "Assistir").
 */
export function useArchiveVideo(id: number | string | undefined, acaoPronto?: AcaoDoAviso) {
  const qc = useQueryClient()
  const janela = useRefreshWindow(JANELA_DOWNLOAD_MS)
  // Situação da mídia no momento do pedido; `undefined` enquanto nada foi pedido.
  const [antes, setAntes] = useState<string | null | undefined>(undefined)
  // Cada pedido ganha um número; o aviso de fim sai uma vez só por pedido.
  const [rodada, setRodada] = useState(0)
  const avisada = useRef(0)
  const pedido = antes !== undefined

  const consulta = useCreative(id, pedido, (q) =>
    pedido && janela.ativa && resultado(antes ?? null, q.state.data) === null ? INTERVALO_CONSULTA_MS : false,
  )
  const fim = pedido ? resultado(antes ?? null, consulta.data) : null
  const esperando = pedido && janela.ativa && fim === null

  const pedir = useMutation({
    mutationFn: () => apiJson.post<JobQueuedResult>(`/creatives/${id}/archive`),
  })

  const acaoRef = useRef(acaoPronto)
  useEffect(() => {
    acaoRef.current = acaoPronto
  }, [acaoPronto])

  // Avisos de fim: chegou, falhou ou a espera acabou sem resposta.
  const { ativa, parar } = janela
  useEffect(() => {
    if (!pedido || avisada.current === rodada) return
    if (fim === null && ativa) return
    avisada.current = rodada
    if (fim === 'full') {
      parar()
      qc.setQueriesData<Paginated<CreativeListItem>>({ queryKey: ['creatives'] }, (atual) =>
        Array.isArray(atual?.items)
          ? {
              ...atual,
              items: atual.items.map((c) =>
                String(c.id) === String(id) ? { ...c, media_status: 'full', has_video: true } : c,
              ),
            }
          : atual,
      )
      toast.success('Vídeo pronto', { description: 'Ficou guardado no seu computador.', action: acaoRef.current })
    } else if (fim === 'failed') {
      parar()
      toast.error('Não consegui baixar o vídeo. Tente de novo mais tarde.')
    } else {
      toast.info('O vídeo ainda não chegou. O sistema continua tentando; volte daqui a pouco.')
    }
  }, [pedido, rodada, fim, ativa, parar, qc, id])

  /**
   * Pede o download. `situacao` é o `media_status` que a tela conhece (a grade passa o do
   * cartão); sem ela, vale o do dossiê em cache.
   */
  async function baixar(situacao?: string | null) {
    if (esperando || pedir.isPending) return
    try {
      const atual =
        situacao !== undefined
          ? situacao
          : (qc.getQueryData<CreativeDetail>(['creative', String(id)])?.creative.media_status ?? null)
      await pedir.mutateAsync()
      setAntes(atual === 'full' ? null : atual)
      setRodada((n) => n + 1)
      janela.iniciar()
      qc.invalidateQueries({ queryKey: ['creative', String(id)] })
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui pedir o download do vídeo. Tente de novo.')
    }
  }

  return {
    /** Pedido enviado e o vídeo ainda não chegou. */
    baixando: pedir.isPending || esperando,
    /** O vídeo chegou depois do pedido feito nesta tela (a lista pode ainda não saber). */
    baixou: fim === 'full',
    baixar,
  }
}
