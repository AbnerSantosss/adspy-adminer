import { memo, type MouseEvent, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  ArrowSquareOut,
  CircleNotch,
  Eye,
  FilmStrip,
  Play,
  ShieldWarning,
  ThumbsUp,
  TrendUp,
} from '@phosphor-icons/react'
import { CountryTags } from '@/components/common/CountryTag'
import { CategoryTag, OpportunityChip } from '@/components/opportunity/OpportunityChip'
import { SkeletonBlock } from '@/components/common/Skeleton'
import { BadgeSelo } from './BadgeSelo'
import { Checkbox } from '@/components/ui/checkbox'
import { CreativeMenu, FavoriteButton } from './CreativeActions'
import { CreativeThumb } from './CreativeThumb'
import { ScoreBar } from './ScoreBar'
import { SeloVeredito } from './SeloVeredito'
import { useArchiveVideo } from '@/hooks/useArchiveVideo'
import { useAdvertiserSheet } from '@/lib/advertiserSheet'
import { textoDeCrescimento } from '@/lib/crescimento'
import { countryName, formatCompact, formatDayMonth, formatMoney, formatNumber, SEM_DADO } from '@/lib/format'
import { nomeDaCategoria } from '@/lib/categories'
import { infoDaBanda } from '@/lib/products'
import { Shimmer, SwapText } from '@/lib/motion'
import type { CreativeListItem, FunnelTagsData } from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * Proporção da miniatura dentro do cartão. O esqueleto de carregamento usa a mesma, para a grade
 * não "pular" quando os dados chegam.
 */
const PROPORCAO_DA_MINIATURA = 'aspect-[4/4.1]'

/**
 * O navegador só desenha os cartões que estão perto da área visível; os outros guardam o lugar
 * com a altura estimada (e depois com a altura real, por causa do `auto`).
 */
const DESENHO_SOB_DEMANDA = '[content-visibility:auto] [contain-intrinsic-size:auto_620px]'

/** Domínio de um endereço, sem o www. null se o endereço não for válido. */
function dominioDe(url: string | null | undefined): string | null {
  if (!url) return null
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return null
  }
}

/** Um número-chave: valor em destaque e o nome embaixo. Sem valor, um traço com a explicação. */
function Numero({ valor, rotulo, ajuda }: { valor: ReactNode | null; rotulo: string; ajuda?: string }) {
  const semDado = valor === null
  return (
    <div className="flex min-w-0 flex-col-reverse" title={semDado ? `${rotulo}: ${SEM_DADO}` : ajuda}>
      <dt className="truncate text-2xs text-muted-foreground">{rotulo}</dt>
      <dd
        className={cn(
          'truncate text-sm font-semibold leading-5 tabular-nums',
          semDado ? 'text-muted-foreground/70' : 'text-foreground',
        )}
      >
        {semDado ? (
          <>
            <span aria-hidden="true">—</span>
            <span className="sr-only">{SEM_DADO}</span>
          </>
        ) : (
          valor
        )}
      </dd>
    </div>
  )
}

/**
 * Etiquetas do funil em versão leve: mesmo conteúdo de `FunnelTags`, mas com a explicação no
 * `title` do navegador em vez de uma janelinha por etiqueta (eram até 5 por cartão na grade).
 */
function etiquetasDoFunil(funnel: FunnelTagsData | null | undefined, checkoutDoProduto: string | null | undefined) {
  const checkout = funnel?.checkout ?? checkoutDoProduto ?? null
  const itens: { texto: string; ajuda: string }[] = []
  if (checkout) itens.push({ texto: checkout, ajuda: `Checkout (onde a compra é feita): ${checkout}` })
  if (funnel?.info_platform)
    itens.push({ texto: funnel.info_platform, ajuda: `Plataforma de infoproduto: ${funnel.info_platform}` })
  if (funnel?.store_platform)
    itens.push({ texto: funnel.store_platform, ajuda: `Plataforma da loja: ${funnel.store_platform}` })
  if (funnel?.vsl_player)
    itens.push({ texto: `Vídeo: ${funnel.vsl_player}`, ajuda: `Player do vídeo de vendas: ${funnel.vsl_player}` })
  return itens
}

