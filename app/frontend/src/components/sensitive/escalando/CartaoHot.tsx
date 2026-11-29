import { memo } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  ArrowSquareOut,
  CheckCircle,
  Lightning,
  ShieldWarning,
  TrendDown,
  TrendUp,
  VideoCamera,
  Warning,
} from '@phosphor-icons/react'
import { CountryTags } from '@/components/common/CountryTag'
import { CreativeThumb } from '@/components/creative/CreativeThumb'
import { Etiqueta, Numero } from '@/components/sensitive/Comuns'
import { SeloNaoModelar } from '@/components/sensitive/SensitiveBits'
import { Button } from '@/components/ui/button'
import { formatNumber, formatPrice } from '@/lib/format'
import { rotuloConceito, rotuloDaFaceta, rotuloNicho, type FocoSensivel } from '@/lib/sensitive'
import {
  focoDaOfertaHot,
  ROTULO_VELOCIDADE,
  TOM_VELOCIDADE,
  textoCrescimento,
  textoDelta72h,
  type HotOffer,
} from '@/lib/sensitiveHot'
import { cn } from '@/lib/utils'

/**
 * Cartão de uma oferta da visão "Escalando agora". Os números contam só o país escolhido; as
 * etiquetas de país no rodapé mostram onde mais a oferta roda.
 */

function Crescimento({ pct, delta }: { pct: number | null; delta: number }) {
  const texto = textoCrescimento(pct)
  const d72 = textoDelta72h(delta)
  const subindo = (pct ?? 0) > 0
  const caindo = (pct ?? 0) < 0
  return (
    <div className="min-w-0" title="Quanto os anúncios no ar cresceram nos últimos 7 dias (e a variação nas últimas 72 horas)">
      <p
        className={cn(
          'inline-flex items-center gap-0.5 text-sm font-semibold tabular-nums leading-tight',
          subindo ? 'text-success' : caindo ? 'text-danger' : undefined,
        )}
      >
        {subindo ? <TrendUp weight="bold" className="size-3.5" aria-hidden="true" /> : null}
        {caindo ? <TrendDown weight="bold" className="size-3.5" aria-hidden="true" /> : null}
        {texto ?? '—'}
      </p>
      <p className="truncate text-2xs text-muted-foreground">{d72 ? `7 dias · ${d72}` : 'crescimento 7 dias'}</p>
    </div>
  )
}

function SeloVelocidade({ o }: { o: HotOffer }) {
  const nota = Math.max(0, Math.min(100, Math.round(o.model_score)))
  return (
    <Etiqueta
      tom={TOM_VELOCIDADE[o.speed]}
      icone={<Lightning weight="fill" className="size-3" aria-hidden="true" />}
      title={`Chance de modelar e vender rápido: ${nota} de 100`}
      className="text-xs"
    >
      {ROTULO_VELOCIDADE[o.speed]} · {nota}
    </Etiqueta>
  )
}

function urlDaPaginaDeVenda(o: HotOffer): string | null {
  if (o.landing?.final_url) return o.landing.final_url
  const dominio = o.domain || o.landing?.domain || o.product?.domain
  return dominio ? `https://${dominio.replace(/^https?:\/\//, '')}` : null
}

