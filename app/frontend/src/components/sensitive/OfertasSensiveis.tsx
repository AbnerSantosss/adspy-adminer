import { memo, useCallback } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, ArrowSquareOut, Package, ShieldWarning, VideoCamera } from '@phosphor-icons/react'
import { CountryTags } from '@/components/common/CountryTag'
import { EmptyState } from '@/components/common/EmptyState'
import { Pagination } from '@/components/common/Pagination'
import { CreativeThumb } from '@/components/creative/CreativeThumb'
import { FilterPending } from '@/components/feedback/FilterPending'
import { Secao } from '@/components/layout/Secao'
import { EsqueletoDeLinhas, ErroDaVisao, Etiqueta, Numero } from '@/components/sensitive/Comuns'
import { SeloNaoModelar } from '@/components/sensitive/SensitiveBits'
import { Button } from '@/components/ui/button'
import { useSensitiveOffers } from '@/hooks/useSensitive'
import { formatNumber, formatPrice, formatRelative } from '@/lib/format'
import { SkeletonSwap, Stagger } from '@/lib/motion'
import {
  filtrosParaApi,
  rotuloDaFaceta,
  rotuloNicho,
  TAMANHO_DA_PAGINA,
  temAlgumFiltro,
  type FiltrosSensiveis,
  type FocoSensivel,
} from '@/lib/sensitive'
import type { SensitiveFacetsOut, SensitiveOffer } from '@/lib/types'

/**
 * Visão "Ofertas": os criativos filtrados agrupados por produto (ou pela página de venda, quando
 * não há produto). Cada cartão leva aos criativos daquela oferta. Ver [[plano-v5-nichos-sensiveis]].
 */

function tituloDaOferta(o: SensitiveOffer): string {
  return (
    o.product?.title?.trim() ||
    o.landing?.title?.trim() ||
    o.product?.domain ||
    o.landing?.domain ||
    'Oferta sem nome'
  )
}

function focoDaOferta(o: SensitiveOffer): FocoSensivel | null {
  const nome = tituloDaOferta(o)
  if (o.product) return { tipo: 'product_id', id: o.product.id, nome }
  if (o.landing) return { tipo: 'landing_page_id', id: o.landing.id, nome }
  return null
}

