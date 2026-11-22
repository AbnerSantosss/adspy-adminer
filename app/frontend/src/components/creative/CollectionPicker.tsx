import { useEffect, useState } from 'react'
import { FolderPlus, Plus } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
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
  useAddToCollection,
  useCollections,
  useCreateCollection,
  useRemoveFromCollection,
} from '@/hooks/useCollections'
import { ApiError } from '@/lib/api'
import { formatNumber } from '@/lib/format'
import { CheckPop } from '@/lib/motion'
import { SkeletonList } from '@/components/common/Skeleton'

/** Quanto tempo o check de "adicionado" fica ao lado da coleção. */
const RECIBO_MS = 1600

interface CollectionPickerProps {
  open: boolean
  onOpenChange: (aberto: boolean) => void
  /** Criativos que vão para a coleção escolhida. */
  creativeIds: number[]
  /**
   * 'toggle': dossiê de um criativo. Cada coleção é uma caixa de marcar; marcar adiciona, desmarcar remove.
   * 'add': cartão ou ação em lote. Escolher uma coleção adiciona todos e fecha.
   */
  mode: 'toggle' | 'add'
  /** Coleções que já têm o criativo (só no modo 'toggle'). */
  currentIds?: number[]
}

function mensagem(err: unknown) {
  return err instanceof ApiError ? err.detail : 'Não consegui salvar a mudança. Tente de novo.'
}

export function CollectionPicker({ open, onOpenChange, creativeIds, mode, currentIds = [] }: CollectionPickerProps) {
  const colecoes = useCollections()
  const criar = useCreateCollection()
  const adicionar = useAddToCollection()
  const remover = useRemoveFromCollection()
  const [nome, setNome] = useState('')
  // Coleção que acabou de receber o criativo (modo 'toggle'): mostra um check curto como recibo.
  const [recibo, setRecibo] = useState<number | null>(null)
  useEffect(() => {
    if (recibo === null) return
    const id = window.setTimeout(() => setRecibo(null), RECIBO_MS)
    return () => window.clearTimeout(id)
  }, [recibo])

  const lista = colecoes.data?.items ?? []
  const ocupado = criar.isPending || adicionar.isPending || remover.isPending
  const plural = creativeIds.length === 1 ? 'o criativo' : `os ${formatNumber(creativeIds.length)} criativos`

  async function alternar(id: number, nomeDaColecao: string, marcada: boolean) {
    try {
      if (marcada) {
        await remover.mutateAsync({ id, creativeId: creativeIds[0] })
        setRecibo((r) => (r === id ? null : r))
        toast.success(`Tirado de “${nomeDaColecao}”.`)
      } else {
        await adicionar.mutateAsync({ id, creativeIds })
        setRecibo(id)
        toast.success(`Adicionado a “${nomeDaColecao}”.`)
      }
    } catch (err) {
      toast.error(mensagem(err))
    }
  }

  async function adicionarEm(id: number, nomeDaColecao: string) {
    try {
      const r = await adicionar.mutateAsync({ id, creativeIds })
      const novos = r?.added ?? creativeIds.length
      toast.success(
        novos === 0
          ? `Já estava tudo em “${nomeDaColecao}”.`
          : `${novos === 1 ? '1 criativo adicionado' : `${formatNumber(novos)} criativos adicionados`} a “${nomeDaColecao}”.`,
      )
      onOpenChange(false)
    } catch (err) {
      toast.error(mensagem(err))
    }
  }

  async function criarNova() {
    const limpo = nome.trim()
    if (!limpo) return
    try {
      const nova = await criar.mutateAsync({ name: limpo })
      await adicionar.mutateAsync({ id: nova.id, creativeIds })
      toast.success(`Coleção “${limpo}” criada com ${plural}.`)
      setNome('')
      setRecibo(nova.id)
      if (mode === 'add') onOpenChange(false)
    } catch (err) {
      toast.error(mensagem(err))
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle>Adicionar à coleção</DialogTitle>
          <DialogDescription>
            {mode === 'toggle'
              ? 'Marque as coleções onde este criativo deve ficar. A mudança vale na hora.'
              : `Escolha a coleção que vai receber ${plural}.`}
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-3">
          {colecoes.isPending ? (
            <SkeletonList count={4} leading label="Carregando as coleções…" />
          ) : colecoes.isError ? (
            <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm">
              Não consegui carregar as suas coleções. {colecoes.error.message}
            </p>
          ) : lista.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Você ainda não tem nenhuma coleção. Crie a primeira logo abaixo.
            </p>
          ) : (
            <ul className="grid max-h-64 gap-1 overflow-y-auto">
              {lista.map((c) => {
                const marcada = currentIds.includes(c.id)
                return (
                  <li key={c.id}>
                    {mode === 'toggle' ? (
                      <label className="flex cursor-pointer items-center gap-3 rounded-md px-2 py-2 text-sm hover:bg-accent">
                        <Checkbox
                          checked={marcada}
                          disabled={ocupado}
                          onChange={() => alternar(c.id, c.name, marcada)}
                        />
                        <span className="min-w-0 flex-1 truncate font-medium">{c.name}</span>
                        <CheckPop show={recibo === c.id} size={14} label="Adicionado" />
                        <span className="shrink-0 text-xs text-muted-foreground">
                          {formatNumber(c.count)} {c.count === 1 ? 'criativo' : 'criativos'}
                        </span>
                      </label>
                    ) : (
                      <button
                        type="button"
                        disabled={ocupado}
                        onClick={() => adicionarEm(c.id, c.name)}
                        className="flex w-full items-center gap-3 rounded-md px-2 py-2 text-left text-sm hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
                      >
                        <FolderPlus weight="duotone" className="size-4 shrink-0 text-muted-foreground" />
                        <span className="min-w-0 flex-1 truncate font-medium">{c.name}</span>
                        <span className="shrink-0 text-xs text-muted-foreground">
                          {formatNumber(c.count)} {c.count === 1 ? 'criativo' : 'criativos'}
                        </span>
                      </button>
                    )}
                  </li>
                )
              })}
            </ul>
          )}

          <form
            className="flex gap-2 border-t pt-3"
            onSubmit={(e) => {
              e.preventDefault()
              void criarNova()
            }}
          >
            <Input
              value={nome}
              onChange={(e) => setNome(e.target.value)}
              placeholder="Nome de uma coleção nova"
              aria-label="Nome da nova coleção"
              maxLength={80}
            />
            <Button type="submit" variant="outline" loading={criar.isPending} disabled={ocupado || nome.trim() === ''}>
              <Plus weight="duotone" />
              Criar
            </Button>
          </form>
        </div>

        <DialogFooter>
          <Button variant={mode === 'toggle' ? 'default' : 'ghost'} onClick={() => onOpenChange(false)}>
            {mode === 'toggle' ? 'Pronto' : 'Cancelar'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
