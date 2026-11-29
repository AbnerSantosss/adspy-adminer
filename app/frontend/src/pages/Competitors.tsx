import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Eye, Plus } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { CompetitorDialog } from '@/components/competitors/CompetitorDialog'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
import { PageHeader } from '@/components/layout/PageHeader'
import { Secao } from '@/components/layout/Secao'
import { Button } from '@/components/ui/button'
import { useCompetitors, useCreateCompetitor } from '@/hooks/useCompetitors'
import { ApiError } from '@/lib/api'
import { formatNumber } from '@/lib/format'
import type { Competitor } from '@/lib/types'
import { SkeletonSwap, Stagger } from '@/lib/motion'

function Numero({ rotulo, valor }: { rotulo: string; valor: number | null }) {
  return (
    <div>
      <p className="text-lg font-semibold tabular-nums">{formatNumber(valor)}</p>
      <p className="text-xs text-muted-foreground">{rotulo}</p>
    </div>
  )
}

function CartaoConcorrente({ c }: { c: Competitor }) {
  const paginas = c.pages ?? []
  return (
    <Link
      to={`/concorrentes/${c.id}`}
      className="flex flex-col gap-3 rounded-lg border bg-card p-4 shadow-sm transition-colors hover:border-primary/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <div className="min-w-0">
        <h3 className="truncate text-base font-semibold">{c.name}</h3>
        <p className="truncate text-xs text-muted-foreground">
          {paginas.length === 0
            ? 'Nenhuma página cadastrada'
            : `${paginas.length} ${paginas.length === 1 ? 'página' : 'páginas'}: ${paginas.map((p) => p.name).join(', ')}`}
        </p>
      </div>
      <div className="grid grid-cols-3 gap-2">
        <Numero rotulo="criativos ativos" valor={c.active_creatives} />
        <Numero rotulo="novos em 7 dias" valor={c.new_7d} />
        <Numero rotulo="pausados em 7 dias" valor={c.paused_7d} />
      </div>
      {c.notes ? <p className="line-clamp-2 text-xs text-muted-foreground">{c.notes}</p> : null}
    </Link>
  )
}

export default function Competitors() {
  const { data, isPending, isError, error, refetch } = useCompetitors()
  const criar = useCreateCompetitor()
  const navigate = useNavigate()
  const [aberto, setAberto] = useState(false)

  async function salvar(valores: { name: string; notes: string }) {
    try {
      const novo = await criar.mutateAsync({ name: valores.name, notes: valores.notes || null })
      toast.success(`Concorrente “${valores.name}” criado. Agora adicione as páginas dele.`)
      setAberto(false)
      if (novo?.id !== undefined) navigate(`/concorrentes/${novo.id}`)
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui criar o concorrente.')
    }
  }

  const botaoNovo = (
    <Button onClick={() => setAberto(true)}>
      <Plus weight="duotone" />
      Novo concorrente
    </Button>
  )

  return (
    <div>
      <PageHeader
        title="Concorrentes"
        description="Acompanhe de perto quem anuncia no seu nicho: o que lançou, pausou ou escalou."
        actions={botaoNovo}
      />

      <Secao
        tom="faixa"
        titulo="Quem você acompanha"
        descricao="Abra um concorrente para ver o que ele lançou, pausou ou escalou."
        icone={<Eye size={18} />}
        contagem={
          data && (data.items ?? []).length > 0
            ? `${formatNumber(data.items.length)} ${data.items.length === 1 ? 'concorrente' : 'concorrentes'}`
            : undefined
        }
      >
      <SkeletonSwap
        loading={isPending}
        skeleton={
          <div className="card-grid-largo">
            {Array.from({ length: 3 }, (_, i) => (
              <Skeleton key={i} className="h-36 w-full" />
            ))}
          </div>
        }
      >
        {() =>
          isError ? (
            <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
          ) : !data ? null : (data.items ?? []).length === 0 ? (
            <EmptyState
              icon={Eye}
              title="Nenhum concorrente cadastrado"
              description="Cadastre um concorrente e adicione as páginas dele. O sistema passa a coletar tudo o que elas anunciam e mostra o que mudou a cada dia."
              action={botaoNovo}
            />
          ) : (
            <Stagger className="card-grid-largo" itemClassName="grid min-w-0">
              {data.items.map((c) => (
                <CartaoConcorrente key={c.id} c={c} />
              ))}
            </Stagger>
          )
        }
      </SkeletonSwap>
      </Secao>

      <CompetitorDialog
        open={aberto}
        onOpenChange={setAberto}
        title="Novo concorrente"
        confirmLabel="Criar concorrente"
        pending={criar.isPending}
        onSubmit={salvar}
      />
    </div>
  )
}
