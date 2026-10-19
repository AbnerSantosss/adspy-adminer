import { CountryTag, CountryTags } from '@/components/common/CountryTag'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { countryName, formatActiveTime, formatNumber, SEM_DADO } from '@/lib/format'
import { AnimatedNumber, GrowBar, staggerDelay } from '@/lib/motion'
import type { ReachInfo } from '@/lib/types'

function Linha({ rotulo, children }: { rotulo: string; children: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 text-sm">
      <dt className="text-muted-foreground">{rotulo}</dt>
      <dd className="min-w-0 text-right font-medium">{children}</dd>
    </div>
  )
}

function SemDado() {
  return <span className="font-normal text-muted-foreground">{SEM_DADO}</span>
}

/**
 * Alcance do criativo (plano v3, C-03). Mostra só o que a Meta publica na biblioteca de anúncios.
 * O sistema não estima impressões, cliques nem vendas: o que a Meta não informa aparece como "sem dado".
 */
export function ReachCard({ reach }: { reach: ReachInfo | null | undefined }) {
  const eu = reach?.eu ?? null
  const paisesEu = eu ? Object.entries(eu.by_country).sort((a, b) => b[1] - a[1]) : []
  const maiorEu = paisesEu[0]?.[1] ?? 0
  const confirmados = reach?.confirmed_countries ?? []

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Alcance (dado da Meta)</CardTitle>
        <CardDescription>
          Só o que a Meta publica. Ela não mostra curtidas, comentários nem vendas de anúncios. Nada aqui é estimativa.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        <dl className="grid gap-2">
          <Linha rotulo="Faixa de impressões">
            {reach?.impressions_text ? (
              <>
                {reach.impressions_text}
                {reach.ads_with_impressions > 0 ? (
                  <span className="ml-1 text-xs font-normal text-muted-foreground">
                    (em {formatNumber(reach.ads_with_impressions)}{' '}
                    {reach.ads_with_impressions === 1 ? 'anúncio' : 'anúncios'})
                  </span>
                ) : null}
              </>
            ) : (
              <SemDado />
            )}
          </Linha>
          <Linha rotulo="Estimativa de alcance da Meta">{reach?.reach_estimate_text ?? <SemDado />}</Linha>
          <Linha rotulo="Tempo somado no ar">
            {reach?.total_active_time_s != null ? formatActiveTime(reach.total_active_time_s) : <SemDado />}
          </Linha>
          <Linha rotulo="Curtidas da página">
            {reach?.page_like_count != null ? formatNumber(reach.page_like_count) : <SemDado />}
          </Linha>
          <Linha rotulo="Países confirmados">
            {confirmados.length ? <CountryTags codes={confirmados} /> : <SemDado />}
          </Linha>
        </dl>

        <div className="grid gap-2 border-t pt-4">
          <h4 className="text-sm font-semibold">Alcance na Europa</h4>
          {eu && eu.total !== null ? (
            <>
              <p className="text-sm">
                {/* Número herói do cartão: conta até o total; as barras dos países crescem em seguida. */}
                <strong className="tabular-nums"><AnimatedNumber value={eu.total} /></strong> pessoas alcançadas, somando{' '}
                {formatNumber(eu.ads)} {eu.ads === 1 ? 'anúncio' : 'anúncios'}.
              </p>
              {paisesEu.length ? (
                <ul className="grid gap-1.5">
                  {paisesEu.slice(0, 8).map(([pais, n], i, lista) => (
                    <li key={pais} className="grid grid-cols-[9rem_1fr_5rem] items-center gap-2 text-xs">
                      <span className="truncate" title={countryName(pais)}>
                        <CountryTag code={pais} withName />
                      </span>
                      <span className="h-1.5 overflow-hidden rounded-full bg-muted">
                        <GrowBar
                          className="rounded-full bg-primary"
                          value={maiorEu > 0 ? Math.max(0.02, n / maiorEu) : 0}
                          delay={0.2 + staggerDelay(i, lista.length)}
                        />
                      </span>
                      <span className="text-right tabular-nums">{formatNumber(n)}</span>
                    </li>
                  ))}
                </ul>
              ) : null}
            </>
          ) : (
            <p className="text-sm text-muted-foreground">
              Sem dado. A Meta só publica o alcance de anúncios que rodam na União Europeia, e o sistema precisa abrir o
              detalhe de cada anúncio para ler esse número.
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
