import { useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { useMutation } from '@tanstack/react-query'
import { ArrowLeft, ExternalLink, FileOutput, FolderPlus, PenLine } from 'lucide-react'
import { toast } from 'sonner'
import { COR_ANUNCIOS, SeriesChart } from '@/components/charts/SeriesChart'
import { CopyButton } from '@/components/common/CopyButton'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
import { BadgeSelo } from '@/components/creative/BadgeSelo'
import { PathsDialog } from '@/components/common/PathsDialog'
import { AnatomyTab } from '@/components/creative/AnatomyTab'
import { BriefDialog } from '@/components/creative/BriefDialog'
import { BriefsTab } from '@/components/creative/BriefsTab'
import { CollectionPicker } from '@/components/creative/CollectionPicker'
import { CompactCreativeCard } from '@/components/creative/CompactCreativeCard'
import { FavoriteButton, SendToPipelineButton } from '@/components/creative/CreativeActions'
import { CreativePlayer, type CreativePlayerHandle } from '@/components/creative/CreativePlayer'
import { TranscriptTab } from '@/components/creative/TranscriptTab'
import { FunnelPanel } from '@/components/product/FunnelPanel'
import { ReachCard } from '@/components/creative/ReachCard'
import { ScoreBar } from '@/components/creative/ScoreBar'
import { ScoreBreakdown } from '@/components/creative/ScoreBreakdown'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAiStatus } from '@/hooks/useAiStatus'
import { useCreativeAi } from '@/hooks/useCreativeAi'
import { useCreativeMedia } from '@/hooks/useCreativeMedia'
import { useCreative } from '@/hooks/useCreatives'
import { ApiError, apiJson } from '@/lib/api'
import { nomeDoProduto } from '@/lib/products'
import { countryFlag, formatDate, formatName, formatNumber, SEM_DADO } from '@/lib/format'
import { SELOS } from '@/lib/selos'
import type { AdItem, CreativeListItem } from '@/lib/types'

function Linha({ rotulo, children }: { rotulo: string; children: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 text-sm">
      <dt className="text-muted-foreground">{rotulo}</dt>
      <dd className="min-w-0 text-right font-medium">{children}</dd>
    </div>
  )
}

function Grade({ itens, vazio }: { itens: CreativeListItem[]; vazio: string }) {
  if (itens.length === 0) return <EmptyState title="Nada por aqui" description={vazio} />
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
      {itens.map((c) => (
        <CompactCreativeCard key={c.id} creative={c} />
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
            <ExternalLink className="size-3" />
          </a>
          <span className="text-muted-foreground">
            Começou em {a.start_date ? formatDate(a.start_date) : SEM_DADO}
            {a.end_date ? ` · terminou em ${formatDate(a.end_date)}` : ''}
            {a.impressions_text ? ` · ${a.impressions_text} impressões (Meta)` : ''}
            {a.target_countries?.length ? ` · ${a.target_countries.map(countryFlag).join(' ')}` : ''}
          </span>
          <Badge variant={a.is_active ? 'success' : 'secondary'} className="ml-auto">
            {a.is_active ? 'Ativo' : 'Pausado'}
          </Badge>
        </li>
      ))}
    </ul>
  )
}

