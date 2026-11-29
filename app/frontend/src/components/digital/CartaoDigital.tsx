import { memo, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  ArrowSquareOut,
  BookOpenText,
  CheckCircle,
  Lightning,
  TrendUp,
  VideoCamera,
  Warning,
} from '@phosphor-icons/react'
import { CreativeThumb } from '@/components/creative/CreativeThumb'
import { Etiqueta, Numero } from '@/components/sensitive/Comuns'
import { Button } from '@/components/ui/button'
import {
  DICA_ORIGEM,
  DICA_VELOCIDADE,
  linkDosAnuncios,
  ROTULO_ORIGEM,
  ROTULO_VELOCIDADE,
  rotuloFormato,
  rotuloPlataforma,
  tituloDaOfertaDigital,
  TOM_VELOCIDADE,
  type DigitalOffer,
} from '@/lib/digital'
import { formatNumber, formatPercent, formatPrice, languageName } from '@/lib/format'
import { rotuloNicho } from '@/lib/sensitive'
import { cn } from '@/lib/utils'

/**
 * Cartão de uma oferta digital (ou de um ângulo que vira ebook) no país escolhido: velocidade
 * para modelar, números do anúncio, ideia de ebook, motivos e alertas. Ver [[plano-v7-escalando-e-digitais]].
 */

function Crescimento({ pct }: { pct: number | null }) {
  if (pct === null || Number.isNaN(pct)) return <>—</>
  const sinal = pct > 0 ? '+' : ''
  return (
    <span className={cn(pct > 0 ? 'text-success' : pct < 0 ? 'text-perigo' : undefined)}>
      {sinal}
      {formatPercent(pct)}
    </span>
  )
}

function ListaCurta({
  itens,
  tom,
  rotulo,
}: {
  itens: string[]
  tom: 'bom' | 'alerta'
  rotulo: string
}) {
  if (!itens.length) return null
  const Icone = tom === 'bom' ? CheckCircle : Warning
  return (
    <ul aria-label={rotulo} className="grid gap-1 text-xs">
      {itens.slice(0, 3).map((t) => (
        <li key={t} className="flex min-w-0 items-start gap-1.5">
          <Icone
            weight="fill"
            className={cn('mt-px size-3.5 shrink-0', tom === 'bom' ? 'text-success' : 'text-warning')}
            aria-hidden="true"
          />
          <span className={cn('min-w-0', tom === 'bom' ? 'text-foreground' : 'text-muted-foreground')}>{t}</span>
        </li>
      ))}
    </ul>
  )
}

function SeloVelocidade({ o }: { o: DigitalOffer }) {
  const nota = Math.round(o.model_score)
  return (
    <Etiqueta
      tom={TOM_VELOCIDADE[o.speed]}
      icone={<Lightning weight="fill" className="size-3" aria-hidden="true" />}
      title={`${DICA_VELOCIDADE[o.speed]} Nota para modelar: ${nota} de 100.`}
      className="text-xs"
    >
      {ROTULO_VELOCIDADE[o.speed]} · {nota}
    </Etiqueta>
  )
}

function Preco({ o }: { o: DigitalOffer }): ReactNode {
  const emReais = typeof o.price_brl === 'number' ? formatPrice(o.price_brl, 'BRL') : null
  const original =
    typeof o.price === 'number' && o.currency && o.currency.toUpperCase() !== 'BRL'
      ? formatPrice(o.price, o.currency)
      : null
  if (!emReais && !original) return null
  return (
    <div className="shrink-0 text-right" title="Preço da oferta (em reais, pela cotação do dia)">
      {emReais ? <p className="text-sm font-semibold tabular-nums">{emReais}</p> : null}
      {original ? <p className="text-2xs tabular-nums text-muted-foreground">{original}</p> : null}
    </div>
  )
}

