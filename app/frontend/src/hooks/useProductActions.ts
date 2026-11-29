import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { INTERVALO_CONSULTA_MS, useRefreshWindow } from '@/hooks/useRefreshWindow'
import { useProduct } from '@/hooks/useProducts'
import { ApiError, apiJson } from '@/lib/api'
import type { BrazilMatchIn, JobQueuedResult, ProductDetail, ProductPatch } from '@/lib/types'

type Tarefa = 'enrich' | 'render'

/**
 * Ações do produto: favoritar, ocultar, ler a página de novo e capturar a página.
 * Ler e capturar são tarefas demoradas: a tela consulta de novo a cada 5 s por até 2 minutos.
 */
export function useProductActions(id: string | number | undefined) {
  const qc = useQueryClient()
  const chave = ['product', String(id)]
  const janela = useRefreshWindow()
  const [tarefa, setTarefa] = useState<{ tipo: Tarefa; baseline: string | null } | null>(null)

  const concluida = (dados: ProductDetail | undefined) =>
    !tarefa || (dados?.landing_page?.last_checked_at ?? null) !== tarefa.baseline

  // Segunda observadora da mesma consulta: é ela que liga a consulta periódica.
  const consulta = useProduct(id, (q) =>
    janela.ativa && !concluida(q.state.data) ? INTERVALO_CONSULTA_MS : false,
  )
  const trabalhando = janela.ativa && !!tarefa && !concluida(consulta.data)

  function atualizarListas() {
    qc.invalidateQueries({ queryKey: chave })
    qc.invalidateQueries({ queryKey: ['products'] })
  }

  const patch = useMutation({
    mutationFn: (p: ProductPatch) => apiJson.patch<unknown>(`/products/${id}`, p),
    onSuccess: atualizarListas,
  })

  async function alterar(p: ProductPatch, sucesso: string) {
    try {
      await patch.mutateAsync(p)
      toast.success(sucesso)
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui salvar a mudança. Tente de novo.')
    }
  }

  const fila = useMutation({
    mutationFn: (tipo: Tarefa) => apiJson.post<JobQueuedResult>(`/products/${id}/${tipo}`),
  })

  const semelhante = useMutation({
    mutationFn: (body: BrazilMatchIn | null) =>
      body === null
        ? apiJson.del(`/products/${id}/brazil-match`)
        : apiJson.put<unknown>(`/products/${id}/brazil-match`, body),
    // A ficha mexe no custo, na nota e, se marcado, em "Meus produtos": tudo isso recarrega.
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: chave })
      for (const k of ['pricing', 'opportunity', 'recommended', 'products', 'my-products']) {
        qc.invalidateQueries({ queryKey: [k] })
      }
    },
  })

  async function salvarSemelhante(body: BrazilMatchIn | null): Promise<boolean> {
    try {
      await semelhante.mutateAsync(body)
      toast.success(body === null ? 'Ficha do fornecedor esquecida.' : 'Ficha do fornecedor salva. Preço e nota recalculados.')
      return true
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui salvar. Tente de novo.')
      return false
    }
  }

  async function enfileirar(tipo: Tarefa, aviso: string) {
    try {
      const baseline = qc.getQueryData<ProductDetail>(chave)?.landing_page?.last_checked_at ?? null
      await fila.mutateAsync(tipo)
      setTarefa({ tipo, baseline })
      janela.iniciar()
      toast.success(aviso)
    } catch (err) {
      toast.error(
        err instanceof ApiError ? err.detail : 'Não consegui colocar a tarefa na fila. Tente de novo.',
      )
    }
  }

  return {
    pendente: patch.isPending,
    trabalhando: trabalhando || fila.isPending,
    favoritar: (favorito: boolean) =>
      alterar(
        { favorite: favorito },
        favorito ? 'Produto adicionado aos favoritos.' : 'Produto tirado dos favoritos.',
      ),
    ocultar: (oculto: boolean) =>
      alterar(
        { hidden: oculto },
        oculto ? 'Produto ocultado. Ele some da lista de Quentes.' : 'Produto voltou para a lista de Quentes.',
      ),
    salvandoSemelhante: semelhante.isPending,
    salvarSemelhante: (body: BrazilMatchIn) => salvarSemelhante(body),
    limparSemelhante: () => salvarSemelhante(null),
    lerPagina: () => enfileirar('enrich', 'Lendo a página de venda. A tela atualiza sozinha em instantes.'),
    capturarPagina: () => enfileirar('render', 'Capturando a página. A tela atualiza sozinha em instantes.'),
  }
}
