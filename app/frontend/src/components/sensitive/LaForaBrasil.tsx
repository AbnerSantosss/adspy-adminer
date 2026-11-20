import { memo, useCallback, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { AirplaneTilt, ArrowRight, CalendarBlank, GlobeHemisphereWest } from '@phosphor-icons/react'
import { CountryTags } from '@/components/common/CountryTag'
import { EmptyState } from '@/components/common/EmptyState'
import { CreativeThumb } from '@/components/creative/CreativeThumb'
import { FilterPending } from '@/components/feedback/FilterPending'
import { EsqueletoDeLinhas, ErroDaVisao, Etiqueta, LinhaDoTotal, Numero } from '@/components/sensitive/Comuns'
import { Chip, EtiquetaGap } from '@/components/sensitive/SensitiveBits'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/select'
import { useSensitiveGaps } from '@/hooks/useSensitive'
import { countryName, formatDate, formatNumber, formatRelative } from '@/lib/format'
import { GrowBar, SkeletonSwap, Stagger } from '@/lib/motion'
import {
  GRUPOS_NICHO,
  NICHOS,
  rotuloConceito,
  rotuloNicho,
  STATUS_GAP,
  STATUS_GAP_ORDEM,
  STATUS_GAP_PADRAO,
  type FiltrosSensiveis,
} from '@/lib/sensitive'
import type { SensitiveGap, SensitiveGapStatus } from '@/lib/types'

/**
 * Visão "Lá fora × Brasil": truques e produtos que já rodam em outros países e ainda não chegaram
 * (ou estão chegando) ao Brasil. A comparação é recalculada uma vez por dia. Os filtros desta visão
 * (situação e nicho) ficam só na tela, fora do endereço. Ver [[plano-v5-nichos-sensiveis]].
 */

function TextoDoAtraso({ g }: { g: SensitiveGap }) {
  if (g.gap_days === null) {
    if (g.home_creatives === 0) {
      return (
        <span>
          Ainda não apareceu no Brasil
          {g.abroad_first_seen ? `; lá fora desde ${formatDate(g.abroad_first_seen)}` : ''}.
        </span>
      )
    }
    return null
  }
  const dias = Math.abs(g.gap_days)
  const plural = dias === 1 ? 'dia' : 'dias'
  if (g.gap_days > 0) return <span>Chegou ao Brasil {formatNumber(dias)} {plural} depois de aparecer lá fora.</span>
  if (g.gap_days < 0) return <span>O Brasil saiu na frente por {formatNumber(dias)} {plural}.</span>
  return <span>Apareceu no Brasil e lá fora na mesma época.</span>
}

function Lado({
  titulo,
  anuncios,
  criativos,
  anunciantes,
  desde,
  children,
}: {
  titulo: string
  anuncios: number
  criativos: number
  anunciantes: number
  desde: string | null
  children?: ReactNode
}) {
  return (
    <section className="grid min-w-0 content-start gap-2 rounded-md bg-muted/40 p-2.5">
      <div className="flex min-w-0 flex-wrap items-center justify-between gap-1">
        <h4 className="text-xs font-semibold">{titulo}</h4>
        {desde ? <span className="text-2xs text-muted-foreground">desde {formatDate(desde)}</span> : null}
      </div>
      <div className="grid grid-cols-3 gap-2">
        <Numero rotulo="no ar" valor={formatNumber(anuncios)} title="Anúncios ativos" />
        <Numero rotulo="criativos" valor={formatNumber(criativos)} />
        <Numero rotulo="anunciantes" valor={formatNumber(anunciantes)} />
      </div>
      {children}
    </section>
  )
}

const CartaoGap = memo(function CartaoGap({
  g,
  onVerCriativos,
}: {
  g: SensitiveGap
  onVerCriativos: (concept: string) => void
}) {
  const nome = rotuloConceito(g.concept, g.label)
  const nota = typeof g.opportunity === 'number' ? Math.round(Math.max(0, Math.min(1, g.opportunity)) * 100) : null
  const exemplos = g.example_cards ?? []
  const outrosNomes = (g.members ?? []).filter((m) => m.toLowerCase() !== nome.toLowerCase()).slice(0, 5)

  return (
    <article className="grid min-w-0 gap-3 rounded-lg border bg-card p-3 shadow-sm">
      <div className="flex min-w-0 flex-wrap items-start justify-between gap-x-3 gap-y-2">
        <div className="grid min-w-0 gap-1">
          <h3 className="truncate text-sm font-semibold" title={nome}>
            {nome}
          </h3>
          <div className="flex min-w-0 flex-wrap items-center gap-1">
            <EtiquetaGap status={g.status} />
            {g.niche ? <Etiqueta tom="primario">{rotuloNicho(g.niche)}</Etiqueta> : null}
          </div>
        </div>
        {nota !== null ? (
          <div
            className="grid w-28 shrink-0 gap-1"
            title="Nota de oportunidade (0 a 100): quanto roda lá fora, há quanto tempo e quão pouco aparece no Brasil."
          >
            <p className="flex items-baseline justify-between gap-1 text-xs text-muted-foreground">
              Oportunidade
              <span className="text-sm font-semibold tabular-nums text-foreground">{nota}</span>
            </p>
            <div className="h-1.5 overflow-hidden rounded-full bg-muted">
              <GrowBar value={nota / 100} className="rounded-full bg-success" />
            </div>
          </div>
        ) : null}
      </div>

      <div className="grid gap-2 sm:grid-cols-2">
        <Lado
          titulo="Lá fora"
          anuncios={g.abroad_ads_active}
          criativos={g.abroad_creatives}
          anunciantes={g.abroad_pages}
          desde={g.abroad_first_seen}
        >
          {g.abroad_countries.length ? <CountryTags codes={g.abroad_countries} max={6} className="text-xs" /> : null}
        </Lado>
        <Lado
          titulo={countryName(g.home || 'BR')}
          anuncios={g.home_ads_active}
          criativos={g.home_creatives}
          anunciantes={g.home_pages}
          desde={g.home_first_seen}
        />
      </div>

      <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
        <CalendarBlank weight="duotone" className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
        <TextoDoAtraso g={g} />
      </p>

      {exemplos.length ? (
        <div className="grid grid-cols-3 gap-2">
          {exemplos.slice(0, 3).map((e) => (
            <Link
              key={e.id}
              to={`/criativos/${e.id}`}
              className="group grid min-w-0 gap-1 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              title={e.title || e.body_text || e.page_name || 'Abrir o anúncio'}
            >
              <CreativeThumb src={e.thumb_url} format={null} alt="" creativeId={e.id} className="aspect-square" />
              <span className="flex min-w-0 items-center gap-1 text-2xs text-muted-foreground group-hover:text-foreground">
                {e.countries[0] ? <span className="font-medium">{e.countries[0]}</span> : null}
                <span className="truncate">{e.page_name || 'Abrir'}</span>
              </span>
            </Link>
          ))}
        </div>
      ) : null}

      <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
        {outrosNomes.length ? (
          <p className="min-w-0 text-xs text-muted-foreground">
            Também aparece como: <span className="text-foreground">{outrosNomes.join(', ')}</span>
          </p>
        ) : (
          <span />
        )}
        <Button variant="outline" size="sm" onClick={() => onVerCriativos(g.concept)}>
          Ver criativos
          <ArrowRight weight="bold" className="size-4" aria-hidden="true" />
        </Button>
      </div>
    </article>
  )
})

export function LaForaBrasil({
  f,
  atualizar,
}: {
  f: FiltrosSensiveis
  atualizar: (patch: Partial<FiltrosSensiveis>) => void
}) {
  const [situacoes, setSituacoes] = useState<SensitiveGapStatus[]>(STATUS_GAP_PADRAO)
  const [nicho, setNicho] = useState('')
  const { data, isPending, isError, error, isPlaceholderData, refetch } = useSensitiveGaps({
    status: situacoes,
    niche: nicho || undefined,
    limit: 100,
    examples: 3,
  })

  const verCriativos = useCallback(
    (concept: string) =>
      atualizar({
        visao: 'criativos',
        sort: '',
        market: 'tudo',
        listas: { ...f.listas, country: [], concept: [concept] },
      }),
    [atualizar, f.listas],
  )

  function alternar(s: SensitiveGapStatus) {
    setSituacoes((atual) => {
      if (atual.includes(s)) return atual.length > 1 ? atual.filter((x) => x !== s) : atual
      return STATUS_GAP_ORDEM.filter((x) => x === s || atual.includes(x))
    })
  }

  const semDados = data && data.updated_at === null

  return (
    <div className="min-w-0">
      <div className="mb-3 flex min-w-0 flex-col gap-3 rounded-lg border bg-card p-3 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
        <div className="grid min-w-0 gap-1.5">
          <p className="text-xs font-medium text-muted-foreground">Situação no Brasil</p>
          <div className="flex min-w-0 flex-wrap gap-1.5" role="group" aria-label="Situação no Brasil">
            {STATUS_GAP_ORDEM.map((s) => (
              <Chip key={s} ativo={situacoes.includes(s)} onClick={() => alternar(s)} title={STATUS_GAP[s].ajuda}>
                {STATUS_GAP[s].label}
              </Chip>
            ))}
          </div>
        </div>
        <label className="grid min-w-0 gap-1.5 text-xs font-medium text-muted-foreground sm:w-56">
          Nicho
          <Select value={nicho} onChange={(e) => setNicho(e.target.value)}>
            <option value="">Todos os nichos</option>
            {GRUPOS_NICHO.map((grupo) => (
              <optgroup key={grupo} label={grupo}>
                {NICHOS.filter((n) => n.grupo === grupo).map((n) => (
                  <option key={n.key} value={n.key}>
                    {n.label}
                  </option>
                ))}
              </optgroup>
            ))}
          </Select>
        </label>
      </div>

      <LinhaDoTotal total={semDados ? 0 : data?.total} singular="ângulo" plural="ângulos" pendente={isPlaceholderData}>
        {data?.updated_at ? (
          <p className="text-xs text-muted-foreground" title={formatDate(data.updated_at)}>
            Comparação atualizada {formatRelative(data.updated_at)}
          </p>
        ) : null}
      </LinhaDoTotal>

      <SkeletonSwap loading={isPending} skeleton={<EsqueletoDeLinhas count={5} rotulo="Carregando a comparação…" />}>
        {() =>
          isError ? (
            <ErroDaVisao error={error} onRetry={() => void refetch()} oQue="a comparação lá fora × Brasil" />
          ) : !data ? null : semDados ? (
            <EmptyState
              icon={GlobeHemisphereWest}
              title="Ainda sem dados"
              description="A comparação entre lá fora e o Brasil é calculada uma vez por dia, de madrugada, depois que a coleta dos nichos sensíveis já rodou nos outros países e no Brasil."
              steps={[
                'Confira em Configurações se a coleta dos nichos sensíveis está ligada.',
                'Espere a primeira coleta nos 15 países.',
                'No dia seguinte, a comparação aparece aqui.',
              ]}
              action={
                <Button variant="outline" onClick={() => atualizar({ visao: 'cobertura' })}>
                  Ver a cobertura
                </Button>
              }
            />
          ) : data.items.length === 0 ? (
            <EmptyState
              icon={AirplaneTilt}
              title="Nada nessa situação"
              description="Nenhum ângulo bate com a situação e o nicho escolhidos. Marque outras situações ou troque o nicho."
              action={
                <Button
                  variant="outline"
                  onClick={() => {
                    setSituacoes(STATUS_GAP_ORDEM)
                    setNicho('')
                  }}
                >
                  Ver todas as situações
                </Button>
              }
            />
          ) : (
            <FilterPending pending={isPlaceholderData}>
              <Stagger className="grid gap-3 2xl:grid-cols-2" itemClassName="grid min-w-0">
                {data.items.map((g) => (
                  <CartaoGap key={`${g.concept}|${g.niche ?? ''}`} g={g} onVerCriativos={verCriativos} />
                ))}
              </Stagger>
            </FilterPending>
          )
        }
      </SkeletonSwap>
    </div>
  )
}