export const CartaoDigital = memo(function CartaoDigital({ o, pais }: { o: DigitalOffer; pais: string }) {
  const titulo = tituloDaOfertaDigital(o)
  const dominio = o.domain || o.product?.domain || o.landing?.domain || null
  const anuncios = linkDosAnuncios(o, pais)
  const paginaDeVenda = o.landing?.final_url || null
  const ehAnunciante = o.key.startsWith('g:')
  const plataforma = o.platform || o.checkout || o.landing?.checkout || null
  const temVsl = o.has_vsl || !!o.landing?.vsl_player

  return (
    <article className="flex h-full min-w-0 flex-col gap-3 rounded-lg border bg-card p-3 shadow-sm">
      <div className="flex min-w-0 gap-3">
        <div className="w-20 shrink-0">
          {o.top_creative_id ? (
            <Link
              to={`/criativos/${o.top_creative_id}`}
              className="block rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label={`Abrir o criativo com mais anúncios de ${titulo}`}
            >
              <CreativeThumb src={o.thumb_url} format={null} alt="" creativeId={o.top_creative_id} />
            </Link>
          ) : (
            <CreativeThumb src={o.thumb_url} format={null} alt="" />
          )}
        </div>
        <div className="grid min-w-0 flex-1 content-start gap-1.5">
          <div className="flex min-w-0 items-start justify-between gap-2">
            <div className="min-w-0">
              <h3 className="line-clamp-2 text-sm font-semibold leading-snug text-balance" title={titulo}>
                {titulo}
              </h3>
              {dominio ? <p className="truncate text-xs text-muted-foreground">{dominio}</p> : null}
            </div>
            <Preco o={o} />
          </div>
          <div className="flex min-w-0 flex-wrap items-center gap-1">
            <SeloVelocidade o={o} />
            <Etiqueta tom="primario" title={DICA_ORIGEM[o.origin]}>
              {ROTULO_ORIGEM[o.origin]}
            </Etiqueta>
          </div>
        </div>
      </div>

      <div className="flex min-w-0 flex-wrap items-center gap-1">
        <Etiqueta tom="info" icone={<BookOpenText weight="bold" className="size-3" aria-hidden="true" />} title="Formato">
          {rotuloFormato(o.format)}
        </Etiqueta>
        {o.niche ? <Etiqueta title="Nicho">{rotuloNicho(o.niche)}</Etiqueta> : null}
        {plataforma ? <Etiqueta title="Plataforma de venda">{rotuloPlataforma(plataforma)}</Etiqueta> : null}
        {o.lang ? <Etiqueta title="Idioma do anúncio">{languageName(o.lang)}</Etiqueta> : null}
        {temVsl ? (
          <Etiqueta
            tom="info"
            icone={<VideoCamera weight="bold" className="size-3" aria-hidden="true" />}
            title={o.landing?.vsl_player ? `Vídeo de vendas (${o.landing.vsl_player})` : 'Vídeo de vendas'}
          >
            VSL
          </Etiqueta>
        ) : null}
      </div>

      <div className="grid grid-cols-3 gap-2">
        <Numero rotulo="anúncios no ar" valor={formatNumber(o.active_ads)} />
        <Numero rotulo="criativos" valor={formatNumber(o.creatives)} />
        <Numero rotulo="anunciantes" valor={formatNumber(o.advertisers)} />
        <Numero rotulo="novos em 7 dias" valor={formatNumber(o.new_creatives_7d)} title="Criativos novos nos últimos 7 dias" />
        <Numero
          rotulo="crescimento 7 dias"
          valor={
            <span className="inline-flex items-center gap-1">
              {o.growth_7d_pct !== null && o.growth_7d_pct > 0 ? (
                <TrendUp weight="bold" className="size-3.5 text-success" aria-hidden="true" />
              ) : null}
              <Crescimento pct={o.growth_7d_pct} />
            </span>
          }
          title="Quanto os anúncios cresceram na última semana"
        />
        <Numero rotulo="dias no ar" valor={formatNumber(o.days_active)} />
      </div>

      {o.ebook_idea ? (
        <div className="rounded-md border border-primary/30 bg-primary/10 p-2">
          <p className="text-2xs font-semibold uppercase tracking-wide text-primary">Ideia de ebook</p>
          <p className="text-sm font-medium leading-snug text-foreground">{o.ebook_idea}</p>
        </div>
      ) : null}

      {o.hook ? (
        <p className="line-clamp-3 text-xs italic text-muted-foreground" title={o.hook}>
          “{o.hook}”
        </p>
      ) : null}

      <ListaCurta itens={o.reasons} tom="bom" rotulo="Por que vale a pena" />
      <ListaCurta itens={o.warnings} tom="alerta" rotulo="Cuidados" />

      <div className="mt-auto flex min-w-0 flex-wrap items-center justify-end gap-1 pt-1">
        {ehAnunciante && o.page ? (
          <Button asChild variant="ghost" size="sm">
            <Link to={`/paginas/${o.page.id}`} title={o.page.name}>
              Anunciante
            </Link>
          </Button>
        ) : null}
        {paginaDeVenda ? (
          <Button asChild variant="ghost" size="sm">
            <a href={paginaDeVenda} target="_blank" rel="noreferrer noopener">
              <ArrowSquareOut weight="bold" className="size-4" aria-hidden="true" />
              Abrir página de venda
              <span className="sr-only"> (abre em nova aba)</span>
            </a>
          </Button>
        ) : null}
        {anuncios ? (
          <Button asChild variant="outline" size="sm">
            <Link to={anuncios}>
              Ver anúncios
              <ArrowRight weight="bold" className="size-4" aria-hidden="true" />
            </Link>
          </Button>
        ) : null}
      </div>
    </article>
  )
})
