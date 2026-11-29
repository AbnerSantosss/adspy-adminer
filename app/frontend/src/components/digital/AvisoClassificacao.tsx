import { useEffect, useRef } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Sparkle } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { useDigitalBackfill, useDigitalStatus } from '@/hooks/useDigital'
import { formatNumber, formatRelative } from '@/lib/format'

/**
 * Aviso no topo da tela quando a classificação dos produtos digitais ainda não rodou ou está
 * rodando. Mostra quantos criativos faltam e o botão "Classificar agora". Ver [[plano-v7-escalando-e-digitais]].
 */
export function AvisoClassificacao() {
  const qc = useQueryClient()
  const { data: status } = useDigitalStatus()
  const backfill = useDigitalBackfill()

  // Quando a classificação termina, as listas e as contagens são pedidas de novo.
  const rodavaAntes = useRef(false)
  const rodando = !!status?.running
  useEffect(() => {
    if (rodavaAntes.current && !rodando) {
      void qc.invalidateQueries({ queryKey: ['digital', 'offers'] })
      void qc.invalidateQueries({ queryKey: ['digital', 'facets'] })
    }
    rodavaAntes.current = rodando
  }, [rodando, qc])

  if (!status) return null
  const nuncaRodou = status.classified === 0
  if (!nuncaRodou && !rodando) return null

  const naFila = backfill.isSuccess && backfill.data?.enqueued
  const jaNaFila = backfill.isSuccess && backfill.data && !backfill.data.enqueued

  return (
    <div
      role="status"
      aria-live="polite"
      className="mb-4 flex min-w-0 flex-wrap items-center justify-between gap-3 rounded-lg border border-info/30 bg-info-bg p-3"
    >
      <div className="flex min-w-0 items-start gap-2">
        <Sparkle weight="duotone" className="mt-0.5 size-5 shrink-0 text-info" aria-hidden="true" />
        <div className="min-w-0 text-sm">
          {rodando ? (
            <>
              <p className="font-medium text-foreground">Classificando os anúncios…</p>
              <p className="text-muted-foreground">
                Faltam {formatNumber(status.pending)} criativos. A lista se atualiza sozinha quando terminar.
              </p>
            </>
          ) : (
            <>
              <p className="font-medium text-foreground">Os anúncios ainda não foram classificados.</p>
              <p className="text-muted-foreground">
                {status.pending > 0
                  ? `Há ${formatNumber(status.pending)} criativos esperando. Clique para separar os produtos digitais.`
                  : 'Clique para separar os produtos digitais dos anúncios coletados.'}
                {status.last_run_at ? ` Última vez: ${formatRelative(status.last_run_at)}.` : ''}
              </p>
            </>
          )}
          {jaNaFila ? <p className="text-muted-foreground">A classificação já estava na fila.</p> : null}
          {backfill.isError ? (
            <p className="text-perigo">Não consegui pedir a classificação. Tente de novo.</p>
          ) : null}
        </div>
      </div>
      {!rodando ? (
        <Button
          size="sm"
          onClick={() => backfill.mutate(false)}
          loading={backfill.isPending}
          disabled={backfill.isPending || !!naFila}
        >
          {naFila ? 'Pedido enviado' : 'Classificar agora'}
        </Button>
      ) : null}
    </div>
  )
}
