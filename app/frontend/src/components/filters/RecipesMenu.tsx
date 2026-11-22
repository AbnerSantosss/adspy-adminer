import { useState, type FormEvent } from 'react'
import { BookBookmark, FloppyDisk, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { Skeleton } from '@/components/common/Skeleton'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { useCreateSavedFilter, useDeleteSavedFilter, useSavedFilters } from '@/hooks/useSavedFilters'
import { ApiError } from '@/lib/api'
import { activeFilterCount, DEFAULT_FILTERS, type CreativeFilters } from '@/lib/filters'
import { filtrosParaReceita, receitaParaFiltros } from '@/lib/recipes'
import type { SavedFilter } from '@/lib/types'

interface RecipesMenuProps {
  filters: CreativeFilters
  /** Aplica os filtros de uma receita (volta para a página 1). */
  onApply: (filtros: CreativeFilters) => void
}

/** Botão "Receitas": filtros guardados com nome. Abre uma janela para aplicar, salvar a busca atual ou apagar. */
export function RecipesMenu({ filters, onApply }: RecipesMenuProps) {
  const [aberto, setAberto] = useState(false)
  const [nome, setNome] = useState('')
  const [apagando, setApagando] = useState<SavedFilter | null>(null)
  const { data, isPending, isError } = useSavedFilters('creatives')
  const criar = useCreateSavedFilter()
  const apagar = useDeleteSavedFilter()
  const temFiltro = activeFilterCount(filters) > 0 || filters.sort !== DEFAULT_FILTERS.sort
  const nomeLimpo = nome.trim()

  async function salvar(e: FormEvent) {
    e.preventDefault()
    if (!nomeLimpo) return
    try {
      await criar.mutateAsync({ name: nomeLimpo, scope: 'creatives', params: filtrosParaReceita(filters) })
      toast.success(`Receita “${nomeLimpo}” salva.`)
      setNome('')
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        toast.error('Já existe uma receita com esse nome. Escolha outro nome.')
      } else {
        toast.error(err instanceof ApiError ? err.detail : 'Não consegui salvar a receita. Tente de novo.')
      }
    }
  }

  async function confirmarApagar() {
    if (!apagando) return
    try {
      await apagar.mutateAsync(apagando.id)
      toast.success('Receita apagada.')
      setApagando(null)
    } catch (err) {
      toast.error(
        err instanceof ApiError && err.status === 409
          ? 'As receitas prontas não podem ser apagadas.'
          : err instanceof ApiError
            ? err.detail
            : 'Não consegui apagar a receita. Tente de novo.',
      )
      setApagando(null)
    }
  }

  return (
    <>
      <Dialog open={aberto} onOpenChange={setAberto}>
        <DialogTrigger asChild>
          <Button variant="outline" size="sm">
            <BookBookmark weight="duotone" />
            Receitas
          </Button>
        </DialogTrigger>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Receitas de filtro</DialogTitle>
            <DialogDescription>
              Uma receita guarda uma combinação de filtros com um nome, para você usar de novo com um clique.
            </DialogDescription>
          </DialogHeader>

          <div className="grid gap-2">
            {isPending ? (
              <Skeleton className="h-24" />
            ) : isError ? (
              <p className="text-sm text-muted-foreground">Não consegui carregar as receitas agora.</p>
            ) : data.length === 0 ? (
              <p className="rounded-md border border-dashed px-3 py-6 text-center text-sm text-muted-foreground">
                Você ainda não tem receitas. Escolha os filtros que quiser e salve abaixo.
              </p>
            ) : (
              <ul className="grid max-h-72 grid-cols-[minmax(0,1fr)] gap-1.5 overflow-y-auto pr-1">
                {data.map((r) => (
                  <li key={r.id} className="flex items-center gap-2 rounded-md border px-3 py-2">
                    <div className="flex min-w-0 flex-1 items-center gap-2">
                      <span className="truncate text-sm font-medium">{r.name}</span>
                      {r.builtin ? <Badge variant="secondary">pronta</Badge> : null}
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        onApply(receitaParaFiltros(r.params, filters.sort))
                        setAberto(false)
                      }}
                    >
                      Aplicar
                    </Button>
                    {r.builtin ? null : (
                      <Button
                        size="icon"
                        variant="ghost"
                        aria-label={`Apagar a receita ${r.name}`}
                        onClick={() => setApagando(r)}
                      >
                        <Trash weight="duotone" />
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <form onSubmit={salvar} className="grid gap-2 border-t pt-4">
            <label htmlFor="receita-nome" className="text-sm font-medium">
              Salvar como receita
            </label>
            <p className="text-xs text-muted-foreground">
              {temFiltro
                ? 'Vale para os filtros que estão aplicados agora.'
                : 'Nenhum filtro aplicado agora. Escolha alguns na tela antes de salvar.'}
            </p>
            <div className="flex gap-2">
              <Input
                id="receita-nome"
                value={nome}
                onChange={(e) => setNome(e.target.value)}
                maxLength={80}
                placeholder="Ex.: Vídeos longos nos EUA"
              />
              <Button type="submit" loading={criar.isPending} disabled={!nomeLimpo || !temFiltro || criar.isPending}>
                <FloppyDisk weight="duotone" />
                Salvar
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={apagando !== null}
        onOpenChange={(v) => (v ? null : setApagando(null))}
        title="Apagar esta receita?"
        description={`A receita “${apagando?.name ?? ''}” será apagada. Os criativos não são afetados.`}
        confirmLabel="Apagar receita"
        destructive
        pending={apagar.isPending}
        onConfirm={confirmarApagar}
      />
    </>
  )
}
