import { memo, useCallback, useMemo, useState } from 'react'
import { ArrowRight, Lightbulb, TrendDown, TrendUp } from '@phosphor-icons/react'
import { countryName, formatNumber, formatPercent } from '@/lib/format'
import { EmptyState } from '@/components/common/EmptyState'
import { FilterPending } from '@/components/feedback/FilterPending'
import { EsqueletoDeLinhas, ErroDaVisao, Etiqueta, LinhaDoTotal, Numero } from '@/components/sensitive/Comuns'
import { Chip } from '@/components/sensitive/SensitiveBits'
import { Button } from '@/components/ui/button'
import { useSensitiveAngles } from '@/hooks/useSensitive'
import { GrowBar, SkeletonSwap, Stagger } from '@/lib/motion'
import {
  filtrosParaApi,
  rotuloConceito,
  rotuloNicho,
  temAlgumFiltro,
  TIPOS_ANGULO,
  TIPOS_ANGULO_PADRAO,
  TIPOS_CONCEITO,
  type FiltrosSensiveis,
} from '@/lib/sensitive'
import type { SensitiveAngle, SensitiveFacetsOut } from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * Visão "Ângulos e mecanismos": quais truques e produtos (chá bariátrico, sal azul, gota...) mais
 * aparecem e quais estão crescendo na semana. Em lista (e não tabela) para caber no celular.
 * Os tipos escolhidos ficam só na tela, fora do endereço. Ver [[plano-v5-nichos-sensiveis]].
 */

function Crescimento({ a }: { a: SensitiveAngle }) {
  if (a.growth_7d_pct === null) {
    if (a.new_7d > 0) {
      return (
        <Etiqueta tom="sucesso" title="Não havia nenhum na semana anterior.">
          Novo na semana
        </Etiqueta>
      )
    }
    return <span className="text-xs text-muted-foreground">sem novos na semana</span>
  }
  const v = a.growth_7d_pct
  const sobe = v > 0
  const desce = v < 0
  const Icone = desce ? TrendDown : TrendUp
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 text-xs font-semibold tabular-nums',
        sobe ? 'text-success' : desce ? 'text-perigo' : 'text-muted-foreground',
      )}
      title={`${formatNumber(a.new_7d)} criativos novos nesta semana contra ${formatNumber(a.prev_7d)} na anterior.`}
    >
      <Icone weight="bold" className="size-3.5" aria-hidden="true" />
      {sobe ? '+' : ''}
      {formatPercent(v)}
      <span className="font-normal text-muted-foreground">na semana</span>
    </span>
  )
}

const LinhaAngulo = memo(function LinhaAngulo({
  a,
  posicao,
  maximo,
  onVerCriativos,
}: {
  a: SensitiveAngle
  posicao: number
  maximo: number
  onVerCriativos: (concept: string) => void
}) {
  const nome = rotuloConceito(a.concept, a.label)
  const paises = a.countries.slice(0, 4)
  return (
    <article className="grid min-w-0 gap-2 rounded-lg border bg-card p-3 shadow-sm">
      <div className="flex min-w-0 items-start gap-3">
        <span className="mt-0.5 w-6 shrink-0 text-right text-xs font-semibold tabular-nums text-muted-foreground">
          {posicao}
        </span>
        <div className="grid min-w-0 flex-1 gap-1.5">
          <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
            <h3 className="min-w-0 truncate text-sm font-semibold" title={nome}>
              {nome}
            </h3>
            {a.kind ? <Etiqueta>{TIPOS_CONCEITO[a.kind] ?? a.kind}</Etiqueta> : null}
            {a.niche ? <Etiqueta tom="primario">{rotuloNicho(a.niche)}</Etiqueta> : null}
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-muted" title={`${formatNumber(a.creatives)} criativos`}>
            <GrowBar value={maximo > 0 ? a.creatives / maximo : 0} className="rounded-full bg-primary" />
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2 pl-9 sm:grid-cols-4">
        <Numero rotulo="criativos" valor={formatNumber(a.creatives)} />
        <Numero rotulo="anúncios no ar" valor={formatNumber(a.active_ads)} />
        <Numero rotulo="anunciantes" valor={formatNumber(a.pages)} />
        <Numero rotulo="novos na semana" valor={formatNumber(a.new_7d)} />
      </div>

      <div className="flex min-w-0 flex-wrap items-center justify-between gap-2 pl-9">
        <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
          <Crescimento a={a} />
          {paises.length ? (
            <p className="min-w-0 text-xs text-muted-foreground">
              {paises.map((p, i) => (
                <span key={p.country} title={countryName(p.country)}>
                  {i > 0 ? ' · ' : ''}
                  <span className="font-medium text-foreground">{p.country}</span>{' '}
                  <span className="tabular-nums">{formatNumber(p.creatives)}</span>
                </span>
              ))}
              {a.countries.length > paises.length ? ` · +${a.countries.length - paises.length}` : ''}
            </p>
          ) : null}
        </div>
        <Button variant="outline" size="sm" onClick={() => onVerCriativos(a.concept)}>
          Ver criativos
          <ArrowRight weight="bold" className="size-4" aria-hidden="true" />
        </Button>
      </div>
    </article>
  )
})