/**
 * Play da miniatura. Vídeo já baixado: abre o dossiê tocando. Ainda não baixado: pede o download
 * (só no clique, nunca ao passar o mouse), mostra "Baixando…" e avisa "Vídeo pronto" quando chegar.
 * Fica dentro do link do cartão, por isso o clique não deixa o link navegar.
 */
function VideoPlayButton({ creative: c }: { creative: CreativeListItem }) {
  const navigate = useNavigate()
  const destino = `/criativos/${c.id}?play=1`
  const video = useArchiveVideo(c.id, { label: 'Assistir', onClick: () => navigate(destino) })
  const baixado = c.has_video === true || c.media_status === 'full' || video.baixou

  function aoClicar(e: MouseEvent<HTMLButtonElement>) {
    e.preventDefault()
    e.stopPropagation()
    if (baixado) navigate(destino)
    else void video.baixar(c.media_status)
  }

  const rotulo = video.baixando
    ? 'Baixando o vídeo…'
    : baixado
      ? 'Assistir o vídeo'
      : c.media_status === 'failed'
        ? 'Tentar baixar o vídeo de novo e assistir'
        : 'Baixar e assistir o vídeo'

  return (
    <span className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center gap-2">
      <button
        type="button"
        onClick={aoClicar}
        aria-label={rotulo}
        aria-busy={video.baixando}
        title={rotulo}
        className={cn(
          'pointer-events-auto flex size-12 items-center justify-center rounded-full bg-black/80 text-white shadow-md ring-2 ring-white/90 transition',
          'hover:scale-105 hover:bg-black focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-black/60',
          'toque:size-14',
          video.baixando && 'cursor-progress bg-black/75 hover:scale-100',
        )}
      >
        {video.baixando ? (
          <CircleNotch weight="bold" className="size-5 motion-safe:animate-spin" aria-hidden="true" />
        ) : (
          <Play weight="fill" className="size-5 translate-x-0.5" aria-hidden="true" />
        )}
      </button>
      {video.baixando ? (
        <span className="relative overflow-hidden rounded-full bg-black/75 px-2 py-0.5 text-2xs font-medium text-white" aria-hidden="true">
          {/* Varredura só enquanto o vídeo baixa de fato (some junto com a pílula). */}
          <Shimmer active />
          Baixando…
        </span>
      ) : null}
    </span>
  )
}

interface CreativeCardProps {
  creative: CreativeListItem
  /** Quando informado, o cartão mostra uma caixa de seleção (ações em lote). */
  selected?: boolean
  onToggleSelect?: () => void
  /**
   * Igual a `onToggleSelect`, mas recebe o número do criativo. Passe uma função estável
   * (`useCallback`) para que marcar um cartão não redesenhe todos os outros da grade.
   */
  onToggleSelectId?: (id: number) => void
  /** Faixa extra no pé do cartão (a aba Para modelar põe a nota de modelagem aqui). */
  footer?: ReactNode
}

/**
 * Cartão de criativo em três níveis:
 * 1. principal: selo, miniatura e nota;
 * 2. secundário: página/produto e quatro números-chave em uma linha;
 * 3. terciário (discreto): texto do anúncio, crescimento, alcance, funil, produto e página de venda.
 */
