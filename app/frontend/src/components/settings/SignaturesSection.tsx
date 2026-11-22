import { useMemo, useState, type FormEvent } from 'react'
import { PencilSimple, Plus, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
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
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useDeleteSignature, useSaveSignature, useSignatures } from '@/hooks/useSignatures'
import { ApiError } from '@/lib/api'
import { CATEGORIAS_CONHECIDAS, nomeDaCategoria, nomeDoOndeProcurar, ONDE_PROCURAR_CONHECIDOS } from '@/lib/ops'
import type { Signature } from '@/lib/types'

const VAZIA = { name: '', category: '', pattern: '', match_in: 'html', active: true }

/** "Assinaturas": os trechos de código que o sistema procura na página de venda para reconhecer checkout, plataforma e pixel. */
export function SignaturesSection() {
  const { data, isPending, isError, error, refetch } = useSignatures()
  const salvar = useSaveSignature()
  const apagar = useDeleteSignature()
  const [categoria, setCategoria] = useState('')
  const [editando, setEditando] = useState<Signature | 'nova' | null>(null)
  const [apagando, setApagando] = useState<Signature | null>(null)

  const categorias = useMemo(() => {
    const vindas = data?.categories?.length ? data.categories : CATEGORIAS_CONHECIDAS
    return Array.from(new Set([...vindas, ...(data?.items.map((s) => s.category) ?? [])]))
  }, [data])
  const nomeCategoria = (c: string) => data?.category_labels?.[c] ?? nomeDaCategoria(c)
  const ondes = data?.match_in_options?.length ? data.match_in_options : ONDE_PROCURAR_CONHECIDOS
  const itens = (data?.items ?? []).filter((s) => !categoria || s.category === categoria)

  async function alternar(s: Signature, ativa: boolean) {
    try {
      await salvar.mutateAsync({ id: s.id, dados: { active: ativa } })
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui mudar a assinatura.')
    }
  }

  async function confirmarApagar() {
    if (!apagando) return
    try {
      await apagar.mutateAsync(apagando.id)
      toast.success('Assinatura apagada.')
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui apagar a assinatura.')
    } finally {
      setApagando(null)
    }
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <CardTitle className="text-base">Assinaturas</CardTitle>
            <CardDescription>
              Trechos que o sistema procura no código ou no endereço da página de venda para descobrir qual checkout,
              plataforma ou pixel o anunciante usa. Desligue uma assinatura para o sistema parar de usá-la.
            </CardDescription>
          </div>
          <Button size="sm" onClick={() => setEditando('nova')}>
            <Plus weight="duotone" />
            Nova assinatura
          </Button>
        </div>
      </CardHeader>
      <CardContent className="grid gap-3">
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          Categoria
          <Select aria-label="Filtrar por categoria" value={categoria} onChange={(e) => setCategoria(e.target.value)}>
            <option value="">Todas</option>
            {categorias.map((c) => (
              <option key={c} value={c}>
                {nomeCategoria(c)}
              </option>
            ))}
          </Select>
        </label>

        {isError ? (
          <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
        ) : isPending ? (
          <Skeleton className="h-40" />
        ) : itens.length === 0 ? (
          <p className="rounded-md border border-dashed px-3 py-6 text-center text-sm text-muted-foreground">
            {categoria ? 'Nenhuma assinatura nesta categoria.' : 'Nenhuma assinatura cadastrada ainda.'}
          </p>
        ) : (
          <div className="max-h-[28rem] overflow-auto rounded-md border">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Nome</TableHead>
                  <TableHead>Categoria</TableHead>
                  <TableHead>Trecho procurado</TableHead>
                  <TableHead>Onde procurar</TableHead>
                  <TableHead>Ligada</TableHead>
                  <TableHead className="text-right">Ações</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {itens.map((s) => (
                  <TableRow key={s.id}>
                    <TableCell className="font-medium">{s.name}</TableCell>
                    <TableCell>{nomeCategoria(s.category)}</TableCell>
                    <TableCell>
                      <code className="break-all rounded bg-muted px-1 text-xs">{s.pattern}</code>
                    </TableCell>
                    <TableCell>{nomeDoOndeProcurar(s.match_in)}</TableCell>
                    <TableCell>
                      <Switch
                        checked={s.active}
                        onCheckedChange={(v) => void alternar(s, v)}
                        aria-label={`${s.active ? 'Desligar' : 'Ligar'} a assinatura ${s.name}`}
                      />
                    </TableCell>
                    <TableCell className="whitespace-nowrap text-right">
                      <Button
                        size="icon"
                        variant="ghost"
                        aria-label={`Editar a assinatura ${s.name}`}
                        onClick={() => setEditando(s)}
                      >
                        <PencilSimple weight="duotone" />
                      </Button>
                      <Button
                        size="icon"
                        variant="ghost"
                        aria-label={`Apagar a assinatura ${s.name}`}
                        onClick={() => setApagando(s)}
                      >
                        <Trash weight="duotone" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </CardContent>

      {editando !== null ? (
        <FormularioDaAssinatura
          key={editando === 'nova' ? 'nova' : editando.id}
          inicial={editando === 'nova' ? { ...VAZIA, category: categoria || categorias[0] || '' } : editando}
          id={editando === 'nova' ? undefined : editando.id}
          categorias={categorias}
          ondes={ondes}
          nomeCategoria={nomeCategoria}
          onClose={() => setEditando(null)}
        />
      ) : null}

      <ConfirmDialog
        open={apagando !== null}
        onOpenChange={(v) => (v ? null : setApagando(null))}
        title="Apagar esta assinatura?"
        description={`O sistema deixa de procurar “${apagando?.pattern ?? ''}” (${apagando?.name ?? ''}). Se for só para parar um pouco, é melhor desligar.`}
        confirmLabel="Apagar assinatura"
        destructive
        pending={apagar.isPending}
        onConfirm={confirmarApagar}
      />
    </Card>
  )
}

function FormularioDaAssinatura({
  inicial,
  id,
  categorias,
  ondes,
  nomeCategoria,
  onClose,
}: {
  inicial: Omit<Signature, 'id'>
  id?: number
  categorias: string[]
  ondes: string[]
  nomeCategoria: (c: string) => string
  onClose: () => void
}) {
  const salvar = useSaveSignature()
  const [nome, setNome] = useState(inicial.name)
  const [categoria, setCategoria] = useState(inicial.category)
  const [trecho, setTrecho] = useState(inicial.pattern)
  const [onde, setOnde] = useState(inicial.match_in)
  const [ativa, setAtiva] = useState(inicial.active)
  const [erro, setErro] = useState<string | null>(null)
  const pronto = nome.trim() !== '' && trecho.trim() !== '' && categoria !== ''

  async function enviar(e: FormEvent) {
    e.preventDefault()
    setErro(null)
    try {
      await salvar.mutateAsync({
        id,
        dados: { name: nome.trim(), category: categoria, pattern: trecho.trim(), match_in: onde, active: ativa },
      })
      toast.success(id === undefined ? 'Assinatura criada.' : 'Assinatura salva.')
      onClose()
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.detail
          : 'Não consegui salvar a assinatura. Tente de novo.'
      setErro(msg)
      toast.error(msg)
    }
  }

  return (
    <Dialog open onOpenChange={(v) => (v ? null : onClose())}>
      <DialogContent className="max-w-lg">
        <form onSubmit={enviar} className="grid gap-4">
          <DialogHeader>
            <DialogTitle>{id === undefined ? 'Nova assinatura' : 'Editar assinatura'}</DialogTitle>
            <DialogDescription>
              O sistema procura este trecho de texto, igual ao que você digitar (sem diferenciar maiúsculas de
              minúsculas), no código ou no endereço da página.
            </DialogDescription>
          </DialogHeader>

          <div className="grid gap-1.5">
            <label htmlFor="assinatura-nome" className="text-sm font-medium">
              Nome
            </label>
            <Input id="assinatura-nome" value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Ex.: Hotmart" />
          </div>
          <div className="grid gap-1.5">
            <label htmlFor="assinatura-categoria" className="text-sm font-medium">
              Categoria
            </label>
            <Select id="assinatura-categoria" value={categoria} onChange={(e) => setCategoria(e.target.value)} className="w-full">
              {categorias.map((c) => (
                <option key={c} value={c}>
                  {nomeCategoria(c)}
                </option>
              ))}
            </Select>
          </div>
          <div className="grid gap-1.5">
            <label htmlFor="assinatura-trecho" className="text-sm font-medium">
              Trecho a procurar
            </label>
            <Input
              id="assinatura-trecho"
              value={trecho}
              onChange={(e) => setTrecho(e.target.value)}
              placeholder="Ex.: pay.hotmart.com"
              className="font-mono text-xs"
            />
          </div>
          <div className="grid gap-1.5">
            <label htmlFor="assinatura-onde" className="text-sm font-medium">
              Onde procurar
            </label>
            <Select id="assinatura-onde" value={onde} onChange={(e) => setOnde(e.target.value)} className="w-full">
              {ondes.map((o) => (
                <option key={o} value={o}>
                  {nomeDoOndeProcurar(o)}
                </option>
              ))}
            </Select>
          </div>
          <div className="flex items-center justify-between gap-4">
            <label htmlFor="assinatura-ativa" className="text-sm font-medium">
              Ligada
            </label>
            <Switch id="assinatura-ativa" checked={ativa} onCheckedChange={setAtiva} />
          </div>
          {erro ? (
            <p role="alert" className="text-sm text-destructive">
              {erro}
            </p>
          ) : null}

          <DialogFooter>
            <Button type="button" variant="ghost" onClick={onClose}>
              Cancelar
            </Button>
            <Button type="submit" loading={salvar.isPending} disabled={!pronto || salvar.isPending}>
              {salvar.isPending ? 'Salvando…' : 'Salvar'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
