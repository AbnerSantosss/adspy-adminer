import { useState } from 'react'
import { ArrowClockwise, Database, Play, Warning } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { CopyButton } from '@/components/common/CopyButton'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useHealth } from '@/hooks/useHealth'
import { useFailedJobs, useRetryFailedJobs, useRetryJob } from '@/hooks/useJobs'
import { useBackupNow, useResumeCollect, useRetryLandings } from '@/hooks/useOps'
import { ApiError } from '@/lib/api'
import { formatDateTime, formatPercent, formatRelative, formatUsd, runStatusLabel } from '@/lib/format'
import { interpretarSaude, type CorSaude } from '@/lib/health'
import { formatBytes, formatGb, nomeDaFila, nomeDaTarefa } from '@/lib/ops'
import { GrowBar, Shimmer, SwapText } from '@/lib/motion'
import { cn } from '@/lib/utils'

const COR_PONTO: Record<CorSaude, string> = {
  verde: 'bg-success',
  amarelo: 'bg-aviso',
  vermelho: 'bg-perigo',
  cinza: 'bg-muted-foreground',
}

function erroDe(err: unknown, padrao: string): string {
  return err instanceof ApiError ? err.detail : padrao
}

/** Aba "Saúde" da Coleta: estado geral, avisos, pausa, orçamento, fila de tarefas, disco e backup. */
export function HealthTab() {
  const { data: health, isPending, isError, error, refetch } = useHealth()
  const falhas = useFailedJobs()
  const repetir = useRetryJob()
  const repetirTodas = useRetryFailedJobs()
  const liberar = useResumeCollect()
  const backup = useBackupNow()
  const reler = useRetryLandings()
  const [repetindoId, setRepetindoId] = useState<number | null>(null)

  if (isError) {
    return <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
  }
  if (isPending) {
    return (
      <div className="grid gap-4 pt-2 md:grid-cols-2">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-40" />
        ))}
      </div>
    )
  }

  const geral = interpretarSaude(health, false)
  const pausa = health.collect_paused_until ? new Date(health.collect_paused_until) : null
  const emPausa = pausa !== null && !Number.isNaN(pausa.getTime()) && pausa > new Date()
  const avisos = health.alerts ?? []
  const taxa = health.error_rate_7d
  const orcamento = health.budget
  const pctOrcamento =
    orcamento && orcamento.limit > 0 ? Math.min(100, Math.round((orcamento.used / orcamento.limit) * 100)) : null
  const disco = health.disk
  const limiteDisco = disco?.limit_gb ?? null
  const pctDisco =
    disco?.media_gb != null && limiteDisco && limiteDisco > 0
      ? Math.min(100, Math.round((disco.media_gb / limiteDisco) * 100))
      : null
  const pendentes = health.pending_jobs ?? {}
  const falhasPorFila = health.failed_jobs ?? {}
  const filas = Array.from(new Set([...Object.keys(pendentes), ...Object.keys(falhasPorFila)])).sort()
  const totalFalhas = Object.values(falhasPorFila).reduce((s, n) => s + n, 0)
  const ia = health.ai

  async function tentarDeNovo(id: number) {
    setRepetindoId(id)
    try {
      await repetir.mutateAsync(id)
      toast.success('A tarefa voltou para a fila.')
    } catch (err) {
      toast.error(erroDe(err, 'Não consegui colocar a tarefa de novo na fila.'))
    } finally {
      setRepetindoId(null)
    }
  }

  async function tentarTodas() {
    try {
      const r = await repetirTodas.mutateAsync(undefined)
      toast.success(
        r.retried === 1 ? '1 tarefa voltou para a fila.' : `${r.retried} tarefas voltaram para a fila.`,
      )
    } catch (err) {
      toast.error(erroDe(err, 'Não consegui repetir as tarefas.'))
    }
  }

  async function liberarColeta() {
    try {
      await liberar.mutateAsync()
      toast.success('Coleta liberada. Ela volta a rodar no próximo horário.')
    } catch (err) {
      toast.error(erroDe(err, 'Não consegui liberar a coleta.'))
    }
  }

  async function relerPaginas() {
    try {
      const r = await reler.mutateAsync()
      toast.success(
        r.queued === 0
          ? 'Nenhuma página de venda com erro para reler.'
          : r.queued === 1
            ? '1 página de venda voltou para a fila de leitura.'
            : `${r.queued} páginas de venda voltaram para a fila de leitura.`,
      )
    } catch (err) {
      toast.error(erroDe(err, 'Não consegui pedir a releitura das páginas.'))
    }
  }

  async function fazerBackup() {
    try {
      const r = await backup.mutateAsync()
      toast.success(`Backup feito (${formatBytes(r.size_bytes)}).`, { description: r.path })
    } catch (err) {
      toast.error(erroDe(err, 'Não consegui fazer o backup.'))
    }
  }

  return (
    <div className="grid gap-4 pt-2 lg:grid-cols-2">
      <Card className="lg:col-span-2">
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <span className={cn('size-3 rounded-full', COR_PONTO[geral.cor])} aria-hidden="true" />
            Situação geral: {geral.texto}
          </CardTitle>
          <CardDescription>Esta tela se atualiza sozinha a cada 30 segundos.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-2">
          {avisos.length === 0 ? (
            <p className="text-sm text-muted-foreground">Nenhum aviso agora. Está tudo certo.</p>
          ) : (
            <ul className="grid gap-2">
              {avisos.map((a) => (
                <li
                  key={a.code}
                  className={cn(
                    'flex items-start gap-2 rounded-md border px-3 py-2 text-sm',
                    a.level === 'erro'
                      ? 'border-perigo/40 bg-perigo/5'
                      : 'border-aviso/40 bg-aviso/5',
                  )}
                >
                  <Warning
                    weight="duotone"
                    className={cn('mt-0.5 size-4 shrink-0', a.level === 'erro' ? 'text-perigo' : 'text-aviso')}
                    aria-hidden="true"
                  />
                  <span>{a.message}</span>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Coleta</CardTitle>
          <CardDescription>Como foram as últimas execuções.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 text-sm">
          <Linha rotulo="Última coleta">
            {health.last_collect_at
              ? `${formatRelative(health.last_collect_at)} (${runStatusLabel(health.last_collect_status)})`
              : '—'}
          </Linha>
          <Linha rotulo="Execuções com erro nos últimos 7 dias">
            {taxa == null ? '—' : `${formatPercent(taxa * 100)} de ${health.runs_7d ?? 0}`}
          </Linha>
          <Linha rotulo="Falhas seguidas">{health.failing_streak ?? 0}</Linha>
          {emPausa && pausa ? (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-perigo/40 bg-perigo/5 px-3 py-2">
              <span>
                Coleta pausada até <strong>{formatDateTime(pausa)}</strong>.
              </span>
              <Button size="sm" variant="outline" onClick={liberarColeta} loading={liberar.isPending} disabled={liberar.isPending}>
                <Play weight="duotone" />
                Liberar agora
              </Button>
            </div>
          ) : (
            <Linha rotulo="Pausa">Sem pausa.</Linha>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Limite diário de anúncios</CardTitle>
          <CardDescription>Quantos anúncios o sistema já olhou hoje.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-2 text-sm">
          {orcamento ? (
            <>
              <p>
                <strong className="tabular-nums">{orcamento.used}</strong> de{' '}
                <span className="tabular-nums">{orcamento.limit}</span> anúncios
              </p>
              <Barra pct={pctOrcamento} rotulo="Uso do limite diário" />
              <p className="text-xs text-muted-foreground">
                Horário da coleta: {orcamento.window || '—'}
              </p>
            </>
          ) : (
            <p className="text-muted-foreground">—</p>
          )}
        </CardContent>
      </Card>

      <Card className="lg:col-span-2">
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Páginas de venda</CardTitle>
          <CardDescription>As páginas para onde os anúncios levam. O sistema abre cada uma para ler preço e checkout.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center justify-between gap-3 text-sm">
          {health.failed_landings === undefined ? (
            <p className="text-muted-foreground">Sem dado sobre as páginas de venda.</p>
          ) : health.failed_landings === 0 ? (
            <p>Nenhuma página de venda com erro de leitura.</p>
          ) : (
            <p>
              <strong className="tabular-nums">{health.failed_landings}</strong>{' '}
              {health.failed_landings === 1 ? 'página não pôde ser lida' : 'páginas não puderam ser lidas'}. Pode ser
              bloqueio do site ou falha passageira.
            </p>
          )}
          <Button
            variant="outline"
            size="sm"
            onClick={relerPaginas}
            loading={reler.isPending} disabled={reler.isPending || !health.failed_landings}
          >
            <ArrowClockwise weight="duotone" />
            {reler.isPending ? 'Pedindo…' : 'Reler páginas com erro'}
          </Button>
        </CardContent>
      </Card>

      <Card className="lg:col-span-2">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <CardTitle className="text-base">Tarefas na fila</CardTitle>
              <CardDescription>O que está esperando e o que falhou nas últimas 24 horas.</CardDescription>
            </div>
            {totalFalhas > 0 ? (
              <Button size="sm" variant="outline" onClick={tentarTodas} loading={repetirTodas.isPending} disabled={repetirTodas.isPending}>
                <ArrowClockwise weight="duotone" />
                Repetir todas
              </Button>
            ) : null}
          </div>
        </CardHeader>
        <CardContent className="grid gap-4">
          {filas.length === 0 ? (
            <p className="text-sm text-muted-foreground">Nenhuma tarefa esperando nem com falha.</p>
          ) : (
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {filas.map((f) => (
                // Fila com tarefa esperando: varredura no cartão (trabalho real); os números trocam a cada consulta.
                <div key={f} className="relative overflow-hidden rounded-md border px-3 py-2 text-sm">
                  <Shimmer active={(pendentes[f] ?? 0) > 0} />
                  <p className="font-medium">{nomeDaFila(f)}</p>
                  <p className="text-xs text-muted-foreground">
                    <SwapText value={pendentes[f] ?? 0} className="tabular-nums" /> esperando ·{' '}
                    <span className={cn((falhasPorFila[f] ?? 0) > 0 && 'font-semibold text-destructive')}>
                      <SwapText value={falhasPorFila[f] ?? 0} className="tabular-nums" /> com falha
                    </span>
                  </p>
                </div>
              ))}
            </div>
          )}

          {falhas.isPending ? (
            <Skeleton className="h-24" />
          ) : falhas.isError ? (
            <p className="text-sm text-muted-foreground">Não consegui carregar a lista de tarefas com falha.</p>
          ) : falhas.data.items.length === 0 ? null : (
            <div className="overflow-x-auto rounded-md border">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Tarefa</TableHead>
                    <TableHead>Fila</TableHead>
                    <TableHead>Tentativas</TableHead>
                    <TableHead>Erro</TableHead>
                    <TableHead>Quando</TableHead>
                    <TableHead className="text-right">Ação</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {falhas.data.items.map((j) => (
                    <TableRow key={j.id}>
                      <TableCell className="font-medium">{nomeDaTarefa(j.kind)}</TableCell>
                      <TableCell>{nomeDaFila(j.queue)}</TableCell>
                      <TableCell className="tabular-nums">
                        {j.attempts}/{j.max_attempts}
                      </TableCell>
                      <TableCell className="max-w-xs">
                        <span className="line-clamp-2 break-words text-xs text-muted-foreground" title={j.last_error ?? ''}>
                          {j.last_error || '—'}
                        </span>
                      </TableCell>
                      <TableCell className="whitespace-nowrap text-xs">{formatRelative(j.finished_at)}</TableCell>
                      <TableCell className="text-right">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void tentarDeNovo(j.id)}
                          disabled={repetindoId === j.id}
                        >
                          <ArrowClockwise weight="duotone" />
                          Tentar de novo
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Espaço em disco</CardTitle>
          <CardDescription>Quanto o sistema ocupa no seu computador.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 text-sm">
          <Linha rotulo="Vídeos baixados">{formatGb(disco?.media_gb ?? health.disk_usage_gb)}</Linha>
          {pctDisco !== null ? <Barra pct={pctDisco} rotulo="Uso do espaço reservado para vídeos" /> : null}
          <Linha rotulo="Limite para vídeos">{formatGb(limiteDisco)}</Linha>
          <Linha rotulo="Fichas exportadas">{formatGb(disco?.export_gb)}</Linha>
          <Linha rotulo="Backups">{formatGb(disco?.backups_gb)}</Linha>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Backup</CardTitle>
          <CardDescription>Uma cópia de segurança do banco de dados.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 text-sm">
          <Linha rotulo="Último backup">
            {health.backup?.last_at ? `${formatRelative(health.backup.last_at)} (${formatDateTime(health.backup.last_at)})` : 'nenhum ainda'}
          </Linha>
          <Linha rotulo="Cópias guardadas">{health.backup?.count ?? '—'}</Linha>
          {health.backup?.dir ? (
            <div className="flex flex-wrap items-center gap-2">
              <span className="min-w-0 break-all text-xs text-muted-foreground">{health.backup.dir}</span>
              <CopyButton text={health.backup.dir} label="Copiar caminho" />
            </div>
          ) : null}
          <div>
            <Button size="sm" onClick={fazerBackup} loading={backup.isPending} disabled={backup.isPending}>
              <Database weight="duotone" />
              {backup.isPending ? 'Fazendo backup…' : 'Fazer backup agora'}
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card className="lg:col-span-2">
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Gasto com IA neste mês</CardTitle>
          <CardDescription>A IA só é usada quando você pede.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-2 text-sm">
          {ia ? (
            <>
              <p className="flex flex-wrap items-center gap-2">
                <strong>{formatUsd(ia.spent_month_usd)}</strong> de {formatUsd(ia.cap_usd)}
                {ia.cap_reached ? <Badge variant="danger">teto atingido</Badge> : null}
              </p>
              <Barra
                pct={ia.cap_usd > 0 ? Math.min(100, Math.round((ia.spent_month_usd / ia.cap_usd) * 100)) : null}
                rotulo="Uso do teto mensal de IA"
              />
            </>
          ) : (
            <p className="text-muted-foreground">—</p>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

function Linha({ rotulo, children }: { rotulo: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5">
      <span className="text-muted-foreground">{rotulo}</span>
      <span className="font-medium">{children}</span>
    </div>
  )
}

function Barra({ pct, rotulo }: { pct: number | null; rotulo: string }) {
  if (pct === null) return null
  const cor = pct >= 90 ? 'bg-perigo' : pct >= 70 ? 'bg-aviso' : 'bg-success'
  return (
    <div
      role="progressbar"
      aria-label={rotulo}
      aria-valuenow={pct}
      aria-valuemin={0}
      aria-valuemax={100}
      className="h-2 w-full overflow-hidden rounded-full bg-muted"
    >
      <GrowBar className={cn('rounded-full', cor)} value={pct / 100} />
    </div>
  )
}
