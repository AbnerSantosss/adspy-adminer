import { useCallback, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { useMutation } from '@tanstack/react-query'
import {
  ArrowLeft,
  ArrowSquareOut,
  CardsThree,
  ChartLineUp,
  Export,
  FolderPlus,
  MagnifyingGlass,
  Megaphone,
  PencilSimpleLine,
  Storefront,
} from '@phosphor-icons/react'
import { toast } from 'sonner'
import { COR_ANUNCIOS, SeriesChart } from '@/components/charts/SeriesChart'
import { CopyButton } from '@/components/common/CopyButton'
import { CountryTags } from '@/components/common/CountryTag'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { PathsDialog } from '@/components/common/PathsDialog'
import { Skeleton } from '@/components/common/Skeleton'
import { AnatomyTab } from '@/components/creative/AnatomyTab'
import { BadgeSelo } from '@/components/creative/BadgeSelo'
import { BriefDialog } from '@/components/creative/BriefDialog'
import { BriefsTab } from '@/components/creative/BriefsTab'
import { CollectionPicker } from '@/components/creative/CollectionPicker'
import { CompactCreativeCard } from '@/components/creative/CompactCreativeCard'
import { CompetitorCreatives } from '@/components/creative/CompetitorCreatives'
import { FavoriteButton, SendToPipelineButton } from '@/components/creative/CreativeActions'
import { CreativePlayer, type CreativePlayerHandle } from '@/components/creative/CreativePlayer'
import { LandingSummary } from '@/components/creative/LandingSummary'
import { ReachCard } from '@/components/creative/ReachCard'
import { ScoreBar } from '@/components/creative/ScoreBar'
import { ScoreBreakdown } from '@/components/creative/ScoreBreakdown'
import { TranscriptTab } from '@/components/creative/TranscriptTab'
import { TraduzirAdaptar } from '@/components/opportunity/TraduzirAdaptar'
import { FunnelPanel } from '@/components/product/FunnelPanel'
import { BlocoSensivel } from '@/components/sensitive/BlocoSensivel'
import { BotaoRoteiroConforme } from '@/components/sensitive/RoteiroConforme'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAiStatus } from '@/hooks/useAiStatus'
import { useCreativeAi } from '@/hooks/useCreativeAi'
import { useCreativeMedia } from '@/hooks/useCreativeMedia'
import { useCreative } from '@/hooks/useCreatives'
import { useScrollFade } from '@/hooks/useScrollFade'
import { ApiError, apiJson } from '@/lib/api'
import { nomeDoProduto } from '@/lib/products'
import { formatDate, formatName, formatNumber, SEM_DADO } from '@/lib/format'
import { SELOS } from '@/lib/selos'
import { useAdvertiserSheet } from '@/lib/advertiserSheet'
import { motivosNaoModelar } from '@/lib/sensitive'
import type { AdItem, CreativeListItem } from '@/lib/types'
import { Reveal } from '@/lib/motion'
import { cn } from '@/lib/utils'

/** Contagem curta para a aba: até 99 o número, acima disso "99+" (cabe na largura de dois dígitos e um sinal). */
function contagemCurta(n: number): string {
  return n > 99 ? '99+' : String(n)
}

/**
 * Moldura e grade do dossiê, usadas tanto no esqueleto de carregamento quanto no conteúdo, para
 * que a tela não "pule" quando os dados chegam. Abaixo de 1180 px as colunas empilham.
 * De 1180 a 1279 px são duas colunas (260 / resto) e a página rola: o anúncio fica preso à
 * esquerda e, à direita, vêm as ações, o centro e os criativos do concorrente, nessa ordem.
 * A partir de 1280 px são três colunas com a altura travada na tela, cada uma rolando por dentro
 * (260/resto/280, e 300/resto/320 a partir de 1536).
 */
const MOLDURA_DO_DOSSIE = 'flex flex-col gap-3 xl:h-full xl:min-h-0'
const GRADE_DO_DOSSIE =
  'grid gap-4 min-[1180px]:grid-cols-[260px_minmax(0,1fr)] xl:min-h-0 xl:flex-1 xl:grid-cols-[260px_minmax(0,1fr)_280px] 2xl:grid-cols-[300px_minmax(0,1fr)_320px]'

/**
 * Faixa de duas colunas (1180 a 1279 px): a coluna do anúncio ocupa as três linhas da direita e
 * fica presa no topo enquanto a página rola, para o vídeo continuar à vista ao ler as abas. O
 * limite de altura desconta a barra do topo e as margens da área principal (7rem).
 */
