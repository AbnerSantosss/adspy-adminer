import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { MagnifyingGlass, Stack } from '@phosphor-icons/react'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Pagination } from '@/components/common/Pagination'
import { Skeleton } from '@/components/common/Skeleton'
import { CollectNowButton, TrackingSelect } from '@/components/pages/PageControls'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { usePages } from '@/hooks/usePages'
import { formatDateTime, formatNumber, formatRelative, SEM_DADO } from '@/lib/format'
import { TRACKING_OPTIONS } from '@/lib/tracking'
import type { Tracking } from '@/lib/types'

const PAGE_SIZE = 30

export function PagesTab() {
  const [tracking, setTracking] = useState<Tracking | ''>('')
  const [busca, setBusca] = useState('')
  const [q, setQ] = useState('')
  const [pagina, setPagina] = useState(1)

  // Espera o usuário parar de digitar antes de consultar.
  useEffect(() => {
    const t = window.setTimeout(() => {
      setQ(busca.trim())
      setPagina(1)
    }, 350)
    return () => window.clearTimeout(t)
  }, [busca])

  const { data, isPending, isError, error, refetch } = usePages({ tracking, q, page: pagina, pageSize: PAGE_SIZE })
  const filtrando = tracking !== '' || q !== ''

  return (
    <div className="grid min-w-0 grid-cols-1 gap-3">
      <div className="filter-row flex flex-wrap items-center gap-2">
        <div className="relative min-w-0 flex-1 basis-56 sm:max-w-sm">
          <MagnifyingGlass weight="duotone" className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Buscar por nome ou número da página"
            aria-label="Buscar página"
            className="pl-8"
          />
        </div>
        <Select
          aria-label="Filtrar por acompanhamento"
          value={tracking}
          onChange={(e) => {
            setTracking(e.target.value as Tracking | '')
            setPagina(1)
          }}
        >
          <option value="">Todos os acompanhamentos</option>
          {TRACKING_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
      </div>

      {isError ? (
        <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
      ) : isPending ? (
        <div className="grid gap-2">
          {Array.from({ length: 6 }, (_, i) => (
            <Skeleton key={i} className="h-11 w-full" />
          ))}
        </div>
      ) : (data.items ?? []).length === 0 ? (
        <EmptyState
          icon={Stack}
          title={filtrando ? 'Nenhuma página com esse filtro' : 'Nenhuma página ainda'}
          description={
            filtrando
              ? 'Tire o filtro ou mude a busca para ver mais páginas.'
              : 'As páginas aparecem aqui conforme as palavras-chave as encontram ou você as adiciona a um concorrente.'
          }
        />
      ) : (
        <>
          <div className="rounded-lg border">
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>Página</TableHead>
                  <TableHead>Acompanhamento</TableHead>
                  <TableHead className="text-right">Criativos ativos</TableHead>
                  <TableHead className="text-right">Qualificados</TableHead>
                  <TableHead>Última coleta completa</TableHead>
                  <TableHead>Próxima coleta</TableHead>
                  <TableHead>
                    <span className="sr-only">Ações</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.items.map((p) => (
                  <TableRow key={p.id}>
                    <TableCell>
                      <Link to={`/paginas/${p.id}`} className="font-medium hover:underline">
                        {p.name}
                      </Link>
                      <p className="text-xs text-muted-foreground">{p.page_id}</p>
                    </TableCell>
                    <TableCell>
                      <TrackingSelect pageId={p.id} value={p.tracking} pageName={p.name} className="w-48" />
                    </TableCell>
                    <TableCell className="text-right tabular-nums">{formatNumber(p.active_creatives)}</TableCell>
                    <TableCell className="text-right tabular-nums">{formatNumber(p.qualified_creatives)}</TableCell>
                    <TableCell className="whitespace-nowrap">
                      {p.last_complete_collect_at ? (
                        <span title={formatDateTime(p.last_complete_collect_at)}>
                          {formatRelative(p.last_complete_collect_at)}
                        </span>
                      ) : (
                        <span className="text-xs text-muted-foreground">ainda não houve</span>
                      )}
                    </TableCell>
                    <TableCell className="whitespace-nowrap">
                      {p.tracking === 'none' ? (
                        <span className="text-xs text-muted-foreground">não agendada</span>
                      ) : p.next_collect_at ? (
                        <span title={formatDateTime(p.next_collect_at)}>{formatRelative(p.next_collect_at)}</span>
                      ) : (
                        <span className="text-xs text-muted-foreground">{SEM_DADO}</span>
                      )}
                    </TableCell>
                    <TableCell className="text-right">
                      <CollectNowButton pageId={p.id} pageName={p.name} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          <Pagination page={data.page ?? pagina} pageSize={data.page_size ?? PAGE_SIZE} total={data.total} onChange={setPagina} />
        </>
      )}
    </div>
  )
}