function CreativeCardBase({
  creative: c,
  selected = false,
  onToggleSelect,
  onToggleSelectId,
  footer,
}: CreativeCardProps) {
  const texto = c.body_text || c.title || ''
  const pausadoEm = c.ended_at ?? c.last_seen_at ?? null
  const paises = c.countries ?? []
  const produto = c.product
  const crescimento = textoDeCrescimento(c)
  const curtidas = c.page?.like_count
  const dominio = dominioDe(c.landing_url) ?? produto?.domain ?? null
  const variosPrecos = !!c.price_note
  const selecionavel = !!(onToggleSelect || onToggleSelectId)
  const pagina = c.page
  const nomeDaPagina = pagina?.name ?? 'Página desconhecida'
  const abrirAnunciante = useAdvertiserSheet()
  const etiquetas = etiquetasDoFunil(c.funnel, produto?.checkout)
  const ehVideo = (c.display_format ?? '').toLowerCase() === 'video' || c.has_video === true
  const temperatura =
    produto && produto.temperature !== null && produto.temperature !== undefined && !Number.isNaN(produto.temperature)
      ? Math.max(0, Math.min(100, produto.temperature))
      : null
  const faixa = temperatura === null ? null : infoDaBanda(null, temperatura)
  const preco = !produto
    ? null
    : variosPrecos
      ? 'vários preços'
      : produto.price !== null && produto.price !== undefined
        ? formatMoney(produto.price, produto.currency)
        : null
  const temAlcance = !!crescimento || !!c.impressions_text || typeof curtidas === 'number'
  const temProduto = temperatura !== null || !!preco
  const categoria = nomeDaCategoria(c.category)
  const oportunidade = typeof c.opportunity === 'number' ? c.opportunity : null
  // Nas grades comuns só o alerta aparece ("com cuidado" e "não modelar"); quem passa um pé
  // próprio (Para modelar, nichos sensíveis) mostra o veredito lá, nos três níveis.
  const vereditoNoCartao = !footer && !!c.verdict && c.verdict.level !== 'pode'

  return (
    <div
      className={cn(
        'creative-card cartao-elevavel relative flex h-full flex-col rounded-2xl border bg-card shadow-sm hover:border-primary/60',
        DESENHO_SOB_DEMANDA,
        selected && 'border-primary ring-1 ring-primary',
      )}
    >
      <Link
        to={`/criativos/${c.id}`}
        className="group flex flex-1 flex-col gap-2.5 rounded-2xl p-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {/* Nível 1: selo, miniatura e nota */}
        <div className={cn('flex min-h-8 flex-wrap items-center gap-x-2 gap-y-0.5 pr-[4.5rem]', selecionavel && 'pl-7')}>
          {c.badge ? (
            // O selo troca (ex.: Testando → Escalando num refetch) com saída e entrada curtas; ao montar, não anima.
            <SwapText value={c.badge}>
              <BadgeSelo
                badge={c.badge}
                days={c.days_active}
                variations={c.active_ads}
                rule={c.score_breakdown?.badge_rule}
              />
            </SwapText>
          ) : (
            <span className="text-xs text-muted-foreground">Sem selo ainda</span>
          )}
          {c.not_champion ? (
            <span className="text-2xs text-muted-foreground" title="Você marcou este criativo como não campeão">
              não é campeão
            </span>
          ) : null}
        </div>

        <div className="relative">
          <CreativeThumb
            src={c.thumb_url}
            creativeId={c.id}
            format={c.display_format}
            alt={texto ? texto.slice(0, 80) : `Criativo ${c.id}`}
            muted={!c.is_active}
            className={cn('creative-thumb', PROPORCAO_DA_MINIATURA)}
            hidePlay={ehVideo}
          />
          {ehVideo ? <VideoPlayButton creative={c} /> : null}
          {c.has_video ? (
            <span
              className="absolute bottom-2 right-2 flex size-6 items-center justify-center rounded-full bg-black/70 text-white"
              title="Vídeo guardado no seu computador"
            >
              <FilmStrip weight="regular" className="size-3.5" aria-label="Vídeo guardado no seu computador" />
            </span>
          ) : null}
          {!c.is_active ? (
            <span className="absolute bottom-2 left-2 rounded bg-black/70 px-1.5 py-0.5 text-2xs font-medium text-white">
              {pausadoEm ? `Pausado em ${formatDayMonth(pausadoEm)}` : 'Pausado'}
            </span>
          ) : null}
        </div>

        <ScoreBar
          size="md"
          score={c.score}
          creativeId={c.id}
          breakdown={c.score_breakdown}
          confidence={c.confidence}
        />

        {/* Nível 2: quem anuncia, o produto e os números-chave */}
        <div className="min-w-0">
          <p className="flex min-w-0 items-center gap-1.5 text-sm font-medium leading-5">
            <span
              className={cn('size-1.5 shrink-0 rounded-full', c.is_active ? 'bg-success' : 'bg-muted-foreground/50')}
              title={c.is_active ? 'Anúncio ativo' : 'Anúncio pausado'}
              aria-hidden="true"
            />
            {pagina ? (
              // Fica dentro do link do cartão, por isso o clique não deixa o link navegar.
              <button
                type="button"
                title={`Ver mais anúncios de ${nomeDaPagina}`}
                onClick={(e) => {
                  e.preventDefault()
                  e.stopPropagation()
                  abrirAnunciante({ id: pagina.id, name: pagina.name })
                }}
                className="min-w-0 truncate rounded-sm text-left underline-offset-2 transition-colors duration-rapida ease-saida hover:text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {nomeDaPagina}
              </button>
            ) : (
              <span className="truncate" title={nomeDaPagina}>
                {nomeDaPagina}
              </span>
            )}
            <span className="sr-only">{c.is_active ? '(anúncio ativo)' : '(anúncio pausado)'}</span>
          </p>
          {produto?.title ? (
            <p className="truncate text-xs text-muted-foreground" title={`Produto: ${produto.title}`}>
              {produto.title}
            </p>
          ) : null}
        </div>

        <dl className="grid grid-cols-4 gap-2">
          <Numero
            valor={c.days_active === null || c.days_active === undefined ? null : formatNumber(c.days_active)}
            rotulo={c.days_active === 1 ? 'dia' : 'dias'}
            ajuda="Dias com o anúncio no ar"
          />
          <Numero
            valor={c.active_ads === null || c.active_ads === undefined ? null : formatNumber(c.active_ads)}
            rotulo={c.active_ads === 1 ? 'variação' : 'variações'}
            ajuda="Variações deste criativo rodando agora"
          />
          <Numero
            valor={c.replicas === null || c.replicas === undefined ? null : formatNumber(c.replicas)}
            rotulo={c.replicas === 1 ? 'página' : 'páginas'}
            ajuda="Páginas diferentes usando este criativo"
          />
          <Numero
            valor={
              paises.length ? <CountryTags codes={paises} max={2} className="align-middle font-semibold" /> : null
            }
            rotulo={paises.length === 1 ? 'país' : 'países'}
            ajuda={paises.map(countryName).join(', ')}
          />
        </dl>

        {/* Nível 3: o resto, discreto. O dossiê mostra tudo isto por extenso. */}
        <div className="mt-auto flex flex-col gap-1.5 border-t border-border/60 pt-2 text-2xs text-muted-foreground">
          <p className="line-clamp-1 text-xs" title={texto || undefined}>
            {texto || 'Anúncio sem texto'}
          </p>

          {temAlcance ? (
            <p className="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-0.5">
              {crescimento ? (
                <span className="inline-flex items-center gap-1 font-medium text-success">
                  <TrendUp weight="regular" className="size-3.5 shrink-0" aria-hidden="true" />
                  {crescimento}
                </span>
              ) : null}
              {c.impressions_text ? (
                <span
                  className="inline-flex items-center gap-1"
                  title="Faixa de impressões publicada pela Meta. Não é estimativa do sistema."
                >
                  <Eye weight="regular" className="size-3.5 shrink-0" aria-hidden="true" />
                  {c.impressions_text} impressões
                </span>
              ) : null}
              {typeof curtidas === 'number' ? (
                <span className="inline-flex items-center gap-1" title="Curtidas da página que anuncia">
                  <ThumbsUp weight="regular" className="size-3.5 shrink-0" aria-hidden="true" />
                  {formatCompact(curtidas)}
                </span>
              ) : null}
            </p>
          ) : null}

          {categoria || oportunidade !== null || vereditoNoCartao ? (
            <p className="flex min-w-0 flex-wrap items-center gap-1">
              {vereditoNoCartao ? <SeloVeredito veredito={c.verdict} /> : null}
              <OpportunityChip value={oportunidade} />
              <CategoryTag label={categoria} />
            </p>
          ) : null}

          {etiquetas.length || c.funnel?.cloaker_suspect ? (
            <p className="flex min-w-0 flex-wrap items-center gap-1">
              {etiquetas.map((e) => (
                <span
                  key={e.texto}
                  title={e.ajuda}
                  className="max-w-full truncate rounded-full border bg-muted/40 px-1.5 leading-4"
                >
                  {e.texto}
                </span>
              ))}
              {c.funnel?.cloaker_suspect ? (
                <span
                  title="A página que o robô viu pode ser diferente da que o público vê. Confira abrindo o link do anúncio."
                  className="inline-flex items-center gap-1 rounded-full border border-perigo/40 bg-perigo/10 px-1.5 font-medium leading-4 text-perigo"
                >
                  <ShieldWarning weight="bold" className="size-3 shrink-0" aria-hidden="true" />
                  Suspeita de cloaker
                </span>
              ) : null}
            </p>
          ) : null}

          {temProduto ? (
            <p className="flex min-w-0 items-center gap-1.5">
              <span className="shrink-0">Produto</span>
              {temperatura !== null && faixa ? (
                <span
                  className={cn('shrink-0 font-semibold tabular-nums', faixa.text)}
                  title={`Temperatura do produto: ${Math.round(temperatura)} °C (${faixa.label}). A decomposição está na página do produto.`}
                >
                  {formatNumber(Math.round(temperatura))} °C
                </span>
              ) : null}
              {preco ? (
                <span className="truncate" title={variosPrecos ? (c.price_note ?? undefined) : 'Preço na página de venda'}>
                  {temperatura !== null ? '· ' : ''}
                  {preco}
                </span>
              ) : null}
            </p>
          ) : null}
        </div>
      </Link>
      {c.landing_url ? (
        <a
          href={c.landing_url}
          target="_blank"
          rel="noopener noreferrer"
          title={`Abrir a página de venda em outra aba: ${c.landing_url}`}
          className="tap-44 mx-3 mb-2 inline-flex min-w-0 items-center gap-1.5 rounded-md text-xs text-muted-foreground hover:text-foreground hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ArrowSquareOut weight="regular" className="size-3.5 shrink-0" aria-hidden="true" />
          <span className="truncate">{dominio ?? 'Abrir página de venda'}</span>
        </a>
      ) : dominio ? (
        <span className="mx-3 mb-3 truncate text-xs text-muted-foreground">{dominio}</span>
      ) : null}
      {footer}
      {selecionavel ? (
        <div className="absolute left-3 top-[1.125rem]">
          <Checkbox
            checked={selected}
            onChange={() => {
              onToggleSelectId?.(c.id)
              onToggleSelect?.()
            }}
            aria-label={`Selecionar o criativo ${c.id}`}
            className="size-5"
          />
        </div>
      ) : null}
      <div className="creative-card-actions absolute right-2 top-3 flex items-center">
        <FavoriteButton id={c.id} favorite={c.favorite} />
        <CreativeMenu id={c.id} notChampion={!!c.not_champion} page={pagina} />
      </div>
    </div>
  )
}

/**
 * Memorizado: com `creative` vindo do cache e `onToggleSelectId` estável, marcar um cartão ou
 * digitar num filtro não redesenha os outros cartões da grade.
 */
export const CreativeCard = memo(CreativeCardBase)

/**
 * Esqueleto com as mesmas faixas e a mesma proporção de miniatura do cartão real (variante `video`
 * do `SkeletonBlock`, que usa a mesma `aspect-[4/4.1]` de PROPORCAO_DA_MINIATURA).
 */
export function CreativeCardSkeletonGrid({ count = 12 }: { count?: number }) {
  return <SkeletonBlock variant="video" count={count} label="Carregando os criativos…" />
}
