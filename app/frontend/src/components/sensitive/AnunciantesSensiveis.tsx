import { memo, useCallback } from 'react'
import { Link } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Eye, EyeSlash, Storefront, Sword } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { CountryTags } from '@/components/common/CountryTag'
import { EmptyState } from '@/components/common/EmptyState'
import { Pagination } from '@/components/common/Pagination'
import { CreativeThumb } from '@/components/creative/CreativeThumb'
import { FilterPending } from '@/components/feedback/FilterPending'
import { EsqueletoDeLinhas, ErroDaVisao, Etiqueta, LinhaDoTotal, Numero } from '@/components/sensitive/Comuns'
import { Button } from '@/components/ui/button'
import { useUpdatePage } from '@/hooks/usePages'
import { useSensitiveAdvertisers } from '@/hooks/useSensitive'
import { formatCompact, formatDate, formatNumber, formatRelative } from '@/lib/format'
import { SkeletonSwap, Stagger } from '@/lib/motion'
import {
  filtrosParaApi,
  mensagemDaApi,
  rotuloNicho,
  TAMANHO_DA_PAGINA,
  temAlgumFiltro,
  type FiltrosSensiveis,
  type FocoSensivel,
} from '@/lib/sensitive'
import type { SensitiveAdvertiser, SensitiveFacetsOut, Tracking } from '@/lib/types'

/**
 * Visão "Anunciantes": quem mais anuncia nos nichos sensíveis, com o acompanhamento (o sistema
 * passa a acompanhar sozinho quem tem muitos anúncios sensíveis). Ver [[plano-v5-nichos-sensiveis]].
 */

function Acompanhamento({ a }: { a: SensitiveAdvertiser }) {
  if (a.tracking === 'watch') {
    return (
      <Etiqueta tom="sucesso" icone={<Eye weight="bold" className="size-3" aria-hidden="true" />}>
        Acompanhado de perto
      </Etiqueta>
    )
  }
  if (a.tracking === 'auto') {
    const desde = a.sens_promoted_at ? ` desde ${formatDate(a.sens_promoted_at)}` : ''
    return (
      <Etiqueta
        tom="info"
        icone={<Eye weight="bold" className="size-3" aria-hidden="true" />}
        title={
          a.sens_promoted_at
            ? `O sistema passou a acompanhar sozinho em ${formatDate(a.sens_promoted_at)}, por ter muitos anúncios sensíveis.`
            : 'O sistema decide quando coletar esta página.'
        }
      >
        {a.sens_promoted_at ? `Acompanhado sozinho${desde}` : 'Acompanhamento automático'}
      </Etiqueta>
    )
  }
  return null
}

function BotoesDeAcompanhar({ a }: { a: SensitiveAdvertiser }) {
  const qc = useQueryClient()
  const mudar = useUpdatePage()

  /** Só o botão que pediu este acompanhamento gira; o outro fica apenas desabilitado. */
  const pedindo = (t: Tracking) => mudar.isPending && mudar.variables?.patch.tracking === t

  function gravar(tracking: Tracking) {
    mudar.mutate(
      { id: a.page.id, patch: { tracking } },
      {
        onSuccess: () => {
          void qc.invalidateQueries({ queryKey: ['sensitive', 'advertisers'] })
          void qc.invalidateQueries({ queryKey: ['sensitive', 'creatives'] })
          toast.success(
            tracking === 'watch'
              ? `Agora “${a.page.name}” é acompanhado de perto: coleta completa todo dia.`
              : `“${a.page.name}” não é mais acompanhado.`,
          )
        },
        onError: (err) => toast.error(mensagemDaApi(err, 'Não consegui mudar o acompanhamento. Tente de novo.')),
      },
    )
  }

  if (a.tracking === 'watch') {
    return (
      <Button variant="ghost" size="sm" loading={mudar.isPending} disabled={mudar.isPending} onClick={() => gravar('none')}>
        <EyeSlash weight="duotone" className="size-4" aria-hidden="true" />
        {mudar.isPending ? 'Salvando…' : 'Parar de acompanhar'}
      </Button>
    )
  }
  return (
    <>
      {a.tracking === 'auto' ? (
        <Button variant="ghost" size="sm" loading={pedindo('none')} disabled={mudar.isPending} onClick={() => gravar('none')}>
          <EyeSlash weight="duotone" className="size-4" aria-hidden="true" />
          Parar
        </Button>
      ) : null}
      <Button variant="outline" size="sm" loading={pedindo('watch')} disabled={mudar.isPending} onClick={() => gravar('watch')}>
        <Eye weight="duotone" className="size-4 text-primary" aria-hidden="true" />
        {pedindo('watch') ? 'Salvando…' : a.tracking === 'auto' ? 'Acompanhar de perto' : 'Acompanhar'}
      </Button>
    </>
  )
}