const ANUNCIO_PRESO =
  'min-[1180px]:sticky min-[1180px]:top-0 min-[1180px]:row-span-3 min-[1180px]:max-h-[calc(100dvh-7rem)] min-[1180px]:self-start min-[1180px]:overflow-y-auto min-[1180px]:pr-2 xl:static xl:row-span-1 xl:max-h-none xl:min-h-0 xl:self-auto'

/** Atalho estreito da coluna esquerda (cerca de 100 px): o rótulo quebra em duas linhas em vez de estourar. */
const ATALHO_ESTREITO = 'h-auto min-h-8 w-full justify-center whitespace-normal px-1 py-1 text-2xs leading-tight'

/** Bloco pequeno "rótulo em cima, valor embaixo" da faixa de números do dossiê. */
function Numero({ rotulo, children, title }: { rotulo: string; children: React.ReactNode; title?: string }) {
  return (
    <div className="min-w-0 rounded-md border bg-card px-2.5 py-1.5" title={title}>
      <dt className="truncate text-2xs uppercase tracking-wide text-muted-foreground">{rotulo}</dt>
      <dd className="truncate text-sm font-semibold">{children}</dd>
    </div>
  )
}

function Grade({
  itens,
  vazio,
  mesmaPagina,
}: {
  itens: CreativeListItem[]
  vazio: string
  mesmaPagina?: boolean
}) {
  if (itens.length === 0) return <EmptyState title="Nada por aqui" description={vazio} />
  return (
    <div className="grid gap-3 sm:grid-cols-2 2xl:grid-cols-3">
      {itens.map((c) => (
        <CompactCreativeCard key={c.id} creative={c} hideAdvertiser={mesmaPagina} />
      ))}
    </div>
  )
}

