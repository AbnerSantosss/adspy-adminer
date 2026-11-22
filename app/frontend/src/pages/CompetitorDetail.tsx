import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, PencilSimple, Plus, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { DailyChart } from '@/components/charts/SeriesChart'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
import { CompetitorDialog } from '@/components/competitors/CompetitorDialog'
import { CompactCreativeCard } from '@/components/creative/CompactCreativeCard'
import { PageHeader } from '@/components/layout/PageHeader'
import { CollectNowButton } from '@/components/pages/PageControls'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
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
  useAddCompetitorPage,
  useCompetitorDiff,
  useCompetitors,
  useCompetitorStats,
  useDeleteCompetitor,
  useRemoveCompetitorPage,
  useUpdateCompetitor,
} from '@/hooks/useCompetitors'
import { ApiError } from '@/lib/api'
import { formatDateTime, formatNumber, formatRelative } from '@/lib/format'
import { trackingLabel } from '@/lib/tracking'
import type { CompetitorPage, CreativeListItem, ScaledCreative } from '@/lib/types'
import { cn } from '@/lib/utils'
import { Stagger } from '@/lib/motion'

function mensagem(err: unknown, padrao: string) {
  return err instanceof ApiError ? err.detail : padrao
}

export default function CompetitorDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const lista = useCompetitors()
  const concorrente = lista.data?.items.find((c) => String(c.id) === id)
  const [dias, setDias] = useState<1 | 7>(7)
  const diff = useCompetitorDiff(id, dias)
  const stats = useCompetitorStats(id, 30)
  const atualizar = useUpdateCompetitor()
  const excluir = useDeleteCompetitor()
  const [editando, setEditando] = useState(false)
  const [excluindo, setExcluindo] = useState(false)

  const voltar = (
    <Button asChild variant="ghost" size="sm" className="mb-3">
      <Link to="/concorrentes">
        <ArrowLeft weight="duotone" />
        Voltar para os concorrentes
      </Link>
    </Button>
  )

  if (lista.isError) {
    return (
      <div>
        {voltar}
        <ErrorState
          message={lista.error instanceof Error ? lista.error.message : undefined}
          onRetry={() => lista.refetch()}
        />
      </div>
    )
  }
  if (lista.isPending) {
    return (
      <div>
        {voltar}
        <Skeleton className="mb-4 h-10 w-1/3" />
        <Skeleton className="h-40 w-full" />
      </div>
    )
  }
  if (!concorrente) {
    return (
      <div>
        {voltar}
        <ErrorState message="Não encontrei este concorrente. Ele pode ter sido excluído." />
      </div>
    )
  }

  const c = concorrente
  const paginas = c.pages ?? []
  const periodo = dias === 1 ? 'nas últimas 24 horas' : 'nos últimos 7 dias'

  return (
    <div>
      {voltar}
      <PageHeader
        title={c.name}
        description={c.notes || 'Sem observações.'}
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => setEditando(true)}>
              <PencilSimple weight="duotone" />
              Editar
            </Button>
            <Button variant="outline" size="sm" onClick={() => setExcluindo(true)}>
              <Trash weight="duotone" />
              Excluir
            </Button>
          </>
        }
      />

      <Stagger className="mb-6 grid grid-cols-3 gap-3 sm:max-w-lg" itemClassName="grid min-w-0">
        {[
          ['criativos ativos', c.active_creatives],
          ['novos em 7 dias', c.new_7d],
          ['pausados em 7 dias', c.paused_7d],
        ].map(([rotulo, valor]) => (
          <Card key={rotulo as string}>
            <CardContent className="p-3">
              <p className="text-xl font-semibold tabular-nums">{formatNumber(valor as number | null)}</p>
              <p className="text-xs text-muted-foreground">{rotulo}</p>
            </CardContent>
          </Card>
        ))}
      </Stagger>

      <PaginasDoConcorrente concorrenteId={c.id} paginas={paginas} />

      <section className="mt-6">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">O que mudou {periodo}</h2>
          <div className="inline-flex rounded-lg bg-muted p-1" role="group" aria-label="Período">
            {(
              [
                [1, '1 dia'],
                [7, '7 dias'],
              ] as const
            ).map(([valor, rotulo]) => (
              <button
                key={valor}
                type="button"
                aria-pressed={dias === valor}
                onClick={() => setDias(valor)}
                className={cn(
                  'rounded-md px-3 py-1 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                  dias === valor ? 'bg-background text-foreground shadow' : 'text-muted-foreground',
                )}
              >
                {rotulo}
              </button>
            ))}
          </div>
        </div>

        {paginas.length === 0 ? (
          <EmptyState
            title="Adicione uma página para começar"
            description="Sem páginas cadastradas não há o que comparar. Use o campo “Adicionar página” acima."
          />
        ) : diff.isError ? (
          <ErrorState
            message={diff.error instanceof Error ? diff.error.message : undefined}
            onRetry={() => diff.refetch()}
          />
        ) : diff.isPending ? (
          <div className="grid gap-[18px] lg:grid-cols-3">
            {Array.from({ length: 3 }, (_, i) => (
              <Skeleton key={i} className="h-48 w-full" />
            ))}
          </div>
        ) : (
          <>
            {diff.data.since ? (
              <p className="mb-3 text-xs text-muted-foreground">
                Comparando com {formatDateTime(diff.data.since)}.
              </p>
            ) : null}
            <Stagger className="grid gap-[18px] lg:grid-cols-3" itemClassName="grid min-w-0">
              <Coluna
                titulo="Novos"
                ajuda="Criativos que começaram a rodar no período."
                vazio="Nenhum criativo novo no período."
                itens={diff.data.new ?? []}
              />
              <Coluna
                titulo="Pausados"
                ajuda="Criativos que deixaram de rodar no período."
                vazio="Nenhum criativo foi pausado no período."
                itens={diff.data.paused ?? []}
              />
              <Coluna
                titulo="Escalados"
                ajuda="Criativos que ganharam mais variações no período."
                vazio="Nenhum criativo ganhou variações no período."
                itens={diff.data.scaled ?? []}
                fromTo
              />
            </Stagger>
          </>
        )}
      </section>

      <section className="mt-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Dia a dia (últimos 30 dias)</CardTitle>
          </CardHeader>
          <CardContent>
            {stats.isError ? (
              <ErrorState
                message={stats.error instanceof Error ? stats.error.message : undefined}
                onRetry={() => stats.refetch()}
              />
            ) : stats.isPending ? (
              <Skeleton className="h-64 w-full" />
            ) : (stats.data.series ?? []).length === 0 ? (
              <EmptyState
                title="Ainda não há histórico"
                description="O gráfico começa a aparecer depois da primeira coleta completa das páginas deste concorrente."
              />
            ) : (
              <>
                {(stats.data.series ?? []).length === 1 ? (
                  <p className="mb-2 text-sm text-muted-foreground">Ainda só há um dia coletado.</p>
                ) : null}
                <DailyChart data={stats.data.series} />
              </>
            )}
          </CardContent>
        </Card>
      </section>

      <Dialog open={excluindo} onOpenChange={setExcluindo}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Excluir concorrente?</DialogTitle>
            <DialogDescription>
              “{c.name}” sai da lista. As páginas e os criativos já coletados continuam salvos.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setExcluindo(false)}>
              Cancelar
            </Button>
            <Button
              variant="destructive"
              loading={excluir.isPending} disabled={excluir.isPending}
              onClick={async () => {
                try {
                  await excluir.mutateAsync(c.id)
                  toast.success(`“${c.name}” excluído.`)
                  navigate('/concorrentes')
                } catch (err) {
                  toast.error(mensagem(err, 'Não consegui excluir.'))
                }
              }}
            >
              {excluir.isPending ? 'Excluindo…' : 'Excluir'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <CompetitorDialog
        open={editando}
        onOpenChange={setEditando}
        title="Editar concorrente"
        confirmLabel="Salvar"
        initial={{ name: c.name, notes: c.notes ?? '' }}
        pending={atualizar.isPending}
        onSubmit={async (valores) => {
          try {
            await atualizar.mutateAsync({ id: c.id, patch: { name: valores.name, notes: valores.notes || null } })
            toast.success('Concorrente atualizado.')
            setEditando(false)
          } catch (err) {
            toast.error(mensagem(err, 'Não consegui salvar.'))
          }
        }}
      />
    </div>
  )
}