export function AngulosSensiveis({
  f,
  atualizar,
  onLimpar,
}: {
  f: FiltrosSensiveis
  facets?: SensitiveFacetsOut
  atualizar: (patch: Partial<FiltrosSensiveis>) => void
  onLimpar: () => void
}) {
  const [tipos, setTipos] = useState<string[]>(TIPOS_ANGULO_PADRAO)
  const params = useMemo(() => ({ ...filtrosParaApi(f, true), kinds: tipos }), [f, tipos])
  const { data, isPending, isError, error, isPlaceholderData, refetch } = useSensitiveAngles(params)
  const temFiltro = temAlgumFiltro(f)
  const maximo = data?.items.reduce((m, a) => Math.max(m, a.creatives), 0) ?? 0

  const verCriativos = useCallback(
    (concept: string) =>
      atualizar({ visao: 'criativos', sort: '', listas: { ...f.listas, concept: [concept] } }),
    [atualizar, f.listas],
  )

  function alternarTipo(v: string) {
    setTipos((atual) => {
      if (atual.includes(v)) return atual.length > 1 ? atual.filter((x) => x !== v) : atual
      return [...atual, v]
    })
  }

  return (
    <div className="min-w-0">
      <LinhaDoTotal total={data?.total} singular="ângulo" plural="ângulos" pendente={isPlaceholderData}>
        <div className="flex min-w-0 flex-wrap items-center gap-1.5" role="group" aria-label="Tipos de ângulo">
          {TIPOS_ANGULO.map((t) => (
            <Chip
              key={t.value}
              ativo={tipos.includes(t.value)}
              onClick={() => alternarTipo(t.value)}
              title={tipos.includes(t.value) && tipos.length === 1 ? 'Deixe pelo menos um tipo marcado.' : undefined}
            >
              {t.label}
            </Chip>
          ))}
        </div>
      </LinhaDoTotal>

      <SkeletonSwap loading={isPending} skeleton={<EsqueletoDeLinhas count={8} rotulo="Carregando os ângulos…" />}>
        {() =>
          isError ? (
            <ErroDaVisao error={error} onRetry={() => void refetch()} oQue="o ranking de ângulos" />
          ) : !data ? null : data.items.length === 0 ? (
            <EmptyState
              icon={Lightbulb}
              title={temFiltro ? 'Nenhum ângulo com esses filtros' : 'Ainda nenhum ângulo identificado'}
              description={
                temFiltro
                  ? 'Tente tirar algum filtro ou marcar outros tipos (remédios, ingredientes).'
                  : 'Os ângulos aparecem quando o dicionário reconhece truques e produtos nos anúncios sensíveis.'
              }
              action={
                temFiltro ? (
                  <Button variant="outline" onClick={onLimpar}>
                    Limpar filtros
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <FilterPending pending={isPlaceholderData}>
              <Stagger className="grid gap-3" itemClassName="grid min-w-0">
                {data.items.map((a, i) => (
                  <LinhaAngulo
                    key={`${a.concept}|${a.niche ?? ''}`}
                    a={a}
                    posicao={i + 1}
                    maximo={maximo}
                    onVerCriativos={verCriativos}
                  />
                ))}
              </Stagger>
            </FilterPending>
          )
        }
      </SkeletonSwap>
    </div>
  )
}