function ListaDeAnuncios({ anuncios }: { anuncios: AdItem[] }) {
  if (anuncios.length === 0) {
    return <p className="text-sm text-muted-foreground">Nenhum anúncio individual foi registrado ainda.</p>
  }
  return (
    <ul className="divide-y rounded-lg border">
      {anuncios.map((a) => (
        <li key={a.ad_archive_id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-3 py-2 text-sm">
          <a
            href={`https://www.facebook.com/ads/library/?id=${encodeURIComponent(a.ad_archive_id)}`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 font-medium hover:underline"
            title="Abrir este anúncio na biblioteca oficial"
          >
            {a.ad_archive_id}
            <ArrowSquareOut weight="bold" className="size-3" />
          </a>
          <span className="text-muted-foreground">
            Começou em {a.start_date ? formatDate(a.start_date) : SEM_DADO}
            {a.end_date ? ` · terminou em ${formatDate(a.end_date)}` : ''}
            {a.impressions_text ? ` · ${a.impressions_text} impressões (Meta)` : ''}
            {a.target_countries?.length ? ' · ' : ''}
            {a.target_countries?.length ? <CountryTags codes={a.target_countries} /> : null}
          </span>
          <Badge variant={a.is_active ? 'success' : 'secondary'} className="ml-auto">
            {a.is_active ? 'Ativo' : 'Pausado'}
          </Badge>
        </li>
      ))}
    </ul>
  )
}

/**
 * Dossiê do criativo em uma tela só (sem rolar a página em telas largas):
 * esquerda, o anúncio (mídia e texto); centro, os números, a página de venda e as abas;
 * direita, todos os criativos do mesmo concorrente. Cada coluna rola por dentro.
 */
export default function CreativeDetail() {
  const { id } = useParams()
  const { data, isPending, isError, error, refetch } = useCreative(id)
  const midia = useCreativeMedia(id)
  const ia = useCreativeAi(id)
  const { situacao: situacaoIa, bloqueada: iaBloqueada } = useAiStatus()
  const playerRef = useRef<CreativePlayerHandle>(null)
  const caixaDoPlayerRef = useRef<HTMLDivElement>(null)
  const painelCentralRef = useRef<HTMLElement>(null)
  const [params, setParams] = useSearchParams()
  const abrirAnunciante = useAdvertiserSheet()
  const [colecaoAberta, setColecaoAberta] = useState(false)
  const [roteiroAberto, setRoteiroAberto] = useState(false)
  const [fichaAberta, setFichaAberta] = useState(false)
  const [textoExpandido, setTextoExpandido] = useState(false)
  const [caminhoFicha, setCaminhoFicha] = useState<string[]>([])
  // "Baixar e assistir" clicado aqui: o vídeo toca sozinho quando chegar.
  const [querAssistir, setQuerAssistir] = useState(false)
  const [guardarAbas, esmaecerAbas] = useScrollFade<HTMLDivElement>()
  const exportar = useMutation({
    mutationFn: () => apiJson.post<{ path: string; files?: string[] }>(`/creatives/${id}/export`),
  })

  const aba = params.get('aba') ?? 'evidencia'
  function mudarAba(valor: string) {
    const novo = new URLSearchParams(params)
    if (valor === 'evidencia') novo.delete('aba')
    else novo.set('aba', valor)
    setParams(novo, { replace: true })
  }

  // Play automático: pedido aqui ("Baixar e assistir") ou pelo play da grade (`?play=1`).
  const tocarSozinho = querAssistir || params.get('play') === '1'
  const jaTocou = useCallback(() => {
    setQuerAssistir(false)
    setParams(
      (atual) => {
        if (!atual.has('play')) return atual
        const novo = new URLSearchParams(atual)
        novo.delete('play')
        return novo
      },
      { replace: true },
    )
  }, [setParams])

  function baixarEAssistir() {
    setQuerAssistir(true)
    return midia.arquivarVideo()
  }

  /** Pula o vídeo do painel para o instante. Sem vídeo baixado, explica o que fazer. */
  function irPara(segundos: number) {
    const ok = playerRef.current?.seek(segundos) ?? false
    if (!ok) toast.info('Baixe o vídeo no player do anúncio para poder pular até esse momento.')
    // No celular o player fica bem acima das abas: leva a tela até ele quando está fora de vista.
    const caixa = caixaDoPlayerRef.current
    if (caixa) {
      const r = caixa.getBoundingClientRect()
      if (r.bottom < 80 || r.top > window.innerHeight - 80) {
        const calmo = window.matchMedia('(prefers-reduced-motion: reduce)').matches
        caixa.scrollIntoView({ behavior: calmo ? 'auto' : 'smooth', block: 'center' })
      }
    }
    return ok
  }

  async function exportarFicha() {
    try {
      const r = await exportar.mutateAsync()
      setCaminhoFicha([r.path])
      setFichaAberta(true)
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : 'Não consegui exportar a ficha. Tente de novo.')
    }
  }

  const voltar = (
    <Button asChild variant="ghost" size="sm" className="-ml-2">
      <Link to="/criativos" title="Voltar para a lista de criativos" aria-label="Voltar para a lista de criativos">
        <ArrowLeft weight="duotone" />
        Criativos
      </Link>
    </Button>
  )

  if (isError) {
    const naoAchou = error instanceof ApiError && error.status === 404
    return (
      <div>
        {voltar}
        <ErrorState
          message={naoAchou ? 'Não encontrei este criativo. Ele pode ter sido removido.' : error.message}
          onRetry={naoAchou ? undefined : () => refetch()}
        />
      </div>
    )
  }

  if (isPending) {
    return (
      <div className={MOLDURA_DO_DOSSIE}>
        <div className="flex items-center gap-3">
          {voltar}
          <Skeleton className="h-6 w-1/3" />
        </div>
        <div className={GRADE_DO_DOSSIE}>
          <Skeleton className="aspect-[4/5] w-full" />
          <div className="grid content-start gap-3">
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-40 w-full" />
          </div>
          <Skeleton className="h-64 w-full" />
        </div>
      </div>
    )
  }

  const c = data.creative
  const pagina = data.page ?? c.page
  const texto = c.body_text?.trim() || null
  const paises = c.countries ?? []
  const snapshots = data.snapshots ?? []
  const anuncios = data.ads ?? []
  const irmaos = data.siblings ?? []
  const replicas = data.replicas ?? []
  const totalDeIrmaos = irmaos.length + replicas.length
  const pontos = snapshots.map((s) => ({ day: s.day, active_ads: s.is_active ? s.active_ads : 0 }))
  const dominio = c.domain ?? c.product?.domain ?? null
  const titulo = c.title?.trim() || `Criativo ${id}`
  const subiuDeNivel = c.peak_badge && c.peak_badge !== c.badge ? SELOS[c.peak_badge] : null
  const midias = data.media ?? []
  const produto = data.product && data.product.id !== undefined ? data.product : null
  const colecoes = data.collections ?? []
  // Nicho sensível (plano v5): o cartão só aparece quando caiu num nicho ou foi corrigido à mão.
  const sensivel = data.sensitive ?? null
  const mostrarSensivel = !!sensivel && (sensivel.status !== 'fora' || !!sensivel.user_verdict)
  // "Não modelar": nada de copiar nem traduzir; o caminho é o roteiro em conformidade.
  const motivosBloqueio = sensivel?.do_not_model ? motivosNaoModelar(sensivel) : null
  const ehVideo = (c.display_format ?? '').toLowerCase() === 'video' || midias.some((m) => m.kind === 'video')
  const temVideoArquivado = c.media_status === 'full' || midias.some((m) => m.kind === 'video' && !!m.url)
  const motivoIaBloqueada =
    situacaoIa === 'desligada'
      ? 'A IA está desligada. Configure a chave em Configurações → Inteligência artificial.'
      : situacaoIa === 'teto'
        ? 'O teto mensal de gasto com IA foi atingido.'
        : null
  // Anúncio mais recente: leva para a biblioteca oficial.
  const maisRecente = [...anuncios].sort((a, b) => (b.start_date ?? '').localeCompare(a.start_date ?? ''))[0]
  const picoMaior =
    c.peak_active_ads !== null && c.peak_active_ads !== undefined && c.active_ads !== null && c.peak_active_ads > c.active_ads
      ? c.peak_active_ads
      : null

  return (
    <div className={MOLDURA_DO_DOSSIE}>
      <header className="flex flex-wrap items-center gap-x-3 gap-y-2">
        {voltar}
        <h1 className="min-w-0 max-w-[28rem] truncate text-base font-semibold" title={titulo}>
          {titulo}
        </h1>
        {c.badge ? (
          <BadgeSelo badge={c.badge} days={c.days_active} variations={c.active_ads} rule={c.score_breakdown?.badge_rule} />
        ) : (
          <span className="text-xs text-muted-foreground">Sem selo ainda</span>
        )}
        <ScoreBar score={c.score} confidence={c.confidence} breakdown={c.score_breakdown} className="w-40" />
        {c.is_active ? <Badge variant="success">Ativo</Badge> : <Badge variant="secondary">Pausado</Badge>}
        {c.not_champion ? <Badge variant="outline">Não campeão</Badge> : null}
        {colecoes.map((col) => (
          <Link key={col.id} to={`/colecoes/${col.id}`} title="Coleção">
            <Badge variant="secondary" className="hover:bg-secondary/70">
              <FolderPlus weight="bold" className="mr-1 size-3" />
              {col.name}
            </Badge>
          </Link>
        ))}
        <div className="ml-auto flex flex-wrap items-center gap-1.5">
          <Button variant="outline" size="sm" onClick={exportarFicha} loading={exportar.isPending} disabled={exportar.isPending}>
            <Export weight="duotone" />
            {exportar.isPending ? 'Exportando…' : 'Exportar ficha'}
          </Button>
          {motivosBloqueio ? (
            <BotaoRoteiroConforme creativeId={c.id} motivos={motivosBloqueio} variant="default" />
          ) : (
            <Button size="sm" onClick={() => setRoteiroAberto(true)}>
              <PencilSimpleLine weight="duotone" />
              Modelar
            </Button>
          )}
        </div>
      </header>

      <div className={`detail-workspace ${GRADE_DO_DOSSIE}`}>
        {/* Esquerda: anúncio no formato de uma publicação, como aparece no feed. */}
        <aside className={`grid content-start gap-3 rounded-lg border p-3 ${ANUNCIO_PRESO}`}>
          <div className="flex min-w-0 items-center gap-2">
            <span className="advertiser-avatar" aria-hidden="true">
              {(pagina?.name ?? 'A').slice(0, 1).toUpperCase()}
            </span>
            <div className="min-w-0 flex-1">
              {pagina ? (
                <Link to={`/paginas/${pagina.id}`} className="block truncate text-sm font-semibold hover:underline">
                  {pagina.name}
                </Link>
              ) : (
                <p className="truncate text-sm font-semibold">Anunciante não identificado</p>
              )}
              <p className="text-2xs text-muted-foreground">
                Anúncio {c.is_active ? 'ativo' : 'pausado'} ·{' '}
                {paises.length > 0 ? <CountryTags codes={paises} max={6} /> : 'Meta Ads'}
              </p>
            </div>
            {c.is_active ? <span className="size-2 rounded-full bg-success" title="Anúncio ativo" /> : null}
          </div>

          <section className="rounded-lg border bg-background/60 p-3">
            <div className="mb-1.5 flex items-start justify-between gap-2">
              <h2 className="break-words text-sm font-semibold leading-snug">{c.title || titulo}</h2>
              {texto ? <CopyButton text={texto} /> : null}
            </div>
            {texto ? (
              <>
                <p className={`whitespace-pre-line break-words text-xs leading-relaxed ${textoExpandido ? '' : 'line-clamp-4'}`}>
                  {texto}
                </p>
                {texto.length > 240 ? (
                  <button
                    type="button"
                    aria-expanded={textoExpandido}
                    onClick={() => setTextoExpandido((aberto) => !aberto)}
                    className="mt-1 text-xs font-medium text-primary hover:underline"
                  >
                    {textoExpandido ? 'Mostrar menos' : 'Ler texto completo'}
                  </button>
                ) : null}
              </>
            ) : (
              <p className="text-xs text-muted-foreground">Este anúncio não tem texto.</p>
            )}
          </section>

          <div ref={caixaDoPlayerRef}>
            <CreativePlayer
              ref={playerRef}
              key={`${c.id}-${midias.find((m) => m.kind === 'video')?.id ?? 'sem-video'}`}
              media={midias}
              thumbUrl={c.thumb_url}
              creativeId={c.id}
              format={c.display_format}
              alt={texto?.slice(0, 80) ?? titulo}
              muted={!c.is_active}
              mediaStatus={c.media_status}
              onArchive={baixarEAssistir}
              archiving={midia.arquivando}
              autoPlay={tocarSozinho}
              onAutoPlayed={jaTocou}
              storyboardCollapsed
            />
          </div>

          <div className="grid grid-cols-2 gap-2">
            {maisRecente ? (
              <Button asChild variant="secondary" size="xs" className={ATALHO_ESTREITO}>
                <a
                  href={`https://www.facebook.com/ads/library/?id=${encodeURIComponent(maisRecente.ad_archive_id)}`}
                  target="_blank"
                  rel="noreferrer"
                >
                  <Megaphone weight="duotone" />
                  Biblioteca
                </a>
              </Button>
            ) : (
              <Button variant="secondary" size="xs" className={ATALHO_ESTREITO} disabled>
                <Megaphone weight="duotone" />
                Biblioteca
              </Button>
            )}
            {c.link_url ? (
              <Button asChild variant="secondary" size="xs" className={ATALHO_ESTREITO}>
                <a href={c.link_url} target="_blank" rel="noreferrer">
                  <Storefront weight="duotone" />
                  Página de venda
                </a>
              </Button>
            ) : (
              <Button variant="secondary" size="xs" className={ATALHO_ESTREITO} disabled>
                <Storefront weight="duotone" />
                Página de venda
              </Button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5 text-xs">
            <Badge variant="outline">{c.display_format ? formatName(c.display_format) : 'formato ' + SEM_DADO}</Badge>
            <Badge variant="outline" title="Texto do botão do anúncio">
              Botão: {c.cta_text ?? SEM_DADO}
            </Badge>
          </div>
          {produto ? (
            <p className="truncate border-t pt-2 text-xs text-muted-foreground" title={produto.title ?? undefined}>
              Produto:{' '}
              {produto.id !== undefined
                ? nomeDoProduto({ id: produto.id, title: produto.title ?? null, domain: produto.domain ?? null })
                : produto.title ?? produto.domain ?? SEM_DADO}
            </p>
          ) : null}
        </aside>

        {/* Centro: números, página de venda e abas */}
        <section ref={painelCentralRef} className="flex min-w-0 flex-col gap-3 min-[1180px]:col-start-2 min-[1180px]:row-start-2 xl:col-start-auto xl:row-start-auto xl:min-h-0 xl:overflow-y-auto xl:pr-1">
          <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-2 2xl:grid-cols-4">
            <Numero rotulo="Dias ativo">{c.days_active !== null ? formatNumber(c.days_active) : SEM_DADO}</Numero>
            <Numero
              rotulo="Variações ativas"
              title={picoMaior ? `Já chegou a ${formatNumber(picoMaior)} ao mesmo tempo` : undefined}
            >
              {c.active_ads !== null ? formatNumber(c.active_ads) : SEM_DADO}
              {picoMaior ? (
                <span className="ml-1 text-xs font-normal text-muted-foreground">pico {formatNumber(picoMaior)}</span>
              ) : null}
            </Numero>
            <Numero rotulo="Réplicas" title="Páginas copiando este criativo">
              {c.replicas !== null && c.replicas !== undefined ? formatNumber(c.replicas) : SEM_DADO}
            </Numero>
            <Numero rotulo="Começou em">{c.start_date ? formatDate(c.start_date) : SEM_DADO}</Numero>
            <Numero rotulo="Países" title={paises.join(', ') || undefined}>
              {paises.length > 0 ? <CountryTags codes={paises} max={8} /> : SEM_DADO}
            </Numero>
            <Numero rotulo="Domínio" title={c.link_url ?? undefined}>
              {c.link_url ? (
                <a href={c.link_url} target="_blank" rel="noreferrer" className="hover:underline">
                  {dominio ?? c.link_url}
                </a>
              ) : (
                (dominio ?? SEM_DADO)
              )}
            </Numero>
            <Numero rotulo="Produto" title={produto?.title ?? undefined}>
              {produto?.id !== undefined ? (
                <Link to={`/produtos/${produto.id}`} className="hover:underline">
                  {nomeDoProduto({ id: produto.id, title: produto.title ?? null, domain: produto.domain ?? null })}
                  {produto.temperature !== null && produto.temperature !== undefined
                    ? ` · ${Math.round(produto.temperature)} °C`
                    : ''}
                </Link>
              ) : (
                SEM_DADO
              )}
            </Numero>
            <Numero rotulo="Página" title={pagina?.name}>
              {pagina ? (
                <Link to={`/paginas/${pagina.id}`} className="hover:underline">
                  {pagina.name}
                </Link>
              ) : (
                SEM_DADO
              )}
            </Numero>
          </dl>

          <div>
            <h2 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Página de venda</h2>
            <LandingSummary
              landing={data.landing_page}
              linkDoAnuncio={c.link_url}
              onRead={midia.lerPaginaDeVenda}
              reading={midia.lendo}
              onVerTudo={() => mudarAba('funil')}
            />
          </div>

          <Tabs value={aba} onValueChange={mudarAba}>
            {/* De 1280 a 1535 px o centro é estreito: abas em 12 px e com menos respiro, para caberem em uma
                linha em 1366 px; de 1280 a 1339 px o rótulo mais longo ainda encurta para "Irmãos". A
                contagem vai sem parênteses e para em "99+" (a dica mostra o número inteiro). Se mesmo
                assim não couber, a faixa nunca quebra: rola de lado, com a borda esmaecida. */}
            <TabsList
              ref={guardarAbas}
              className={cn(
                'h-auto max-w-full flex-nowrap justify-start overflow-x-auto [&>button]:px-2.5 xl:[&>button]:px-1.5 xl:[&>button]:text-xs 2xl:[&>button]:px-2.5 2xl:[&>button]:text-sm',
                esmaecerAbas,
              )}
            >
              <TabsTrigger value="evidencia">Evidência</TabsTrigger>
              <TabsTrigger value="funil">Funil</TabsTrigger>
              <TabsTrigger
                value="irmaos"
                title={`Irmãos e réplicas: ${formatNumber(totalDeIrmaos)}`}
                className="gap-1"
              >
                <span>
                  Irmãos<span className="xl:hidden min-[1340px]:inline"> e réplicas</span>
                </span>
                <span className="text-2xs tabular-nums opacity-75">{contagemCurta(totalDeIrmaos)}</span>
              </TabsTrigger>
              <TabsTrigger value="anatomia">Anatomia</TabsTrigger>
              <TabsTrigger value="transcricao">Transcrição</TabsTrigger>
              <TabsTrigger value="roteiros">Roteiros</TabsTrigger>
            </TabsList>

            <TabsContent value="evidencia" className="grid gap-4">
              {mostrarSensivel && sensivel ? <BlocoSensivel creativeId={c.id} bloco={sensivel} /> : null}
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Por que este selo</CardTitle>
                </CardHeader>
                <CardContent className="grid gap-2 text-sm">
                  {c.badge ? (
                    <>
                      <p>
                        <span className="font-medium">{SELOS[c.badge].label}:</span>{' '}
                        {c.score_breakdown?.badge_rule ?? SELOS[c.badge].regra}
                      </p>
                      {!c.score_breakdown?.badge_rule ? (
                        <p className="text-xs text-muted-foreground">
                          Esta é a regra geral do selo. A frase exata para este criativo aparece depois que as notas
                          forem recalculadas.
                        </p>
                      ) : null}
                    </>
                  ) : (
                    <p className="text-muted-foreground">Este criativo ainda não atingiu nenhuma regra de selo.</p>
                  )}
                  {subiuDeNivel ? (
                    <p className="text-muted-foreground">
                      Já chegou a ser {subiuDeNivel.label.toLowerCase()}
                      {c.peak_active_ads ? `, com ${formatNumber(c.peak_active_ads)} variações ao mesmo tempo` : ''}.
                    </p>
                  ) : null}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">De onde vem a nota</CardTitle>
                </CardHeader>
                <CardContent>
                  <ScoreBreakdown breakdown={c.score_breakdown} score={c.score} confidence={c.confidence} />
                </CardContent>
              </Card>

              {/* Os blocos de baixo da aba revelam ao rolar até eles; os de cima já entram com a aba. */}
              <Reveal className="min-w-0">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Anúncios ativos por dia</CardTitle>
                  </CardHeader>
                  <CardContent>
                    {pontos.length === 0 ? (
                      <p className="text-sm text-muted-foreground">Ainda não há nenhum dia coletado para este criativo.</p>
                    ) : (
                      <>
                        {pontos.length === 1 ? (
                          <p className="mb-2 text-sm text-muted-foreground">Ainda só há um dia coletado.</p>
                        ) : null}
                        <SeriesChart
                          data={pontos}
                          series={[{ key: 'active_ads', label: 'Anúncios ativos', color: COR_ANUNCIOS }]}
                          height={200}
                        />
                      </>
                    )}
                  </CardContent>
                </Card>
              </Reveal>

              <Reveal className="min-w-0">
                <ReachCard reach={data.reach} />
              </Reveal>

              <Reveal className="min-w-0">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Anúncios deste criativo ({formatNumber(anuncios.length)})</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <ListaDeAnuncios anuncios={anuncios} />
                  </CardContent>
                </Card>
              </Reveal>
            </TabsContent>

            <TabsContent value="funil">
              <FunnelPanel landing={data.landing_page} onRead={midia.lerPaginaDeVenda} reading={midia.lendo} />
            </TabsContent>

            <TabsContent value="irmaos" className="grid gap-6">
              <section>
                <h3 className="mb-1 text-sm font-semibold">Irmãos ({formatNumber(irmaos.length)})</h3>
                <p className="mb-3 text-sm text-muted-foreground">
                  Outros criativos da mesma página que vendem o mesmo produto.
                </p>
                <Grade mesmaPagina itens={irmaos} vazio="Nenhum outro criativo desta página vende o mesmo produto." />
              </section>
              <section>
                <h3 className="mb-1 text-sm font-semibold">Réplicas ({formatNumber(replicas.length)})</h3>
                <p className="mb-3 text-sm text-muted-foreground">
                  Criativos parecidos que outras páginas estão rodando. Quanto mais páginas copiam, mais forte é o
                  sinal.
                </p>
                <Grade itens={replicas} vazio="Nenhuma outra página foi encontrada copiando este criativo." />
              </section>
            </TabsContent>

            <TabsContent value="anatomia">
              <AnatomyTab
                creativeId={c.id}
                media={data.media}
                analysis={data.analysis}
                situacaoIa={situacaoIa}
                analisando={ia.analisando}
                enfileirando={ia.enfileirandoAnalise}
                onAnalisar={ia.analisar}
                onSeek={irPara}
              />
            </TabsContent>

            <TabsContent value="transcricao">
              <TranscriptTab
                analysis={data.analysis}
                ehVideo={ehVideo}
                temVideoArquivado={temVideoArquivado}
                transcrevendo={ia.transcrevendo}
                enfileirando={ia.enfileirandoTranscricao}
                onTranscrever={ia.transcrever}
                onSeek={irPara}
              />
            </TabsContent>

            <TabsContent value="roteiros">
              <BriefsTab
                creativeId={c.id}
                briefs={ia.briefs}
                carregando={ia.briefsCarregando}
                erro={ia.briefsErro}
                onRetry={ia.recarregarBriefs}
                modelando={ia.modelando}
                onModelar={() => setRoteiroAberto(true)}
              />
            </TabsContent>
          </Tabs>
        </section>

        {/* Direita: atalhos claros, como no painel de ações da referência, e outros anúncios do concorrente.
            Na faixa de duas colunas a moldura some (contents) e os dois blocos entram na coluna do centro:
            as ações acima dele, o concorrente abaixo. */}
        <aside className="flex flex-col gap-3 rounded-lg border p-3 min-[1180px]:contents xl:flex xl:min-h-0 xl:overflow-hidden">
          <section className="grid shrink-0 gap-2 rounded-lg border bg-background/60 p-3 min-[1180px]:col-start-2 min-[1180px]:row-start-1">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold">Ações do anúncio</h2>
              <span className="text-2xs text-muted-foreground">{c.is_active ? 'Em veiculação' : 'Pausado'}</span>
            </div>
            <div className="grid grid-cols-2 gap-2 min-[1180px]:grid-cols-3 xl:grid-cols-2">
              {pagina ? (
                <Button
                  asChild
                  variant="secondary"
                  size="sm"
                  className="h-auto min-h-11 w-full justify-start gap-2 whitespace-normal border border-border/80 px-2 py-2 text-left text-xs leading-tight hover:border-primary/50"
                >
                  <Link to={`/paginas/${pagina.id}`}>
                    <MagnifyingGlass weight="duotone" className="size-4 text-primary" />
                    <span className="min-w-0">Pesquisar anunciante</span>
                  </Link>
                </Button>
              ) : null}
              {pagina ? (
                <Button
                  variant="secondary"
                  size="sm"
                  className="h-auto min-h-11 w-full justify-start gap-2 whitespace-normal border border-border/80 px-2 py-2 text-left text-xs leading-tight hover:border-primary/50"
                  onClick={() => abrirAnunciante({ id: pagina.id, name: pagina.name })}
                >
                  <CardsThree weight="duotone" className="size-4 text-primary" />
                  <span className="min-w-0">Mais deste anunciante</span>
                </Button>
              ) : null}
              <Button
                variant="secondary"
                size="sm"
                className="h-auto min-h-11 w-full justify-start gap-2 whitespace-normal border border-border/80 px-2 py-2 text-left text-xs leading-tight hover:border-primary/50"
                onClick={() => setColecaoAberta(true)}
              >
                <FolderPlus weight="duotone" className="size-4 text-primary" />
                <span className="min-w-0">Adicionar à coleção</span>
              </Button>
              <FavoriteButton
                id={c.id}
                favorite={c.favorite}
                withLabel
                className="h-auto min-h-11 w-full justify-start gap-2 whitespace-normal border-border/80 px-2 py-2 text-left text-xs leading-tight hover:border-primary/50"
              />
              <SendToPipelineButton
                creativeId={c.id}
                label="Pôr na esteira"
                className="h-auto min-h-11 w-full justify-start gap-2 whitespace-normal border-border/80 px-2 py-2 text-left text-xs leading-tight hover:border-primary/50"
              />
              <Button
                variant="secondary"
                size="sm"
                className="h-auto min-h-11 w-full justify-start gap-2 whitespace-normal border border-border/80 px-2 py-2 text-left text-xs leading-tight hover:border-primary/50"
                onClick={() => {
                  mudarAba('evidencia')
                  painelCentralRef.current?.scrollTo({ top: 0, behavior: 'smooth' })
                }}
              >
                <ChartLineUp weight="duotone" className="size-4 text-primary" />
                <span className="min-w-0">Analisar tráfego</span>
              </Button>
              <TraduzirAdaptar
                creativeId={c.id}
                naoModelar={motivosBloqueio}
                className="col-span-2 h-auto min-h-11 w-full justify-start gap-2 whitespace-normal border border-border/80 px-2 py-2 text-left text-xs leading-tight hover:border-primary/50 min-[1180px]:col-span-3 xl:col-span-2"
              />
            </div>
          </section>
          <section className="flex min-h-0 flex-1 flex-col rounded-lg border bg-background/60 p-3 min-[1180px]:col-start-2 min-[1180px]:row-start-3">
            <CompetitorCreatives page={pagina} currentId={c.id} className="h-[28rem] xl:h-full" />
          </section>
        </aside>
      </div>

      <CollectionPicker
        open={colecaoAberta}
        onOpenChange={setColecaoAberta}
        mode="toggle"
        creativeIds={[c.id]}
        currentIds={colecoes.map((col) => col.id)}
      />
      <BriefDialog
        open={roteiroAberto}
        onOpenChange={setRoteiroAberto}
        temAnatomia={!!data.analysis?.anatomy}
        naoModelar={motivosBloqueio ? { creativeId: c.id, motivos: motivosBloqueio } : null}
        motivoIaBloqueada={iaBloqueada ? motivoIaBloqueada : null}
        enfileirando={ia.enfileirandoRoteiro}
        onConfirm={async (pedido) => {
          const ok = await ia.modelar(pedido)
          if (ok) mudarAba('roteiros')
          return ok
        }}
      />
      <PathsDialog open={fichaAberta} onOpenChange={setFichaAberta} title="Ficha exportada" paths={caminhoFicha} />
    </div>
  )
}