function Coluna({
  titulo,
  ajuda,
  vazio,
  itens,
  fromTo,
}: {
  titulo: string
  ajuda: string
  vazio: string
  itens: (CreativeListItem | ScaledCreative)[]
  fromTo?: boolean
}) {
  return (
    <div className="flex flex-col gap-2 rounded-lg border bg-muted/20 p-3">
      <div>
        <h3 className="text-sm font-semibold">
          {titulo} <span className="font-normal text-muted-foreground">({formatNumber(itens.length)})</span>
        </h3>
        <p className="text-xs text-muted-foreground">{ajuda}</p>
      </div>
      {itens.length === 0 ? (
        <p className="rounded-md border border-dashed px-3 py-6 text-center text-xs text-muted-foreground">{vazio}</p>
      ) : (
        <div className="grid max-h-[32rem] gap-2 overflow-y-auto pr-1">
          {itens.map((it) => {
            const esc = it as Partial<ScaledCreative>
            return (
              <CompactCreativeCard
                key={it.id}
                creative={it}
                fromTo={fromTo ? { from: esc.from_active_ads ?? null, to: esc.to_active_ads ?? null } : null}
              />
            )
          })}
        </div>
      )}
    </div>
  )
}

function PaginasDoConcorrente({ concorrenteId, paginas }: { concorrenteId: number; paginas: CompetitorPage[] }) {
  const [texto, setTexto] = useState('')
  const [erro, setErro] = useState<string | null>(null)
  const adicionar = useAddCompetitorPage()
  const remover = useRemoveCompetitorPage()
  const [paraRemover, setParaRemover] = useState<CompetitorPage | null>(null)

  async function enviar(e: React.FormEvent) {
    e.preventDefault()
    const valor = texto.trim()
    if (!valor) return
    setErro(null)
    try {
      await adicionar.mutateAsync({ id: concorrenteId, input: valor })
      toast.success('Página adicionada. A primeira coleta entra na fila.')
      setTexto('')
    } catch (err) {
      setErro(
        err instanceof ApiError && err.status === 422
          ? 'Não achei essa página. Cole o link da biblioteca de anúncios dela ou o número da página.'
          : mensagem(err, 'Não consegui adicionar a página.'),
      )
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Páginas do concorrente</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-4">
        <form onSubmit={enviar} className="grid gap-1.5">
          <label htmlFor="nova-pagina" className="text-sm font-medium">
            Adicionar página
          </label>
          <div className="flex flex-wrap gap-2">
            <Input
              id="nova-pagina"
              value={texto}
              onChange={(e) => setTexto(e.target.value)}
              placeholder="Número da página ou link"
              className="min-w-[16rem] flex-1"
              aria-describedby="ajuda-nova-pagina"
            />
            <Button type="submit" loading={adicionar.isPending} disabled={!texto.trim() || adicionar.isPending}>
              <Plus weight="duotone" />
              {adicionar.isPending ? 'Adicionando…' : 'Adicionar'}
            </Button>
          </div>
          <p id="ajuda-nova-pagina" className="text-xs text-muted-foreground">
            Você pode colar o número da página, o link da página no Facebook ou o link da biblioteca de anúncios
            dela. Se o link do Facebook não funcionar, use o da biblioteca de anúncios, que sempre tem o número.
          </p>
          {erro ? (
            <p role="alert" className="text-sm text-destructive">
              {erro}
            </p>
          ) : null}
        </form>

        {paginas.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nenhuma página adicionada ainda.</p>
        ) : (
          <ul className="divide-y rounded-lg border">
            {paginas.map((p) => (
              <li key={p.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-3 py-2.5">
                <div className="min-w-0 flex-1">
                  <Link to={`/paginas/${p.id}`} className="font-medium hover:underline">
                    {p.name}
                  </Link>
                  <p className="text-xs text-muted-foreground">
                    {trackingLabel(p.tracking)} · {formatNumber(p.active_creatives)} criativos ativos · última coleta
                    completa:{' '}
                    {p.last_complete_collect_at ? (
                      <span title={formatDateTime(p.last_complete_collect_at)}>
                        {formatRelative(p.last_complete_collect_at)}
                      </span>
                    ) : (
                      'ainda não houve'
                    )}
                  </p>
                </div>
                <div className="flex items-center gap-1">
                  <CollectNowButton pageId={p.id} pageName={p.name} />
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={`Remover ${p.name}`}
                    title="Remover do concorrente"
                    onClick={() => setParaRemover(p)}
                  >
                    <Trash weight="duotone" />
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </CardContent>

      <Dialog open={paraRemover !== null} onOpenChange={(v) => !v && setParaRemover(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Remover página?</DialogTitle>
            <DialogDescription>
              {paraRemover ? `“${paraRemover.name}” deixa de fazer parte deste concorrente. ` : ''}
              Os criativos já coletados continuam salvos.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setParaRemover(null)}>
              Cancelar
            </Button>
            <Button
              variant="destructive"
              loading={remover.isPending} disabled={remover.isPending}
              onClick={async () => {
                if (!paraRemover) return
                try {
                  await remover.mutateAsync({ id: concorrenteId, pageId: paraRemover.id })
                  toast.success('Página removida.')
                  setParaRemover(null)
                } catch (err) {
                  toast.error(mensagem(err, 'Não consegui remover a página.'))
                }
              }}
            >
              {remover.isPending ? 'Removendo…' : 'Remover'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  )
}

