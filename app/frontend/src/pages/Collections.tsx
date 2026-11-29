import { useState } from 'react'
import { Link } from 'react-router-dom'
import { FolderOpen, PencilSimple, Plus, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
import { PageHeader } from '@/components/layout/PageHeader'
import { Secao } from '@/components/layout/Secao'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import {
  useCollections,
  useCreateCollection,
  useDeleteCollection,
  useUpdateCollection,
} from '@/hooks/useCollections'
import { ApiError } from '@/lib/api'
import { formatNumber } from '@/lib/format'
import type { Collection } from '@/lib/types'
import { SkeletonSwap, Stagger } from '@/lib/motion'

function Capa({ capas }: { capas: string[] }) {
  const fotos = capas.slice(0, 4)
  if (fotos.length === 0) {
    return (
      <div className="flex aspect-[2/1] items-center justify-center rounded-md bg-muted text-muted-foreground">
        <FolderOpen weight="duotone" className="size-8" />
      </div>
    )
  }
  return (
    <div className="grid aspect-[2/1] grid-cols-4 gap-0.5 overflow-hidden rounded-md bg-muted">
      {fotos.map((src, i) => (
        <img key={i} src={src} alt="" loading="lazy" decoding="async" className="h-full w-full object-cover" />
      ))}
    </div>
  )
}

function mensagem(err: unknown) {
  return err instanceof ApiError ? err.detail : 'Não consegui salvar a mudança. Tente de novo.'
}

export default function Collections() {
  const { data, isPending, isError, error, refetch } = useCollections()
  const criar = useCreateCollection()
  const renomear = useUpdateCollection()
  const excluir = useDeleteCollection()

  const [novaAberta, setNovaAberta] = useState(false)
  const [nome, setNome] = useState('')
  const [editando, setEditando] = useState<Collection | null>(null)
  const [nomeEditado, setNomeEditado] = useState('')
  const [apagando, setApagando] = useState<Collection | null>(null)

  const lista = data?.items ?? []

  async function criarColecao() {
    const limpo = nome.trim()
    if (!limpo) return
    try {
      await criar.mutateAsync({ name: limpo })
      toast.success(`Coleção “${limpo}” criada.`)
      setNome('')
      setNovaAberta(false)
    } catch (err) {
      toast.error(mensagem(err))
    }
  }

  async function salvarNome() {
    const limpo = nomeEditado.trim()
    if (!editando || !limpo) return
    try {
      await renomear.mutateAsync({ id: editando.id, patch: { name: limpo } })
      toast.success('Nome da coleção atualizado.')
      setEditando(null)
    } catch (err) {
      toast.error(mensagem(err))
    }
  }

  async function apagar() {
    if (!apagando) return
    try {
      await excluir.mutateAsync(apagando.id)
      toast.success(`Coleção “${apagando.name}” excluída. Os criativos continuam salvos.`)
      setApagando(null)
    } catch (err) {
      toast.error(mensagem(err))
    }
  }

  return (
    <div>
      <PageHeader
        title="Coleções"
        description="Separe os criativos que merecem estudo, escreva uma nota em cada um e exporte as fichas para o Obsidian."
        actions={
          <Button onClick={() => setNovaAberta(true)}>
            <Plus weight="duotone" />
            Nova coleção
          </Button>
        }
      />

      <Secao
        tom="faixa"
        titulo="Suas coleções"
        descricao="Abra uma coleção para ver os criativos e as notas que você escreveu."
        icone={<FolderOpen size={18} />}
        contagem={lista.length > 0 ? `${formatNumber(lista.length)} ${lista.length === 1 ? 'coleção' : 'coleções'}` : undefined}
      >
      <SkeletonSwap
        loading={isPending}
        skeleton={
          <div className="card-grid-largo">
            {Array.from({ length: 3 }, (_, i) => (
              <Skeleton key={i} className="h-44 w-full" />
            ))}
          </div>
        }
      >
        {() =>
          isError ? (
            <ErrorState message={error.message} onRetry={() => refetch()} />
          ) : !data ? null : lista.length === 0 ? (
            <EmptyState
              icon={FolderOpen}
              title="Você ainda não tem coleções"
              description="Crie uma coleção e depois, na grade de criativos, use o menu “Mais ações” (os três pontinhos) de um cartão, ou marque vários, para adicionar anúncios a ela."
              action={
                <>
                  <Button onClick={() => setNovaAberta(true)}>
                    <Plus weight="duotone" />
                    Criar a primeira coleção
                  </Button>
                  <Button asChild variant="outline">
                    <Link to="/criativos">Ir para os criativos</Link>
                  </Button>
                </>
              }
            />
          ) : (
            <Stagger className="card-grid-largo" itemClassName="grid min-w-0">
              {lista.map((c) => (
                <Card key={c.id} className="grid gap-3 p-3">
                  <Link
                    to={`/colecoes/${c.id}`}
                    className="grid gap-3 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <Capa capas={c.covers ?? []} />
                    <div className="min-w-0">
                      <h3 className="truncate text-base font-semibold">{c.name}</h3>
                      <p className="text-sm text-muted-foreground">
                        {formatNumber(c.count)} {c.count === 1 ? 'criativo' : 'criativos'}
                      </p>
                    </div>
                  </Link>
                  <div className="flex gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        setEditando(c)
                        setNomeEditado(c.name)
                      }}
                    >
                      <PencilSimple weight="duotone" />
                      Renomear
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => setApagando(c)}>
                      <Trash weight="duotone" />
                      Excluir
                    </Button>
                  </div>
                </Card>
              ))}
            </Stagger>
          )
        }
      </SkeletonSwap>
      </Secao>

      <Dialog open={novaAberta} onOpenChange={setNovaAberta}>
        <DialogContent className="max-w-md">
          <form
            onSubmit={(e) => {
              e.preventDefault()
              void criarColecao()
            }}
            className="grid gap-4"
          >
            <DialogHeader>
              <DialogTitle>Nova coleção</DialogTitle>
              <DialogDescription>Dê um nome que lembre o motivo, por exemplo “Ganchos de emagrecimento”.</DialogDescription>
            </DialogHeader>
            <Input
              autoFocus
              value={nome}
              onChange={(e) => setNome(e.target.value)}
              placeholder="Nome da coleção"
              aria-label="Nome da coleção"
              maxLength={80}
            />
            <DialogFooter>
              <Button type="button" variant="ghost" onClick={() => setNovaAberta(false)}>
                Cancelar
              </Button>
              <Button type="submit" loading={criar.isPending} disabled={criar.isPending || nome.trim() === ''}>
                {criar.isPending ? 'Criando…' : 'Criar coleção'}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={editando !== null} onOpenChange={(aberto) => !aberto && setEditando(null)}>
        <DialogContent className="max-w-md">
          <form
            onSubmit={(e) => {
              e.preventDefault()
              void salvarNome()
            }}
            className="grid gap-4"
          >
            <DialogHeader>
              <DialogTitle>Renomear coleção</DialogTitle>
              <DialogDescription>Os criativos dentro dela não mudam.</DialogDescription>
            </DialogHeader>
            <Input
              autoFocus
              value={nomeEditado}
              onChange={(e) => setNomeEditado(e.target.value)}
              aria-label="Novo nome da coleção"
              maxLength={80}
            />
            <DialogFooter>
              <Button type="button" variant="ghost" onClick={() => setEditando(null)}>
                Cancelar
              </Button>
              <Button type="submit" loading={renomear.isPending} disabled={renomear.isPending || nomeEditado.trim() === ''}>
                {renomear.isPending ? 'Salvando…' : 'Salvar nome'}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={apagando !== null}
        onOpenChange={(aberto) => !aberto && setApagando(null)}
        title="Excluir esta coleção?"
        description={
          <>
            A coleção “{apagando?.name}” e as notas que você escreveu nela serão apagadas. Os criativos em si não são
            apagados.
          </>
        }
        confirmLabel="Excluir coleção"
        destructive
        pending={excluir.isPending}
        onConfirm={apagar}
      />
    </div>
  )
}
