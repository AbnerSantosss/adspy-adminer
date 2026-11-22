import { useState } from 'react'
import { MagnifyingGlass, Plus, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { JobButton } from '@/components/common/JobButton'
import { Skeleton } from '@/components/common/Skeleton'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Switch } from '@/components/ui/switch'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useDeleteKeyword, useKeywords, useRunKeyword, useUpdateKeyword } from '@/hooks/useKeywords'
import { CountryTag } from '@/components/common/CountryTag'
import { ApiError } from '@/lib/api'
import { formatDateTime, formatNumber, formatRelative, SEM_DADO } from '@/lib/format'
import { AnimatePresence, PresenceItem } from '@/lib/motion'
import type { Keyword } from '@/lib/types'
import { cn } from '@/lib/utils'
import { NewKeywordsDialog } from './NewKeywordsDialog'
import { rendimentoPercentual } from '@/lib/yield'
import { YieldBar } from './YieldBar'

function mensagemDeErro(err: unknown, padrao: string) {
  return err instanceof ApiError ? err.detail : padrao
}

export function KeywordsTab() {
  const { data, isPending, isError, error, refetch } = useKeywords()
  const atualizar = useUpdateKeyword()
  const excluir = useDeleteKeyword()
  const rodar = useRunKeyword()
  const [novoAberto, setNovoAberto] = useState(false)
  const [paraExcluir, setParaExcluir] = useState<Keyword | null>(null)

  async function alternarAtivo(k: Keyword, ativo: boolean) {
    try {
      await atualizar.mutateAsync({ id: k.id, patch: { active: ativo } })
      toast.success(ativo ? `“${k.term}” ligada.` : `“${k.term}” desligada.`)
    } catch (err) {
      toast.error(mensagemDeErro(err, 'Não consegui mudar a palavra-chave.'))
    }
  }

  async function rodarAgora(k: Keyword) {
    try {
      await rodar.mutateAsync(k.id)
      toast.success(`Coleta de “${k.term}” colocada na fila. Acompanhe na aba Execuções.`)
    } catch (err) {
      toast.error(mensagemDeErro(err, 'Não consegui iniciar a coleta.'))
    }
  }

  async function confirmarExclusao() {
    if (!paraExcluir) return
    try {
      await excluir.mutateAsync(paraExcluir.id)
      toast.success(`“${paraExcluir.term}” excluída.`)
      setParaExcluir(null)
    } catch (err) {
      toast.error(mensagemDeErro(err, 'Não consegui excluir.'))
    }
  }

  return (
    <div className="grid min-w-0 grid-cols-1 gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">
          O sistema busca anúncios por estes termos. O rendimento mostra quantos dos anúncios vistos servem de verdade.
        </p>
        <Button onClick={() => setNovoAberto(true)}>
          <Plus weight="bold" />
          Nova palavra-chave
        </Button>
      </div>

      {isError ? (
        <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
      ) : isPending ? (
        <div className="grid gap-2">
          {Array.from({ length: 5 }, (_, i) => (
            <Skeleton key={i} className="h-11 w-full" />
          ))}
        </div>
      ) : data.length === 0 ? (
        <EmptyState
          icon={MagnifyingGlass}
          title="Nenhuma palavra-chave cadastrada"
          description="Cadastre os termos que seus clientes pesquisam (por exemplo, “escova alisadora”). Pode colar vários de uma vez, um por linha."
          action={
            <Button onClick={() => setNovoAberto(true)}>
              <Plus weight="duotone" />
              Cadastrar palavras-chave
            </Button>
          }
        />
      ) : (
        <div className="rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Termo</TableHead>
                <TableHead>País</TableHead>
                <TableHead>Nicho</TableHead>
                <TableHead>Ativa</TableHead>
                <TableHead>Intervalo</TableHead>
                <TableHead>Última execução</TableHead>
                <TableHead className="text-right">Vistos</TableHead>
                <TableHead className="text-right">Qualificados</TableHead>
                <TableHead>Rendimento</TableHead>
                <TableHead className="text-right">Ações</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {/* Palavra excluída sai com opacidade + escala 0,98 (160 ms); as linhas de baixo sobem sem FLIP.
                  A linha usa as mesmas classes do `TableRow`, que não aceita ser um elemento animado. */}
              <AnimatePresence initial={false}>
                {data.map((k) => (
                  <PresenceItem
                    as="tr"
                    key={k.id}
                    className={cn('border-b transition-colors hover:bg-muted/50', !k.active && 'opacity-60')}
                  >
                    <TableCell className="font-medium">{k.term}</TableCell>
                    <TableCell>
                      <CountryTag code={k.country} />
                    </TableCell>
                    <TableCell className="text-muted-foreground">{k.niche || '—'}</TableCell>
                    <TableCell>
                      <Switch
                        checked={k.active}
                        onCheckedChange={(v) => alternarAtivo(k, v)}
                        aria-label={k.active ? `Desligar “${k.term}”` : `Ligar “${k.term}”`}
                      />
                    </TableCell>
                    <TableCell className="whitespace-nowrap text-muted-foreground">
                      {k.interval_h ? `a cada ${k.interval_h} h` : '—'}
                    </TableCell>
                    <TableCell className="whitespace-nowrap">
                      {k.last_run_at ? (
                        <span title={formatDateTime(k.last_run_at)}>{formatRelative(k.last_run_at)}</span>
                      ) : (
                        <span className="text-muted-foreground">nunca rodou</span>
                      )}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {k.ads_seen_total === null || k.ads_seen_total === undefined ? (
                        <span className="text-xs text-muted-foreground">{SEM_DADO}</span>
                      ) : (
                        formatNumber(k.ads_seen_total)
                      )}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {k.ads_qualified_total === null || k.ads_qualified_total === undefined ? (
                        <span className="text-xs text-muted-foreground">{SEM_DADO}</span>
                      ) : (
                        formatNumber(k.ads_qualified_total)
                      )}
                    </TableCell>
                    <TableCell>
                      <YieldBar percent={rendimentoPercentual(k)} />
                    </TableCell>
                    <TableCell>
                      <div className="flex items-center justify-end gap-1">
                        <JobButton kind="collect_keyword" variant="outline" size="sm" onRun={() => rodarAgora(k)}>
                          Rodar agora
                        </JobButton>
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label={`Excluir “${k.term}”`}
                          title="Excluir"
                          onClick={() => setParaExcluir(k)}
                        >
                          <Trash weight="duotone" />
                        </Button>
                      </div>
                    </TableCell>
                  </PresenceItem>
                ))}
              </AnimatePresence>
            </TableBody>
          </Table>
        </div>
      )}

      <NewKeywordsDialog open={novoAberto} onOpenChange={setNovoAberto} />

      <Dialog open={paraExcluir !== null} onOpenChange={(v) => !v && setParaExcluir(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Excluir palavra-chave?</DialogTitle>
            <DialogDescription>
              {paraExcluir ? `“${paraExcluir.term}” (${paraExcluir.country}) deixa de ser coletada. ` : ''}
              Os criativos já encontrados continuam salvos.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setParaExcluir(null)}>
              Cancelar
            </Button>
            <Button variant="destructive" onClick={confirmarExclusao} loading={excluir.isPending} disabled={excluir.isPending}>
              {excluir.isPending ? 'Excluindo…' : 'Excluir'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