export default function CreativeDetail() {
  const { id } = useParams()
  const { data, isPending, isError, error, refetch } = useCreative(id)
  const midia = useCreativeMedia(id)
  const ia = useCreativeAi(id)
  const { situacao: situacaoIa, bloqueada: iaBloqueada } = useAiStatus()
  const playerRef = useRef<CreativePlayerHandle>(null)
  const [params, setParams] = useSearchParams()
  const [colecaoAberta, setColecaoAberta] = useState(false)
  const [roteiroAberto, setRoteiroAberto] = useState(false)
  const [fichaAberta, setFichaAberta] = useState(false)
  const [caminhoFicha, setCaminhoFicha] = useState<string[]>([])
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

  /** Pula o vídeo do painel para o instante. Sem vídeo arquivado, explica o que fazer. */
  function irPara(segundos: number) {
    const ok = playerRef.current?.seek(segundos) ?? false
    if (!ok) toast.info('Arquive o vídeo (coluna da esquerda) para poder pular até esse momento.')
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
    <Button asChild variant="ghost" size="sm" className="mb-3">
      <Link to="/criativos">
        <ArrowLeft />
        Voltar para os criativos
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
      <div>
        {voltar}
        <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
          <Skeleton className="aspect-[4/5] w-full" />
          <div className="grid gap-3">
            <Skeleton className="h-8 w-1/2" />
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-40 w-full" />
          </div>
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
  const pontos = snapshots.map((s) => ({ day: s.day, active_ads: s.is_active ? s.active_ads : 0 }))
  const dominio = c.domain ?? c.product?.domain ?? null
  const titulo = c.title?.trim() || `Criativo ${id}`
  const subiuDeNivel = c.peak_badge && c.peak_badge !== c.badge ? SELOS[c.peak_badge] : null
  const midias = data.media ?? []
  const produto = data.product && data.product.id !== undefined ? data.product : null
  // Anúncio mais recente: leva para a biblioteca oficial.
  const colecoes = data.collections ?? []
  const ehVideo = (c.display_format ?? '').toLowerCase() === 'video' || midias.some((m) => m.kind === 'video')
  const temVideoArquivado = c.media_status === 'full' || midias.some((m) => m.kind === 'video' && !!m.url)
  const motivoIaBloqueada =
    situacaoIa === 'desligada'
      ? 'A IA está desligada. Falta a chave no arquivo .env.'
      : situacaoIa === 'teto'
        ? 'O teto mensal de gasto com IA foi atingido.'
        : null
  const maisRecente = [...anuncios].sort((a, b) => (b.start_date ?? '').localeCompare(a.start_date ?? ''))[0]

  return (
    <div>
      {voltar}

      <div className="grid gap-5 lg:grid-cols-[320px_1fr]">
        <aside className="grid content-start gap-4">
          <CreativePlayer
            ref={playerRef}
            key={midias.find((m) => m.kind === 'video')?.id ?? 'sem-video'}
            media={midias}
            thumbUrl={c.thumb_url}
            format={c.display_format}
            alt={texto?.slice(0, 80) ?? titulo}
            muted={!c.is_active}
            mediaStatus={c.media_status}
            onArchive={midia.arquivarVideo}
            archiving={midia.arquivando}
          />

          <div className="flex flex-wrap items-center gap-2">
            {c.is_active ? <Badge variant="success">Ativo</Badge> : <Badge variant="secondary">Pausado</Badge>}
            {c.not_champion ? <Badge variant="outline">Marcado como não campeão</Badge> : null}
          </div>

          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm">Texto do anúncio</CardTitle>
              {texto ? <CopyButton text={texto} /> : null}
            </CardHeader>
            <CardContent>
              <p className="whitespace-pre-line break-words text-sm">{texto ?? 'Este anúncio não tem texto.'}</p>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="grid gap-4 pt-6">
              {c.title ? (
                <div>
                  <p className="text-xs text-muted-foreground">Título</p>
                  <p className="break-words text-sm font-medium">{c.title}</p>
                </div>
              ) : null}
              <dl className="grid gap-2">
                <Linha rotulo="Botão">{c.cta_text ?? SEM_DADO}</Linha>
                <Linha rotulo="Formato">{c.display_format ? formatName(c.display_format) : SEM_DADO}</Linha>
                <Linha rotulo="Dias ativo">{c.days_active !== null ? formatNumber(c.days_active) : SEM_DADO}</Linha>
                <Linha rotulo="Variações ativas">{c.active_ads !== null ? formatNumber(c.active_ads) : SEM_DADO}</Linha>
                <Linha rotulo="Países">
                  {paises.length > 0 ? paises.map((p) => `${countryFlag(p)} ${p}`).join('  ') : SEM_DADO}
                </Linha>
                <Linha rotulo="Domínio">
                  {c.link_url ? (
                    <a
                      href={c.link_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 break-all hover:underline"
                    >
                      {dominio ?? c.link_url}
                      <ExternalLink className="size-3 shrink-0" />
                    </a>
                  ) : (
                    (dominio ?? SEM_DADO)
                  )}
                </Linha>
                <Linha rotulo="Página">
                  {pagina ? (
                    <Link to={`/paginas/${pagina.id}`} className="hover:underline">
                      {pagina.name}
                    </Link>
                  ) : (
                    SEM_DADO
                  )}
                </Linha>
                <Linha rotulo="Produto">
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
                </Linha>
              </dl>
              {maisRecente ? (
                <Button asChild variant="outline" size="sm">
                  <a
                    href={`https://www.facebook.com/ads/library/?id=${encodeURIComponent(maisRecente.ad_archive_id)}`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <ExternalLink />
                    Ver na biblioteca oficial
                  </a>
                </Button>
              ) : null}
            </CardContent>
          </Card>
        </aside>

        <div className="min-w-0">
          <div className="mb-4 flex flex-wrap items-center gap-3">
            {c.badge ? (
              <BadgeSelo
                badge={c.badge}
                days={c.days_active}
                variations={c.active_ads}
                rule={c.score_breakdown?.badge_rule}
              />
            ) : (
              <span className="text-sm text-muted-foreground">Sem selo ainda</span>
            )}
            <ScoreBar score={c.score} confidence={c.confidence} breakdown={c.score_breakdown} className="min-w-48" />
          </div>

          <div className="mb-4 flex flex-wrap items-center gap-2">
            <FavoriteButton id={c.id} favorite={c.favorite} withLabel />
            <Button variant="outline" size="sm" onClick={() => setColecaoAberta(true)}>
              <FolderPlus />
              Coleção
            </Button>
            <SendToPipelineButton creativeId={c.id} />
            <Button variant="outline" size="sm" onClick={exportarFicha} disabled={exportar.isPending}>
              <FileOutput />
              {exportar.isPending ? 'Exportando…' : 'Exportar ficha'}
            </Button>
            <Button size="sm" onClick={() => setRoteiroAberto(true)}>
              <PenLine />
              Modelar
            </Button>
          </div>

          {colecoes.length > 0 ? (
            <div className="mb-4 flex flex-wrap items-center gap-2 text-xs">
              <span className="text-muted-foreground">Nas coleções:</span>
              {colecoes.map((col) => (
                <Link key={col.id} to={`/colecoes/${col.id}`}>
                  <Badge variant="secondary" className="hover:bg-secondary/70">
                    {col.name}
                  </Badge>
                </Link>
              ))}
            </div>
          ) : null}

          <Tabs value={aba} onValueChange={mudarAba}>
            <TabsList className="h-auto flex-wrap justify-start">
              <TabsTrigger value="evidencia">Evidência</TabsTrigger>
              <TabsTrigger value="funil">Funil</TabsTrigger>
              <TabsTrigger value="irmaos">
                Irmãos e réplicas ({formatNumber(irmaos.length + replicas.length)})
              </TabsTrigger>
              <TabsTrigger value="anatomia">Anatomia</TabsTrigger>
              <TabsTrigger value="transcricao">Transcrição</TabsTrigger>
              <TabsTrigger value="roteiros">Roteiros</TabsTrigger>
            </TabsList>

            <TabsContent value="evidencia" className="grid gap-4">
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
                        height={220}
                      />
                    </>
                  )}
                </CardContent>
              </Card>

              <ReachCard reach={data.reach} />

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Anúncios deste criativo ({formatNumber(anuncios.length)})</CardTitle>
                </CardHeader>
                <CardContent>
                  <ListaDeAnuncios anuncios={anuncios} />
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="funil">
              <FunnelPanel
                landing={data.landing_page}
                onRead={midia.lerPaginaDeVenda}
                reading={midia.lendo}
              />
            </TabsContent>

            <TabsContent value="irmaos" className="grid gap-6">
              <section>
                <h3 className="mb-1 text-sm font-semibold">Irmãos ({formatNumber(irmaos.length)})</h3>
                <p className="mb-3 text-sm text-muted-foreground">
                  Outros criativos da mesma página que vendem o mesmo produto.
                </p>
                <Grade itens={irmaos} vazio="Nenhum outro criativo desta página vende o mesmo produto." />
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
        </div>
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
