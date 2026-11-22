import { memo, useMemo, useState } from 'react'
import { CheckCircle, MinusCircle, Pause, WarningOctagon } from '@phosphor-icons/react'
import { EmptyState } from '@/components/common/EmptyState'
import { Skeleton, SkeletonInline } from '@/components/common/Skeleton'
import { FilterPending, FilterPendingBar } from '@/components/feedback/FilterPending'
import { ErroDaVisao, Numero } from '@/components/sensitive/Comuns'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/select'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { useSensitiveCoverage } from '@/hooks/useSensitive'
import { countryName, formatCompact, formatDateTime, formatNumber } from '@/lib/format'
import { SkeletonSwap } from '@/lib/motion'
import { JANELAS_COBERTURA, NICHOS, rotuloNicho, type FiltrosSensiveis } from '@/lib/sensitive'
import type { SensitiveCoverageCell } from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * Visão "Cobertura": a matriz nicho × país da coleta. Mostra onde há palavra de coleta, onde a
 * coleta rodou na janela escolhida, onde deu erro e quantos anúncios sensíveis novos vieram.
 * Ver [[plano-v5-nichos-sensiveis]].
 */

type EstadoCelula = 'sem_palavra' | 'nao_rodou' | 'erro' | 'ok'

const ESTADOS: Record<EstadoCelula, { label: string; ajuda: string; classe: string; Icone: typeof CheckCircle }> = {
  ok: {
    label: 'Coletou',
    ajuda: 'A coleta rodou na janela escolhida.',
    classe: 'border-success/30 bg-success-bg text-success',
    Icone: CheckCircle,
  },
  nao_rodou: {
    label: 'Não rodou',
    ajuda: 'Tem palavra de coleta, mas a coleta não rodou nesta janela.',
    classe: 'border-warning/30 bg-warning-bg text-warning',
    Icone: Pause,
  },
  erro: {
    label: 'Deu erro',
    ajuda: 'A última coleta deu erro. Passe o mouse para ver qual.',
    classe: 'border-perigo/30 bg-perigo/10 text-perigo',
    Icone: WarningOctagon,
  },
  sem_palavra: {
    label: 'Sem palavra',
    ajuda: 'Não há palavra de coleta ativa para este nicho neste país.',
    classe: 'border-dashed border-border bg-transparent text-muted-foreground',
    Icone: MinusCircle,
  },
}

const ORDEM_ESTADOS: EstadoCelula[] = ['ok', 'nao_rodou', 'erro', 'sem_palavra']

function estadoDa(c: SensitiveCoverageCell | undefined, desde: string): EstadoCelula {
  if (!c || c.keywords_active === 0) return 'sem_palavra'
  // Erro só conta se aconteceu dentro da janela (erro antigo já pode ter sido resolvido).
  const erroNaJanela =
    !!c.last_error && (!c.last_error_at || new Date(c.last_error_at).getTime() >= new Date(desde).getTime())
  if (erroNaJanela) return 'erro'
  if (c.runs === 0) return 'nao_rodou'
  return 'ok'
}

const Celula = memo(function Celula({
  c,
  nicho,
  pais,
  estado,
}: {
  c: SensitiveCoverageCell | undefined
  nicho: string
  pais: string
  estado: EstadoCelula
}) {
  const def = ESTADOS[estado]
  const { Icone } = def
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          tabIndex={0}
          aria-label={`${rotuloNicho(nicho)} em ${countryName(pais)}: ${def.label}`}
          className={cn(
            'flex h-11 min-w-14 cursor-help flex-col items-center justify-center rounded-md border px-1 text-2xs leading-tight focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
            def.classe,
          )}
        >
          {estado === 'ok' && c ? (
            <>
              <span className="text-xs font-semibold tabular-nums">{formatCompact(c.sensitive_new)}</span>
              <span className="tabular-nums opacity-80">{formatNumber(c.runs)}×</span>
            </>
          ) : (
            <Icone weight={estado === 'sem_palavra' ? 'regular' : 'fill'} className="size-4" aria-hidden="true" />
          )}
        </span>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs">
        <p className="font-medium">
          {rotuloNicho(nicho)} · {countryName(pais)}
        </p>
        <p className="mt-0.5">{def.ajuda}</p>
        {c ? (
          <ul className="mt-1 grid gap-0.5 tabular-nums">
            <li>
              Palavras de coleta: {formatNumber(c.keywords_active)} ativas
              {c.keywords_paused ? `, ${formatNumber(c.keywords_paused)} pausadas` : ''}
            </li>
            <li>Coletas na janela: {formatNumber(c.runs)}</li>
            <li>Anúncios vistos: {formatNumber(c.ads_seen)}</li>
            <li>Sensíveis novos: {formatNumber(c.sensitive_new)}</li>
          </ul>
        ) : null}
        {c?.last_error ? (
          <p className="mt-1 text-perigo">
            Último erro{c.last_error_at ? ` (${formatDateTime(c.last_error_at)})` : ''}: {c.last_error}
          </p>
        ) : null}
      </TooltipContent>
    </Tooltip>
  )
})

function EsqueletoDaMatriz() {
  return (
    <div className="grid gap-2 rounded-lg border bg-card p-3" role="status" aria-label="Carregando a cobertura…">
      {Array.from({ length: 6 }, (_, i) => (
        <div key={i} className="flex gap-2">
          <Skeleton className="h-11 w-32 shrink-0" />
          {Array.from({ length: 6 }, (_, j) => (
            <Skeleton key={j} className="h-11 w-14 shrink-0" />
          ))}
        </div>
      ))}
    </div>
  )
}

