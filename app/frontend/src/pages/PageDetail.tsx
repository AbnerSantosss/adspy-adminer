import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, ArrowSquareOut, CardsThree } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { DailyChart } from '@/components/charts/SeriesChart'
import { CountryTag } from '@/components/common/CountryTag'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
import { PageHeader } from '@/components/layout/PageHeader'
import { CollectNowButton, TrackingSelect } from '@/components/pages/PageControls'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { usePage, useUpdatePage } from '@/hooks/usePages'
import { useAdvertiserSheet } from '@/lib/advertiserSheet'
import { ApiError } from '@/lib/api'
import {
  formatDateTime,
  formatDuration,
  formatNumber,
  formatRelative,
  runStatusLabel,
  SEM_DADO,
} from '@/lib/format'
import { INTERVAL_OPTIONS, TRACKING_HELP } from '@/lib/tracking'
import type { CollectRun } from '@/lib/types'
import { Reveal, Stagger } from '@/lib/motion'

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

function Dado({ rotulo, children }: { rotulo: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{rotulo}</dt>
      <dd className="text-sm font-medium">{children}</dd>
    </div>
  )
}

export default function PageDetail() {
  const { id } = useParams()
  const { data, isPending, isError, error, refetch } = usePage(id)
  const atualizar = useUpdatePage()
  const abrirAnunciante = useAdvertiserSheet()

  const voltar = (
    <Button asChild variant="ghost" size="sm" className="mb-3">
      <Link to="/coleta?aba=paginas">
        <ArrowLeft weight="duotone" />
        Voltar para as páginas
      </Link>
    </Button>
  )

  if (isError) {
    const naoAchou = error instanceof ApiError && error.status === 404
    return (
      <div>
        {voltar}
        <ErrorState
          message={naoAchou ? 'Não encontrei esta página anunciante.' : error.message}
          onRetry={naoAchou ? undefined : () => refetch()}
        />
      </div>
    )
  }
  if (isPending) {
    return (
      <div>
        {voltar}
        <Skeleton className="mb-4 h-10 w-1/3" />
        <Skeleton className="mb-4 h-32 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    )
  }

  const p = data
  const daily = p.daily ?? []
  const runs: CollectRun[] = p.runs ?? []
  const intervalo = p.collect_interval_h ?? ''
  const intervaloFora = p.collect_interval_h !== null && !INTERVAL_OPTIONS.some((o) => o.value === p.collect_interval_h)

  return (
    <div>
      {voltar}
      <PageHeader
        title={p.name}
        description={
          <>
            Página {p.page_id}
            {p.home_country ? ' · ' : null}
            {p.home_country ? <CountryTag code={p.home_country} withName /> : null}
          </>
        }
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => abrirAnunciante({ id: p.id, name: p.name })}>
              <CardsThree weight="duotone" />
              Ver os anúncios deste anunciante
            </Button>
            {p.profile_uri ? (
              <Button asChild variant="ghost" size="sm">
                <a href={p.profile_uri} target="_blank" rel="noreferrer">
                  <ArrowSquareOut weight="duotone" />
                  Abrir no Facebook
                </a>
              </Button>
            ) : null}
          </>
        }
      />

      <Stagger className="grid gap-4 lg:grid-cols-2" itemClassName="grid min-w-0">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Dados da página</CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3">
              <Dado rotulo="Criativos ativos">{formatNumber(p.active_creatives)}</Dado>
              <Dado rotulo="Criativos qualificados">{formatNumber(p.qualified_creatives)}</Dado>
              <Dado rotulo="Criativos no total">{formatNumber(p.total_creatives)}</Dado>
              <Dado rotulo="Curtidas">{p.like_count !== null ? formatNumber(p.like_count) : SEM_DADO}</Dado>
              <Dado rotulo="Primeira vez vista">{p.first_seen_at ? formatDateTime(p.first_seen_at) : SEM_DADO}</Dado>
              <Dado rotulo="Categorias">
                {p.categories && p.categories.length > 0 ? p.categories.join(', ') : SEM_DADO}
              </Dado>
            </dl>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Acompanhamento</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4">
            <div className="grid gap-1.5">
              <span className="text-sm font-medium">Como acompanhar esta página</span>
              <TrackingSelect pageId={p.id} value={p.tracking} pageName={p.name} className="w-full sm:w-72" />
              <p className="text-xs text-muted-foreground">{TRACKING_HELP[p.tracking]}</p>
            </div>

            {p.tracking !== 'none' ? (
              <div className="grid gap-1.5">
                <label htmlFor="intervalo" className="text-sm font-medium">
                  Intervalo entre coletas
                </label>
                <Select
                  id="intervalo"
                  className="w-full sm:w-72"
                  value={intervalo}
                  disabled={atualizar.isPending}
                  onChange={async (e) => {
                    try {
                      await atualizar.mutateAsync({ id: p.id, patch: { collect_interval_h: Number(e.target.value) } })
                      toast.success('Intervalo atualizado.')
                    } catch (err) {
                      toast.error(err instanceof ApiError ? err.detail : 'Não consegui mudar o intervalo.')
                    }
                  }}
                >
                  {p.collect_interval_h === null ? <option value="">Padrão do sistema</option> : null}
                  {intervaloFora ? <option value={p.collect_interval_h ?? ''}>A cada {p.collect_interval_h} horas</option> : null}
                  {INTERVAL_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>
                      {o.label}
                    </option>
                  ))}
                </Select>
              </div>
            ) : null}

            <dl className="grid grid-cols-2 gap-4">
              <Dado rotulo="Última coleta completa">
                {p.last_complete_collect_at ? (
                  <span title={formatDateTime(p.last_complete_collect_at)}>{formatRelative(p.last_complete_collect_at)}</span>
                ) : (
                  'ainda não houve'
                )}
              </Dado>
              <Dado rotulo="Próxima coleta">
                {p.tracking === 'none' ? (
                  'não agendada'
                ) : p.next_collect_at ? (
                  <span title={formatDateTime(p.next_collect_at)}>{formatRelative(p.next_collect_at)}</span>
                ) : (
                  SEM_DADO
                )}
              </Dado>
            </dl>

            <div>
              <CollectNowButton pageId={p.id} pageName={p.name} variant="default" size="default" />
            </div>
          </CardContent>
        </Card>
      </Stagger>

      <Reveal as="section" className="mt-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Dia a dia</CardTitle>
          </CardHeader>
          <CardContent>
            {daily.length === 0 ? (
              <EmptyState
                title="Ainda não há histórico"
                description="O gráfico começa a aparecer depois da primeira coleta completa desta página."
              />
            ) : (
              <>
                {daily.length === 1 ? (
                  <p className="mb-2 text-sm text-muted-foreground">Ainda só há um dia coletado.</p>
                ) : null}
                <DailyChart data={daily} />
              </>
            )}
          </CardContent>
        </Card>
      </Reveal>

      <Reveal as="section" className="mt-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Últimas execuções</CardTitle>
          </CardHeader>
          <CardContent>
            {runs.length === 0 ? (
              <p className="text-sm text-muted-foreground">Nenhuma coleta rodou para esta página ainda.</p>
            ) : (
              <div className="rounded-lg border">
                <Table>
                  <TableHeader>
                    <TableRow className="hover:bg-transparent">
                      <TableHead>Quando</TableHead>
                      <TableHead>Situação</TableHead>
                      <TableHead>Completa</TableHead>
                      <TableHead className="text-right">Vistos</TableHead>
                      <TableHead className="text-right">Novos</TableHead>
                      <TableHead className="text-right">Duração</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {runs.map((r) => (
                      <TableRow key={r.id}>
                        <TableCell className="whitespace-nowrap" title={formatDateTime(r.started_at)}>
                          {formatRelative(r.started_at)}
                        </TableCell>
                        <TableCell>
                          <Badge variant={variantDaSituacao(r.status)} title={r.error ?? undefined}>
                            {runStatusLabel(r.status)}
                          </Badge>
                        </TableCell>
                        <TableCell>{r.complete === null || r.complete === undefined ? '—' : r.complete ? 'Sim' : 'Não'}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatNumber(r.ads_seen)}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatNumber(r.ads_new)}</TableCell>
                        <TableCell className="whitespace-nowrap text-right tabular-nums">
                          {r.finished_at
                            ? formatDuration(r.started_at, r.finished_at)
                            : r.status === 'running'
                              ? 'em andamento'
                              : '—'}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </CardContent>
        </Card>
      </Reveal>
    </div>
  )
}
