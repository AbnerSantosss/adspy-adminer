import { useEffect, useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { useBriefs } from '@/hooks/useBriefs'
import { useCreative } from '@/hooks/useCreatives'
import { INTERVALO_CONSULTA_MS, useRefreshWindow } from '@/hooks/useRefreshWindow'
import { ApiError, apiJson, ehNaoModelar } from '@/lib/api'
import type { BriefMode, CreativeDetail, JobQueued, MyProductInput } from '@/lib/types'

/** Produto salvo ou preenchido na hora, mais o modo: cenas para gravar ou kit de vídeo com IA. */
export type PedidoDeRoteiro = ({ my_product_id: number } | { my_product: MyProductInput; save: boolean }) & {
  mode: BriefMode
}

type Marca = { valor: string | number | null }

/** Janela de consulta de uma tarefa + o valor de antes, para saber quando o dado novo chegou. */
function useAcompanhamento() {
  const janela = useRefreshWindow()
  const [marca, setMarca] = useState<Marca | null>(null)
  return {
    janela,
    marca,
    iniciar: (valor: string | number | null) => {
      setMarca({ valor })
      janela.iniciar()
    },
  }
}

function mensagemDeErro(err: unknown) {
  return err instanceof ApiError ? err.detail : 'Não consegui colocar a tarefa na fila. Tente de novo.'
}

/**
 * Tarefas de IA do dossiê: transcrever, analisar e modelar roteiro.
 * Depois de enfileirar, consulta o dossiê (e os roteiros) a cada 5 s por até 2 minutos,
 * até o dado novo aparecer.
 */
export function useCreativeAi(id: string | number | undefined) {
  const qc = useQueryClient()
  const chave = ['creative', String(id)]

  const transcricao = useAcompanhamento()
  const analise = useAcompanhamento()
  const roteiro = useAcompanhamento()

  const feitoTranscricao = (d: CreativeDetail | undefined) =>
    !transcricao.marca || (d?.analysis?.transcribed_at ?? null) !== transcricao.marca.valor
  const feitoAnalise = (d: CreativeDetail | undefined) =>
    !analise.marca || (d?.analysis?.analyzed_at ?? null) !== analise.marca.valor

  const consulta = useCreative(id, true, (q) =>
    (transcricao.janela.ativa && !feitoTranscricao(q.state.data)) ||
    (analise.janela.ativa && !feitoAnalise(q.state.data))
      ? INTERVALO_CONSULTA_MS
      : false,
  )

  const feitoRoteiro = (total: number | undefined) => !roteiro.marca || (total ?? 0) > Number(roteiro.marca.valor)
  const briefs = useBriefs(id, (q) =>
    roteiro.janela.ativa && !feitoRoteiro(q.state.data?.total) ? INTERVALO_CONSULTA_MS : false,
  )

  const transcrevendo = transcricao.janela.ativa && !feitoTranscricao(consulta.data)
  const analisando = analise.janela.ativa && !feitoAnalise(consulta.data)
  const modelando = roteiro.janela.ativa && !feitoRoteiro(briefs.data?.total)

  // Avisos quando o resultado chega, ou quando a espera acaba sem resultado.
  const aviso = useRef({ transcrevendo, analisando, modelando })
  useEffect(() => {
    const antes = aviso.current
    const agora = { transcrevendo, analisando, modelando }
    if (antes.transcrevendo && !transcrevendo) {
      if (feitoTranscricao(consulta.data)) {
        toast.success(consulta.data?.analysis?.no_audio ? 'Pronto: o vídeo não tem áudio, só imagem e texto na tela.' : 'Transcrição pronta.')
        qc.invalidateQueries({ queryKey: ['creatives'] })
      } else {
        toast.info('A transcrição está demorando. Volte aqui em alguns minutos.')
      }
    }
    if (antes.analisando && !analisando) {
      if (feitoAnalise(consulta.data)) {
        toast.success('Análise pronta. Veja a aba Anatomia.')
        qc.invalidateQueries({ queryKey: ['creatives'] })
        qc.invalidateQueries({ queryKey: ['health'] })
      } else {
        toast.info('A análise está demorando. Volte aqui em alguns minutos.')
      }
    }
    if (antes.modelando && !modelando) {
      if (feitoRoteiro(briefs.data?.total)) {
        toast.success('Roteiro pronto. Veja a aba Roteiros.')
        qc.invalidateQueries({ queryKey: ['health'] })
      } else {
        toast.info('O roteiro está demorando. Volte aqui em alguns minutos.')
      }
    }
    aviso.current = agora
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [transcrevendo, analisando, modelando])

  const filaTranscricao = useMutation({
    mutationFn: () => apiJson.post<JobQueued>(`/creatives/${id}/transcribe`),
  })
  const filaAnalise = useMutation({
    mutationFn: (force: boolean) => apiJson.post<JobQueued>(`/creatives/${id}/analyze`, { force }),
  })
  const filaRoteiro = useMutation({
    mutationFn: (pedido: PedidoDeRoteiro) => apiJson.post<JobQueued>(`/creatives/${id}/brief`, pedido),
  })

  function atual() {
    return qc.getQueryData<CreativeDetail>(chave)
  }

  /** Cada função devolve true se enfileirou, false se a API recusou (o erro já foi mostrado). */
  async function transcrever(): Promise<boolean> {
    try {
      const base = atual()?.analysis?.transcribed_at ?? null
      await filaTranscricao.mutateAsync()
      transcricao.iniciar(base)
      toast.success('Transcrevendo o vídeo. Roda no seu computador e pode levar alguns minutos.')
      return true
    } catch (err) {
      toast.error(mensagemDeErro(err))
      return false
    }
  }

  async function analisar(force = false): Promise<boolean> {
    try {
      const base = atual()?.analysis?.analyzed_at ?? null
      await filaAnalise.mutateAsync(force)
      analise.iniciar(base)
      toast.success('Analisando o anúncio com a IA. A aba Anatomia atualiza sozinha.')
      return true
    } catch (err) {
      toast.error(mensagemDeErro(err))
      return false
    }
  }

  async function modelar(pedido: PedidoDeRoteiro): Promise<boolean> {
    try {
      const base = briefs.data?.total ?? 0
      await filaRoteiro.mutateAsync(pedido)
      roteiro.iniciar(base)
      toast.success('Escrevendo o roteiro com a IA. Ele aparece na aba Roteiros.')
      qc.invalidateQueries({ queryKey: ['my-products'] })
      return true
    } catch (err) {
      toast.error(mensagemDeErro(err))
      // "Não modelar" (plano v5): recarrega o dossiê para a tela trocar "Modelar" pelo roteiro em conformidade.
      if (ehNaoModelar(err)) qc.invalidateQueries({ queryKey: chave })
      return false
    }
  }

  return {
    transcrever,
    analisar,
    modelar,
    transcrevendo,
    analisando,
    modelando,
    enfileirandoTranscricao: filaTranscricao.isPending,
    enfileirandoAnalise: filaAnalise.isPending,
    enfileirandoRoteiro: filaRoteiro.isPending,
    briefs: briefs.data?.items ?? [],
    briefsCarregando: briefs.isPending,
    briefsErro: briefs.isError ? briefs.error : null,
    recarregarBriefs: () => briefs.refetch(),
  }
}
