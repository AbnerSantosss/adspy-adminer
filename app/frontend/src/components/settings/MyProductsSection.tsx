import { useState } from 'react'
import { Package, PencilSimple, Plus, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { MyProductFields } from '@/components/myproducts/MyProductFields'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  useCreateMyProduct,
  useDeleteMyProduct,
  useMyProducts,
  useUpdateMyProduct,
} from '@/hooks/useMyProducts'
import { ApiError } from '@/lib/api'
import { erroDoLinkDaFoto, limparProduto, PRODUTO_VAZIO, produtoParaFormulario } from '@/lib/myProducts'
import type { MyProduct, MyProductInput } from '@/lib/types'
import { SkeletonList } from '@/components/common/Skeleton'

function mensagem(err: unknown) {
  return err instanceof ApiError ? err.detail : 'Não consegui salvar a mudança. Tente de novo.'
}

/** "Meus produtos": os produtos do usuário, usados para escrever roteiros. */
export function MyProductsSection() {
  const { data, isPending, isError, error, refetch } = useMyProducts()
  const criar = useCreateMyProduct()
  const atualizar = useUpdateMyProduct()
  const excluir = useDeleteMyProduct()

  // `editando`: null = diálogo fechado; 'novo' = cadastrando; produto = editando.
  const [editando, setEditando] = useState<MyProduct | 'novo' | null>(null)
  const [form, setForm] = useState<MyProductInput>(PRODUTO_VAZIO)
  const [apagando, setApagando] = useState<MyProduct | null>(null)

  const lista = data ?? []
  const limpo = limparProduto(form)
  const salvando = criar.isPending || atualizar.isPending
  const linkInvalido = erroDoLinkDaFoto(limpo.image_url) !== null

  function abrirNovo() {
    setForm(PRODUTO_VAZIO)
    setEditando('novo')
  }

  function abrirEdicao(p: MyProduct) {
    setForm(produtoParaFormulario(p))
    setEditando(p)
  }

  async function salvar() {
    if (!limpo.name || linkInvalido) return
    try {
      if (editando === 'novo') {
        await criar.mutateAsync(limpo)
        toast.success(`Produto “${limpo.name}” cadastrado.`)
      } else if (editando) {
        await atualizar.mutateAsync({ id: editando.id, patch: limpo })
        toast.success(`Produto “${limpo.name}” atualizado.`)
      }
      setEditando(null)
    } catch (err) {
      toast.error(mensagem(err))
    }
  }

  async function apagar() {
    if (!apagando) return
    try {
      await excluir.mutateAsync(apagando.id)
      toast.success(`Produto “${apagando.name}” excluído.`)
      setApagando(null)
    } catch (err) {
      toast.error(mensagem(err))
    }
  }

  return (
    <Card>
      <CardHeader className="flex-row flex-wrap items-start justify-between gap-3 space-y-0">
        <div className="space-y-1.5">
          <CardTitle className="text-base">Meus produtos</CardTitle>
          <CardDescription>
            Os produtos que você vende. A IA usa estes dados para adaptar um anúncio de sucesso ao seu produto.
          </CardDescription>
        </div>
        <Button size="sm" onClick={abrirNovo}>
          <Plus weight="duotone" />
          Novo produto
        </Button>
      </CardHeader>
      <CardContent>
        {isError ? (
          <ErrorState message={error.message} onRetry={() => refetch()} />
        ) : isPending ? (
          <SkeletonList count={3} twoLines trailing className="gap-0 divide-y rounded-lg border" label="Carregando os produtos…" />
        ) : lista.length === 0 ? (
          <EmptyState
            icon={Package}
            title="Nenhum produto cadastrado"
            description="Cadastre o que você vende (nome, público, promessa, preço, prova e como ele é). Na hora de modelar um criativo, é só escolher o produto."
            action={
              <Button onClick={abrirNovo}>
                <Plus weight="duotone" />
                Cadastrar o primeiro produto
              </Button>
            }
          />
        ) : (
          <ul className="divide-y rounded-lg border">
            {lista.map((p) => (
              <li key={p.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-3 py-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{p.name}</p>
                  <p className="truncate text-xs text-muted-foreground">
                    {[p.audience, p.promise, p.price].filter(Boolean).join(' · ') || 'Sem mais detalhes'}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button variant="outline" size="sm" onClick={() => abrirEdicao(p)}>
                    <PencilSimple weight="duotone" />
                    Editar
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => setApagando(p)}>
                    <Trash weight="duotone" />
                    Excluir
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </CardContent>

      <Dialog open={editando !== null} onOpenChange={(aberto) => !aberto && setEditando(null)}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>{editando === 'novo' ? 'Novo produto' : 'Editar produto'}</DialogTitle>
            <DialogDescription>Só o nome é obrigatório, mas quanto mais detalhes, melhor o roteiro.</DialogDescription>
          </DialogHeader>
          <MyProductFields value={form} onChange={setForm} idPrefix="cfg-produto" />
          <DialogFooter>
            <Button variant="ghost" onClick={() => setEditando(null)}>
              Cancelar
            </Button>
            <Button onClick={salvar} loading={salvando} disabled={salvando || !limpo.name || linkInvalido}>
              {salvando ? 'Salvando…' : 'Salvar produto'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={apagando !== null}
        onOpenChange={(aberto) => !aberto && setApagando(null)}
        title="Excluir este produto?"
        description={
          <>
            “{apagando?.name}” será apagado da lista. Os roteiros que já foram escritos para ele continuam guardados.
          </>
        }
        confirmLabel="Excluir produto"
        destructive
        pending={excluir.isPending}
        onConfirm={apagar}
      />
    </Card>
  )
}
