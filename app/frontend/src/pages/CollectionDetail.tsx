import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Export, FolderOpen, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { PathsDialog } from '@/components/common/PathsDialog'
import { Skeleton } from '@/components/common/Skeleton'
import { CreativeCard } from '@/components/creative/CreativeCard'
import { PageHeader } from '@/components/layout/PageHeader'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/input'
import {
  useCollection,
  useExportCollection,
  useRemoveFromCollection,
  useSaveItemNote,
} from '@/hooks/useCollections'
import { ApiError } from '@/lib/api'
import { formatNumber } from '@/lib/format'
import { Stagger } from '@/lib/motion'
import type { CollectionItem } from '@/lib/types'

function mensagem(err: unknown) {
  return err instanceof ApiError ? err.detail : 'Não consegui salvar a mudança. Tente de novo.'
}

/** Nota pessoal de um item: grava ao sair do campo, só se o texto mudou. */
function NotaDoItem({
  colecaoId,
  item,
  salvar,
}: {
  colecaoId: number
  item: CollectionItem
  salvar: ReturnType<typeof useSaveItemNote>
}) {
  const original = item.note ?? ''
  const [texto, setTexto] = useState(original)
  const [anterior, setAnterior] = useState(original)
  if (original !== anterior) {
    // A coleção foi recarregada com outra nota: acompanha.
    setAnterior(original)
    setTexto(original)
  }

  async function gravar() {
    if (texto === original) return
    try {
      await salvar.mutateAsync({ id: colecaoId, creativeId: item.creative.id, note: texto.trim() })
      toast.success('Nota salva.')
    } catch (err) {
      toast.error(mensagem(err))
    }
  }

  return (
    <div className="grid gap-1 text-xs font-medium text-muted-foreground">
      <span>Minha nota</span>
      <Textarea
        aria-label="Minha nota sobre este criativo"
        value={texto}
        onChange={(e) => setTexto(e.target.value)}
        onBlur={gravar}
        placeholder="Por que guardei este anúncio? O que quero aproveitar dele?"
        rows={3}
        className="min-h-0 text-sm text-foreground"
      />
      {salvar.isPending ? <span>Salvando…</span> : null}
    </div>
  )
}

export default function CollectionDetail() {
  const { id } = useParams()
  const { data, isPending, isError, error, refetch } = useCollection(id)
  const remover = useRemoveFromCollection()
  const salvarNota = useSaveItemNote()
  const exportar = useExportCollection()
  const [caminhos, setCaminhos] = useState<string[]>([])
  const [caminhosAberto, setCaminhosAberto] = useState(false)

  const voltar = (
    <Button asChild variant="ghost" size="sm" className="mb-3">
      <Link to="/colecoes">
        <ArrowLeft weight="duotone" />
        Voltar para as coleções
      </Link>
    </Button>
  )

  if (isError) {
    const naoAchou = error instanceof ApiError && error.status === 404
    return (
      <div>
        {voltar}
        <ErrorState
          message={naoAchou ? 'Não encontrei esta coleção. Ela pode ter sido excluída.' : error.message}
          onRetry={naoAchou ? undefined : () => refetch()}
        />
      </div>
    )
  }

  if (isPending) {
    return (
      <div>
        {voltar}
        <Skeleton className="mb-5 h-10 w-1/3" />
        <div className="creative-grid">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-80 w-full" />
          ))}
        </div>
      </div>
    )
  }

  const itens = data.items ?? []

  async function tirar(item: CollectionItem) {
    try {
      await remover.mutateAsync({ id: data!.id, creativeId: item.creative.id })
      toast.success('Criativo tirado da coleção.')
    } catch (err) {
      toast.error(mensagem(err))
    }
  }

  async function exportarColecao() {
    try {
      const r = await exportar.mutateAsync(data!.id)
      setCaminhos(r.paths ?? [])
      setCaminhosAberto(true)
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui exportar a coleção. Tente de novo.')
    }
  }

  return (
    <div>
      {voltar}
      <PageHeader
        title={data.name}
        description={`${formatNumber(itens.length)} ${itens.length === 1 ? 'criativo' : 'criativos'} nesta coleção.`}
        actions={
          <Button variant="outline" onClick={exportarColecao} loading={exportar.isPending} disabled={exportar.isPending || itens.length === 0}>
            <Export weight="duotone" />
            {exportar.isPending ? 'Exportando…' : 'Exportar coleção'}
          </Button>
        }
      />

      {itens.length === 0 ? (
        <EmptyState
          icon={FolderOpen}
          title="Esta coleção está vazia"
          description="Na grade de criativos, abra o menu “Mais ações” (os três pontinhos) de um cartão e escolha “Adicionar à coleção”. Dá para marcar vários de uma vez."
          action={
            <Button asChild>
              <Link to="/criativos">Ir para os criativos</Link>
            </Button>
          }
        />
      ) : (
        // Cascata na abertura; o item tirado da coleção some com escala 0,98 (os vizinhos pulam).
        <Stagger className="creative-grid" itemClassName="grid min-w-0" removivel>
          {itens.map((item) => (
            <div key={item.creative.id} className="grid content-start gap-2">
              <CreativeCard creative={item.creative} />
              <NotaDoItem colecaoId={data.id} item={item} salvar={salvarNota} />
              <Button
                variant="ghost"
                size="sm"
                className="justify-self-start"
                loading={remover.isPending && remover.variables?.creativeId === item.creative.id}
                disabled={remover.isPending}
                onClick={() => tirar(item)}
              >
                <Trash weight="duotone" />
                Tirar da coleção
              </Button>
            </div>
          ))}
        </Stagger>
      )}

      <PathsDialog
        open={caminhosAberto}
        onOpenChange={setCaminhosAberto}
        title="Coleção exportada"
        description={
          caminhos.length === 0
            ? 'Nenhuma ficha foi gerada.'
            : `${formatNumber(caminhos.length)} ${caminhos.length === 1 ? 'arquivo gravado' : 'arquivos gravados'}. Abra a pasta no seu computador: são arquivos Markdown, prontos para o Obsidian.`
        }
        paths={caminhos}
      />
    </div>
  )
}