export const CartaoHot = memo(function CartaoHot({
  o,
  pais,
  onVerCriativos,
}: {
  o: HotOffer
  /** País escolhido (os números do cartão são dele). */
  pais: string
  onVerCriativos: (foco: FocoSensivel) => void
}) {
  const outrosPaises = o.countries.filter((c) => c.toUpperCase() !== pais)
  const titulo = o.title?.trim() || o.domain || 'Oferta sem nome'
  const dominio = o.domain || o.landing?.domain || o.product?.domain || null
  const preco = typeof o.price_brl === 'number' ? formatPrice(o.price_brl, 'BRL') : null
  const foco = focoDaOfertaHot(o)
  const urlVenda = urlDaPaginaDeVenda(o)
  const checkout = o.checkout || o.landing?.checkout || o.product?.checkout || null
  const temVsl = o.has_vsl || !!o.landing?.vsl_player
  const funis = o.funnel_types.filter((x) => x !== 'vsl')
  const nichos = o.niches.length ? o.niches : o.niche ? [o.niche] : []
  const etiquetas = [
    ...o.concepts.map((c) => ({ chave: `c:${c}`, texto: rotuloConceito(c) })),
    ...o.hooks.map((h) => ({ chave: `h:${h}`, texto: rotuloDaFaceta('hook', h) })),
  ].slice(0, 6)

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
          <div className="flex shrink-0 items-center gap-2">
            {preco ? (
              <p className="text-sm font-semibold tabular-nums" title="Preço em reais">
                {preco}
              </p>
            ) : null}
            <SeloVelocidade o={o} />
          </div>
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
          {nichos.slice(0, 2).map((n) => (
            <Etiqueta key={n} tom="primario">
              {rotuloNicho(n)}
            </Etiqueta>
          ))}
          {temVsl ? (
            <Etiqueta
              tom="info"
              icone={<VideoCamera weight="bold" className="size-3" aria-hidden="true" />}
              title={o.landing?.vsl_player ? `Vídeo de vendas (${o.landing.vsl_player})` : 'Vídeo de vendas'}
            >
              VSL
            </Etiqueta>
          ) : null}
          {funis.slice(0, 2).map((x) => (
            <Etiqueta key={x} title="Tipo de funil">
              {rotuloDaFaceta('funnel', x)}
            </Etiqueta>
          ))}
          {checkout ? <Etiqueta title="Checkout ou loja">{rotuloDaFaceta('checkout', checkout)}</Etiqueta> : null}
        </div>

        <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
          <Numero rotulo="anúncios no ar" valor={formatNumber(o.active_ads)} />
          <Numero rotulo="criativos" valor={formatNumber(o.creatives)} />
          <Numero rotulo="anunciantes" valor={formatNumber(o.advertisers)} />
          <Numero rotulo="novos em 7 dias" valor={formatNumber(o.new_creatives_7d)} />
          <Crescimento pct={o.growth_7d_pct} delta={o.growth_72h_delta} />
          <Numero
            rotulo={o.days_active === 1 ? 'dia no ar' : 'dias no ar'}
            valor={formatNumber(o.days_active)}
            title="Dias desde o primeiro criativo visto neste país"
          />
        </div>

        {etiquetas.length ? (
          <div className="flex min-w-0 flex-wrap gap-1" aria-label="Conceitos e ganchos">
            {etiquetas.map((e) => (
              <Etiqueta key={e.chave}>{e.texto}</Etiqueta>
            ))}
          </div>
        ) : null}

        {o.reasons.length || o.warnings.length ? (
          <ul className="grid gap-0.5 text-xs">
            {o.reasons.slice(0, 3).map((r) => (
              <li key={`r:${r}`} className="flex items-start gap-1.5 text-success">
                <CheckCircle weight="fill" className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                <span className="text-foreground">{r}</span>
              </li>
            ))}
            {o.warnings.slice(0, 3).map((w) => (
              <li key={`w:${w}`} className="flex items-start gap-1.5 text-warning">
                <Warning weight="fill" className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                <span className="text-foreground">{w}</span>
              </li>
            ))}
          </ul>
        ) : null}

        <div className="flex min-w-0 flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            {outrosPaises.length ? (
              <>
                <span>também roda em</span>
                <CountryTags codes={outrosPaises} max={6} />
              </>
            ) : null}
          </div>
          <div className="flex flex-wrap items-center gap-1">
            {urlVenda ? (
              <Button asChild variant="ghost" size="sm">
                <a href={urlVenda} target="_blank" rel="noreferrer noopener">
                  <ArrowSquareOut weight="bold" className="size-4" aria-hidden="true" />
                  Abrir página de venda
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