const CartaoOferta = memo(function CartaoOferta({
  o,
  onVerCriativos,
}: {
  o: SensitiveOffer
  onVerCriativos: (foco: FocoSensivel) => void
}) {
  const titulo = tituloDaOferta(o)
  const dominio = o.product?.domain || o.landing?.domain || null
  const preco = typeof o.price_brl === 'number' ? formatPrice(o.price_brl, 'BRL') : null
  const foco = focoDaOferta(o)
  const checkout = o.checkout || o.landing?.checkout || o.product?.checkout || null
  const temVsl = !!o.landing?.vsl_player || o.funnel_types.includes('vsl')
  const funis = o.funnel_types.filter((x) => x !== 'vsl' || !o.landing?.vsl_player)

  return (
    <article className="flex min-w-0 gap-3 rounded-lg border bg-card p-3 shadow-sm">
      <div className="w-20 shrink-0 sm:w-24">
        {o.top_creative_id ? (
          <Link
            to={`/criativos/${o.top_creative_id}`}
            className="block rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            aria-label={`Abrir o criativo de maior nota de ${titulo}`}
          >
            <CreativeThumb src={o.thumb_url} format={null} alt="" creativeId={o.top_creative_id} />
          </Link>
        ) : (
          <CreativeThumb src={o.thumb_url} format={null} alt="" />
        )}
      </div>

      <div className="grid min-w-0 flex-1 content-start gap-2">
        <div className="flex min-w-0 flex-wrap items-start justify-between gap-x-3 gap-y-1">
          <div className="min-w-0">
            <h3 className="line-clamp-2 text-sm font-semibold leading-snug text-balance" title={titulo}>
              {titulo}
            </h3>
            {dominio ? <p className="truncate text-xs text-muted-foreground">{dominio}</p> : null}
          </div>
          {preco ? (
            <p className="shrink-0 text-sm font-semibold tabular-nums" title="Preço em reais">
              {preco}
            </p>
          ) : null}
        </div>

        <div className="flex min-w-0 flex-wrap items-center gap-1">
          {o.do_not_model ? <SeloNaoModelar motivos={['Algum criativo desta oferta é "não modelar".']} /> : null}
          {o.landing?.cloaker_suspect ? (
            <Etiqueta
              tom="aviso"
              icone={<ShieldWarning weight="bold" className="size-3" aria-hidden="true" />}
              title="A página de venda pode mostrar uma página diferente para a revisão da Meta (cloaker)."
            >
              Suspeita de cloaker
            </Etiqueta>
          ) : null}
          {temVsl ? (
            <Etiqueta
              tom="info"
              icone={<VideoCamera weight="bold" className="size-3" aria-hidden="true" />}
              title={o.landing?.vsl_player ? `Vídeo de vendas (${o.landing.vsl_player})` : 'Vídeo de vendas'}
            >
              VSL
            </Etiqueta>
          ) : null}
          {o.niches.slice(0, 3).map((n) => (
            <Etiqueta key={n} tom="primario">
              {rotuloNicho(n)}
            </Etiqueta>
          ))}
          {funis.slice(0, 2).map((x) => (
            <Etiqueta key={x}>{rotuloDaFaceta('funnel', x)}</Etiqueta>
          ))}
          {checkout ? <Etiqueta title="Checkout ou loja">{rotuloDaFaceta('checkout', checkout)}</Etiqueta> : null}
        </div>

        <div className="grid grid-cols-3 gap-2">
          <Numero rotulo="criativos" valor={formatNumber(o.creatives)} />
          <Numero rotulo="anunciantes" valor={formatNumber(o.advertisers)} />
          <Numero rotulo="anúncios no ar" valor={formatNumber(o.active_ads)} />
        </div>

        <div className="flex min-w-0 flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            {o.countries.length ? <CountryTags codes={o.countries} max={5} /> : null}
            {o.last_seen ? <span>vista {formatRelative(o.last_seen)}</span> : null}
          </div>
          <div className="flex flex-wrap items-center gap-1">
            {o.product ? (
              <Button asChild variant="ghost" size="sm">
                <Link to={`/produtos/${o.product.id}`}>
                  <Package weight="duotone" className="size-4" aria-hidden="true" />
                  Produto
                </Link>
              </Button>
            ) : o.landing?.final_url ? (
              <Button asChild variant="ghost" size="sm">
                <a href={o.landing.final_url} target="_blank" rel="noreferrer noopener">
                  <ArrowSquareOut weight="bold" className="size-4" aria-hidden="true" />
                  Página de venda
                </a>
              </Button>
            ) : null}
            {foco ? (
              <Button variant="outline" size="sm" onClick={() => onVerCriativos(foco)}>
                Ver criativos
                <ArrowRight weight="bold" className="size-4" aria-hidden="true" />
              </Button>
            ) : null}
          </div>
        </div>
      </div>
    </article>
  )
})

export function OfertasSensiveis({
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
  const { data, isPending, isError, error, isPlaceholderData, refetch } = useSensitiveOffers(filtrosParaApi(f, true))
  const temFiltro = temAlgumFiltro(f)
  const verCriativos = useCallback(
    (foco: FocoSensivel) => atualizar({ visao: 'criativos', foco, sort: '' }),
    [atualizar],
  )

  return (
    <Secao
      tom="faixa"
      className="min-w-0"
      titulo="Ofertas"
      descricao="Os criativos filtrados, juntos por produto ou pela página de venda."
      icone={<Package weight="duotone" size={18} />}
      contagem={
        data ? (
          <span className={isPlaceholderData ? 'opacity-60' : undefined}>
            {formatNumber(data.total)} {data.total === 1 ? 'oferta' : 'ofertas'}
          </span>
        ) : undefined
      }
    >
      <SkeletonSwap loading={isPending} skeleton={<EsqueletoDeLinhas count={6} rotulo="Carregando as ofertas…" />}>
        {() =>
          isError ? (
            <ErroDaVisao error={error} onRetry={() => void refetch()} oQue="a lista de ofertas" />
          ) : !data ? null : data.items.length === 0 ? (
            <EmptyState
              icon={Package}
              title={temFiltro ? 'Nenhuma oferta com esses filtros' : 'Ainda nenhuma oferta sensível'}
              description={
                temFiltro
                  ? 'Tente tirar algum filtro. Só entram aqui os criativos que têm produto ou página de venda.'
                  : 'As ofertas aparecem quando os criativos sensíveis têm o produto ou a página de venda identificados.'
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
                  {data.items.map((o) => (
                    <CartaoOferta key={o.key} o={o} onVerCriativos={verCriativos} />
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
    </Secao>
  )
}