const CartaoAnunciante = memo(function CartaoAnunciante({
  a,
  onVerCriativos,
}: {
  a: SensitiveAdvertiser
  onVerCriativos: (foco: FocoSensivel) => void
}) {
  const nome = a.page.name || 'Página sem nome'
  const categoria = a.page.categories?.[0]
  const curtidas = typeof a.page.like_count === 'number' ? `${formatCompact(a.page.like_count)} curtidas` : null

  return (
    <article className="flex min-w-0 gap-3 rounded-lg border bg-card p-3 shadow-sm">
      <div className="w-20 shrink-0 sm:w-24">
        {a.top_creative_id ? (
          <Link
            to={`/criativos/${a.top_creative_id}`}
            className="block rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            aria-label={`Abrir o criativo de maior nota de ${nome}`}
          >
            <CreativeThumb src={a.thumb_url} format={null} alt="" creativeId={a.top_creative_id} />
          </Link>
        ) : (
          <CreativeThumb src={a.thumb_url} format={null} alt="" />
        )}
      </div>

      <div className="grid min-w-0 flex-1 content-start gap-2">
        <div className="min-w-0">
          <Link
            to={`/paginas/${a.page.id}`}
            className="line-clamp-2 rounded text-sm font-semibold leading-snug hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            title={nome}
          >
            {nome}
          </Link>
          {categoria || curtidas ? (
            <p className="truncate text-xs text-muted-foreground">{[categoria, curtidas].filter(Boolean).join(' · ')}</p>
          ) : null}
        </div>

        <div className="flex min-w-0 flex-wrap items-center gap-1">
          <Acompanhamento a={a} />
          {a.competitor_id ? (
            <Link
              to={`/concorrentes/${a.competitor_id}`}
              className="rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <Etiqueta tom="primario" icone={<Sword weight="bold" className="size-3" aria-hidden="true" />}>
                Concorrente
              </Etiqueta>
            </Link>
          ) : null}
          {a.sens_niches.slice(0, 3).map((n) => (
            <Etiqueta key={n} tom="primario">
              {rotuloNicho(n)}
            </Etiqueta>
          ))}
          {a.sens_niches.length > 3 ? <Etiqueta>+{a.sens_niches.length - 3}</Etiqueta> : null}
        </div>

        <div className="grid grid-cols-3 gap-2">
          <Numero
            rotulo="anúncios sensíveis"
            valor={formatNumber(a.sens_ads)}
            title="Todos os anúncios sensíveis deste anunciante, com ou sem filtro."
          />
          <Numero rotulo="criativos" valor={formatNumber(a.creatives)} title="Criativos que passam nos filtros." />
          <Numero rotulo="anúncios no ar" valor={formatNumber(a.active_ads)} />
        </div>

        <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          {a.countries.length ? <CountryTags codes={a.countries} max={5} /> : null}
          {a.last_seen ? <span>visto {formatRelative(a.last_seen)}</span> : null}
          {a.tracking !== 'none' && a.next_collect_at ? (
            <span>próxima coleta {formatRelative(a.next_collect_at)}</span>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center justify-end gap-1">
          <BotoesDeAcompanhar a={a} />
          <Button
            variant="outline"
            size="sm"
            onClick={() => onVerCriativos({ tipo: 'page_id', id: a.page.id, nome })}
          >
            Ver criativos
            <ArrowRight weight="bold" className="size-4" aria-hidden="true" />
          </Button>
        </div>
      </div>
    </article>
  )
})

export function AnunciantesSensiveis({
  f,
  atualizar,
  onLimpar,
  onPagina,
}: {
  f: FiltrosSensiveis
  facets?: SensitiveFacetsOut
  atualizar: (patch: Partial<FiltrosSensiveis>) => void
  onLimpar: () => void
  onPagina: (p: number) => void
}) {
  const { data, isPending, isError, error, isPlaceholderData, refetch } = useSensitiveAdvertisers(
    filtrosParaApi(f, true),
  )
  const temFiltro = temAlgumFiltro(f)
  const verCriativos = useCallback(
    (foco: FocoSensivel) => atualizar({ visao: 'criativos', foco, sort: '' }),
    [atualizar],
  )

  return (
    <div className="min-w-0">
      <LinhaDoTotal total={data?.total} singular="anunciante" plural="anunciantes" pendente={isPlaceholderData} />

      <SkeletonSwap loading={isPending} skeleton={<EsqueletoDeLinhas count={6} rotulo="Carregando os anunciantes…" />}>
        {() =>
          isError ? (
            <ErroDaVisao error={error} onRetry={() => void refetch()} oQue="a lista de anunciantes" />
          ) : !data ? null : data.items.length === 0 ? (
            <EmptyState
              icon={Storefront}
              title={temFiltro ? 'Nenhum anunciante com esses filtros' : 'Ainda nenhum anunciante sensível'}
              description={
                temFiltro
                  ? 'Tente tirar algum filtro ou trocar de nicho.'
                  : 'Os anunciantes aparecem quando a coleta acha anúncios dos nichos sensíveis.'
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
            <>
              <FilterPending pending={isPlaceholderData}>
                <Stagger key={data.page ?? f.page} className="grid gap-3 2xl:grid-cols-2" itemClassName="grid min-w-0">
                  {data.items.map((a) => (
                    <CartaoAnunciante key={a.page.id} a={a} onVerCriativos={verCriativos} />
                  ))}
                </Stagger>
              </FilterPending>
              <div className="mt-5">
                <Pagination
                  page={data.page ?? f.page}
                  pageSize={data.page_size ?? TAMANHO_DA_PAGINA}
                  total={data.total}
                  onChange={onPagina}
                />
              </div>
            </>
          )
        }
      </SkeletonSwap>
    </div>
  )
}
