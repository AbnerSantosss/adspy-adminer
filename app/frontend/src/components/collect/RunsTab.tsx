import { useState } from 'react'
import { ClockCounterClockwise } from '@phosphor-icons/react'
import { CountryTag, CountryTags } from '@/components/common/CountryTag'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Pagination } from '@/components/common/Pagination'
import { Skeleton } from '@/components/common/Skeleton'
import { Badge } from '@/components/ui/badge'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useRunMarkets, useRuns } from '@/hooks/useRuns'
import { Shimmer, SwapText } from '@/lib/motion'
import {
  formatDateTime,
  formatDuration,
  formatNumber,
  formatRelative,
  runKindLabel,
  runStatusLabel,
  SEM_DADO,
} from '@/lib/format'
import type { CollectRun, MarketUsage } from '@/lib/types'
import { cn } from '@/lib/utils'

const PAGE_SIZE = 30

function variantDaSituacao(status: string) {
  switch (status) {
    case 'ok':
      return 'success' as const
    case 'partial':
      return 'warning' as const
    case 'blocked':
    case 'error':
      return 'danger' as const
    default:
      return 'secondary' as const
  }
}

function alvo(r: CollectRun): string {
  return r.keyword_term || r.page_name || runKindLabel(r.kind)
}

function Numero({ valor }: { valor: number | null }) {
  return valor === null || valor === undefined ? (
    <span className="text-xs text-muted-foreground">{SEM_DADO}</span>
  ) : (
    <>{formatNumber(valor)}</>
  )
}

function CartaoDeMercado({ m }: { m: MarketUsage }) {
  const pct = m.budget > 0 ? Math.min(100, Math.round((m.used / m.budget) * 100)) : 0
  return (
    <li className={cn('grid gap-1.5 rounded-lg border bg-card p-3 text-sm', m.stale && 'border-aviso/50')}>
      <div className="flex items-baseline justify-between gap-2">
        <span className="font-semibold">{m.label}</span>
        <CountryTags codes={m.countries} />
      </div>
      <p className="tabular-nums">
        <strong>{formatNumber(m.used)}</strong> de {formatNumber(m.budget)} anúncios hoje
      </p>
      <div
        role="progressbar"
        aria-label={`Uso do limite de hoje em ${m.label}`}
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        className="h-1.5 w-full overflow-hidden rounded-full bg-muted"
      >
        <div className="h-full rounded-full bg-primary" style={{ width: `${pct}%` }} />
      </div>
      <p className="text-xs text-muted-foreground">
        {m.active_keywords === 0
          ? 'Nenhuma palavra-chave ligada'
          : `${formatNumber(m.active_keywords)} ${m.active_keywords === 1 ? 'palavra-chave ligada' : 'palavras-chave ligadas'}`}
        {' · '}
        {formatNumber(m.ads_7d)} anúncios lidos em 7 dias
      </p>
      {m.stale ? (
        <p className="text-xs font-medium text-aviso">
          Tem palavra-chave ligada, mas nada foi lido em 7 dias.
        </p>
      ) : null}
    </li>
  )
}

/** Quanto do limite diário cada grupo de mercado já usou (plano v3, A-03). */
function UsoPorMercado() {
  const { data } = useRunMarkets()
  if (!data || data.items.length === 0) return null
  return (
    <section aria-label="Uso por mercado" className="mb-5 grid gap-2">
      <div>
        <h2 className="text-sm font-semibold">Uso por mercado</h2>
        <p className="text-xs text-muted-foreground">
          O limite de {formatNumber(data.daily_budget)} anúncios por dia é dividido entre os mercados que têm
          palavra-chave ligada. Cada mercado tem a sua parte garantida.
        </p>
      </div>
      <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {data.items.map((m) => (
          <CartaoDeMercado key={m.group} m={m} />
        ))}
      </ul>
    </section>
  )
}

export function RunsTab() {
  return (
    <>
      <UsoPorMercado />
      <ListaDeExecucoes />
    </>
  )
}

function ListaDeExecucoes() {
  const [pagina, setPagina] = useState(1)
  const { data, isPending, isError, error, refetch } = useRuns(pagina, PAGE_SIZE)

  if (isError) return <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />

  if (isPending) {
    return (
      <div className="grid gap-2">
        {Array.from({ length: 6 }, (_, i) => (
          <Skeleton key={i} className="h-11 w-full" />
        ))}
      </div>
    )
  }

  if (data.items.length === 0) {
    return (
      <EmptyState
        icon={ClockCounterClockwise}
        title="Nenhuma execução ainda"
        description="Quando uma coleta rodar, ela aparece aqui. Na aba Palavras-chave, use “Rodar agora” para começar."
      />
    )
  }

  return (
    <div className="grid min-w-0 grid-cols-1 gap-3">
      <p className="text-xs text-muted-foreground">Esta lista se atualiza sozinha a cada 10 segundos.</p>
      <div className="rounded-lg border">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>Quando</TableHead>
              <TableHead>Alvo</TableHead>
              <TableHead>País</TableHead>
              <TableHead>Situação</TableHead>
              <TableHead className="text-right">Vistos</TableHead>
              <TableHead className="text-right">Novos</TableHead>
              <TableHead className="text-right">Qualificados</TableHead>
              <TableHead className="text-right">Duração</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((r) => (
              <TableRow key={r.id}>
                <TableCell className="whitespace-nowrap" title={formatDateTime(r.started_at)}>
                  {formatRelative(r.started_at)}
                </TableCell>
                <TableCell>
                  <span className="font-medium">{alvo(r)}</span>
                  <span className="ml-2 text-xs text-muted-foreground">{runKindLabel(r.kind)}</span>
                </TableCell>
                <TableCell>{r.country ? <CountryTag code={r.country} /> : '—'}</TableCell>
                <TableCell>
                  {/* Coleta rodando: varredura no selo (só com trabalho real) e a situação troca quando termina. */}
                  <Badge
                    variant={variantDaSituacao(r.status)}
                    title={r.error ?? undefined}
                    className={cn(r.status === 'running' && 'relative overflow-hidden')}
                  >
                    <Shimmer active={r.status === 'running'} />
                    <SwapText value={r.status}>{runStatusLabel(r.status)}</SwapText>
                  </Badge>
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  <Numero valor={r.ads_seen} />
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  <Numero valor={r.ads_new} />
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  <Numero valor={r.ads_qualified} />
                </TableCell>
                <TableCell className="whitespace-nowrap text-right tabular-nums">
                  {r.finished_at ? formatDuration(r.started_at, r.finished_at) : r.status === 'running' ? 'em andamento' : '—'}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <Pagination page={data.page ?? pagina} pageSize={data.page_size ?? PAGE_SIZE} total={data.total} onChange={setPagina} />
    </div>
  )
}
