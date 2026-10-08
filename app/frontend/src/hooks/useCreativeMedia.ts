import { useEffect, useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { useCreative } from '@/hooks/useCreatives'
import { INTERVALO_CONSULTA_MS, useRefreshWindow } from '@/hooks/useRefreshWindow'
import { ApiError, apiJson } from '@/lib/api'
import type { CreativeDetail, JobQueuedResult } from '@/lib/types'

type Tipo = 'archive' | 'enrich'
interface Tarefa {
  tipo: Tipo
  /** Valor de antes (situação da mídia ou data da última leitura), para saber o que mudou. */
  baseline: string | null
}

function concluida(tarefa: Tarefa | null, dados: CreativeDetail | undefined) {
  if (!tarefa) return true
  if (tarefa.tipo === 'archive') {
    const s = dados?.creative.media_status ?? null
    return s === 'full' || (s === 'failed' && tarefa.baseline !== 'failed')
  }
  const lp = dados?.landing_page
  return !!lp && lp.status !== 'pending' && (lp.last_checked_at ?? null) !== tarefa.baseline
}

/**
 * Ações de mídia e de funil do dossiê: "Arquivar vídeo" e "Ler página de venda".
 * Depois de enfileirar, consulta o dossiê a cada 5 s por até 2 minutos.
 */
export function useCreativeMedia(id: string | number | undefined) {
  const qc = useQueryClient()
  const chave = ['creative', String(id)]
  const janela = useRefreshWindow()
  const [tarefa, setTarefa] = useState<Tarefa | null>(null)

  // Segunda observadora da mesma consulta: é ela que liga a consulta periódica.
  const consulta = useCreative(id, true, (q) =>
    janela.ativa && !concluida(tarefa, q.state.data) ? INTERVALO_CONSULTA_MS : false,
  )
  const emAndamento = janela.ativa && !concluida(tarefa, consulta.data)

  // Avisa quando o vídeo termina de baixar (ou falha) durante a espera.
  const statusMidia = consulta.data?.creative.media_status ?? null
  const anterior = useRef(statusMidia)
  useEffect(() => {
    if (anterior.current !== statusMidia && tarefa?.tipo === 'archive' && janela.ativa) {
      if (statusMidia === 'full') toast.success('Vídeo arquivado. Já dá para assistir e usar o storyboard.')
      if (statusMidia === 'failed') toast.error('Não consegui baixar o vídeo. Tente de novo mais tarde.')
    }
    anterior.current = statusMidia
  }, [statusMidia, tarefa, janela.ativa])

  const fila = useMutation({
    mutationFn: (tipo: Tipo) => apiJson.post<JobQueuedResult>(`/creatives/${id}/${tipo}`),
  })

  async function enfileirar(tipo: Tipo, aviso: string) {
    try {
      const dados = qc.getQueryData<CreativeDetail>(chave)
      const baseline =
        tipo === 'archive' ? (dados?.creative.media_status ?? null) : (dados?.landing_page?.last_checked_at ?? null)
      await fila.mutateAsync(tipo)
      setTarefa({ tipo, baseline })
      janela.iniciar()
      toast.success(aviso)
      qc.invalidateQueries({ queryKey: chave })
    } catch (err) {
      toast.error(
        err instanceof ApiError ? err.detail : 'Não consegui colocar a tarefa na fila. Tente de novo.',
      )
    }
  }

  const enviando = (tipo: Tipo) => fila.isPending && fila.variables === tipo
  return {
    arquivando: enviando('archive') || (emAndamento && tarefa?.tipo === 'archive'),
    lendo: enviando('enrich') || (emAndamento && tarefa?.tipo === 'enrich'),
    arquivarVideo: () =>
      enfileirar('archive', 'Arquivando o vídeo. Pode levar de alguns segundos a alguns minutos.'),
    lerPaginaDeVenda: () =>
      enfileirar('enrich', 'Lendo a página de venda. A tela atualiza sozinha em instantes.'),
  }
}