export function CoberturaSensivel({ atualizar }: { atualizar: (patch: Partial<FiltrosSensiveis>) => void }) {
  const [horas, setHoras] = useState(24)
  const { data, isPending, isError, error, isPlaceholderData, refetch } = useSensitiveCoverage(horas)

  const { mapa, resumo, nichos } = useMemo(() => {
    const mapa = new Map<string, SensitiveCoverageCell>()
    const resumo: Record<EstadoCelula, number> = { ok: 0, nao_rodou: 0, erro: 0, sem_palavra: 0 }
    let vistos = 0
    let novos = 0
    if (!data) return { mapa, resumo: { ...resumo, vistos, novos }, nichos: [] as string[] }
    for (const c of data.cells) {
      mapa.set(`${c.niche}|${c.country}`, c)
      vistos += c.ads_seen
      novos += c.sensitive_new
    }
    for (const n of data.niches) {
      for (const p of data.countries) resumo[estadoDa(mapa.get(`${n}|${p}`), data.since)]++
    }
    // Nichos na ordem da lista do dicionário (prioritários primeiro); os desconhecidos no fim.
    const ordem = new Map(NICHOS.map((n, i) => [n.key, i]))
    const nichos = [...data.niches].sort((a, b) => (ordem.get(a) ?? 999) - (ordem.get(b) ?? 999))
    return { mapa, resumo: { ...resumo, vistos, novos }, nichos }
  }, [data])

  return (
    <div className="min-w-0">
      <div className="mb-3 flex min-w-0 flex-wrap items-end justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <p className="text-sm text-muted-foreground">
            {data ? (
              <>
                Coletas desde <span className="font-medium text-foreground">{formatDateTime(data.since)}</span>
              </>
            ) : (
              <SkeletonInline className="w-48" />
            )}
          </p>
          <FilterPendingBar pending={isPlaceholderData} />
        </div>
        <label className="grid gap-1 text-xs font-medium text-muted-foreground">
          Janela
          <Select value={String(horas)} onChange={(e) => setHoras(Number(e.target.value))} className="w-48">
            {JANELAS_COBERTURA.map((j) => (
              <option key={j.value} value={j.value}>
                {j.label}
              </option>
            ))}
          </Select>
        </label>
      </div>

      <SkeletonSwap loading={isPending} skeleton={<EsqueletoDaMatriz />}>
        {() =>
          isError ? (
            <ErroDaVisao error={error} onRetry={() => void refetch()} oQue="a cobertura da coleta" />
          ) : !data ? null : nichos.length === 0 || data.countries.length === 0 ? (
            <EmptyState
              title="Ainda não há palavras de coleta"
              description="A cobertura aparece quando o dicionário tem termos marcados para coleta. Eles viram as palavras buscadas na Biblioteca de Anúncios."
              action={
                <Button variant="outline" onClick={() => atualizar({ visao: 'dicionario' })}>
                  Abrir o dicionário
                </Button>
              }
            />
          ) : (
            <FilterPending pending={isPlaceholderData}>
              <div className="grid gap-3">
                <div className="grid grid-cols-2 gap-3 rounded-lg border bg-card p-3 sm:grid-cols-4">
                  <Numero rotulo="anúncios vistos" valor={formatNumber(resumo.vistos)} />
                  <Numero rotulo="sensíveis novos" valor={formatNumber(resumo.novos)} />
                  <Numero
                    rotulo="combinações coletando"
                    valor={`${formatNumber(resumo.ok)} de ${formatNumber(nichos.length * data.countries.length)}`}
                  />
                  <Numero
                    rotulo="com erro"
                    valor={formatNumber(resumo.erro)}
                    className={resumo.erro > 0 ? 'text-perigo' : undefined}
                  />
                </div>

                <div className="max-w-full overflow-x-auto rounded-lg border bg-card">
                  <table className="border-separate border-spacing-1 text-sm">
                    <caption className="sr-only">
                      Cobertura da coleta por nicho e país. Em cada célula: anúncios sensíveis novos e número de
                      coletas na janela.
                    </caption>
                    <thead>
                      <tr>
                        <th scope="col" className="sticky left-0 z-10 bg-card px-2 text-left text-xs font-medium text-muted-foreground">
                          Nicho
                        </th>
                        {data.countries.map((p) => (
                          <th key={p} scope="col" className="px-1 text-center text-xs font-semibold" title={countryName(p)}>
                            {p}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {nichos.map((n) => (
                        <tr key={n}>
                          <th
                            scope="row"
                            className="sticky left-0 z-10 max-w-40 truncate bg-card px-2 text-left text-xs font-medium"
                            title={rotuloNicho(n)}
                          >
                            {rotuloNicho(n)}
                          </th>
                          {data.countries.map((p) => {
                            const c = mapa.get(`${n}|${p}`)
                            return (
                              <td key={p} className="p-0">
                                <Celula c={c} nicho={n} pais={p} estado={estadoDa(c, data.since)} />
                              </td>
                            )
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <ul className="flex flex-wrap gap-x-4 gap-y-2 text-xs text-muted-foreground" aria-label="Legenda">
                  {ORDEM_ESTADOS.map((e) => {
                    const { Icone, classe, label } = ESTADOS[e]
                    return (
                      <li key={e} className="flex items-center gap-1.5">
                        <span className={cn('flex size-5 items-center justify-center rounded border', classe)}>
                          <Icone weight={e === 'sem_palavra' ? 'regular' : 'fill'} className="size-3" aria-hidden="true" />
                        </span>
                        {label}
                        <span className="tabular-nums">({formatNumber(resumo[e])})</span>
                      </li>
                    )
                  })}
                  <li className="basis-full">
                    Na célula verde: o número de cima é de anúncios sensíveis novos; o de baixo, quantas coletas rodaram.
                  </li>
                </ul>
              </div>
            </FilterPending>
          )
        }
      </SkeletonSwap>
    </div>
  )
}
