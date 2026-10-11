import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { useArchiveVideo } from '@/hooks/useArchiveVideo'
import { useCreative } from '@/hooks/useCreatives'
import { INTERVALO_CONSULTA_MS, useRefreshWindow } from '@/hooks/useRefreshWindow'
import { ApiError, apiJson } from '@/lib/api'
import type { CreativeDetail, JobQueuedResult } from '@/lib/types'

/** A leitura terminou quando a página de venda saiu de 'pending' com data de leitura nova. */
function leituraConcluida(antes: string | null | undefined, dados: CreativeDetail | undefined) {
  if (antes === undefined) return true
  const lp = dados?.landing_page
  return !!lp && lp.status !== 'pending' && (lp.last_checked_at ?? null) !== antes
}

/**
 * Ações de mídia e de funil do dossiê: "Baixar e assistir" (download do vídeo, o mesmo do play
 * da grade, em `useArchiveVideo`) e "Ler página de venda" (consulta a cada 5 s por até 2 minutos).
 */
export function useCreativeMedia(id: string | number | undefined) {
  const qc = useQueryClient()
  const chave = ['creative', String(id)]
  const video = useArchiveVideo(id)
  const janela = useRefreshWindow()
  // Data da última leitura antes do pedido; `undefined` enquanto nada foi pedido.
  const [lidaEm, setLidaEm] = useState<string | null | undefined>(undefined)

  // Segunda observadora da mesma consulta: é ela que liga a consulta periódica.
  const consulta = useCreative(id, true, (q) =>
    janela.ativa && !leituraConcluida(lidaEm, q.state.data) ? INTERVALO_CONSULTA_MS : false,
  )
  const lendoAgora = janela.ativa && !leituraConcluida(lidaEm, consulta.data)

  const fila = useMutation({
    mutationFn: () => apiJson.post<JobQueuedResult>(`/creatives/${id}/enrich`),
  })

  async function lerPaginaDeVenda() {
    try {
      const dados = qc.getQueryData<CreativeDetail>(chave)
      const antes = dados?.landing_page?.last_checked_at ?? null
      await fila.mutateAsync()
      setLidaEm(antes)
      janela.iniciar()
      toast.success('Lendo a página de venda. A tela atualiza sozinha em instantes.')
      qc.invalidateQueries({ queryKey: chave })
    } catch (err) {
      toast.error(
        err instanceof ApiError ? err.detail : 'Não consegui colocar a tarefa na fila. Tente de novo.',
      )
    }
  }

  return {
    arquivando: video.baixando,
    lendo: fila.isPending || lendoAgora,
    arquivarVideo: () => video.baixar(),
    lerPaginaDeVenda,
  }
}
