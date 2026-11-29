import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, ArrowSquareOut, CaretDown, Eye, EyeSlash, Heart, Trophy } from '@phosphor-icons/react'
import { ProductDailyChart } from '@/components/charts/ProductDailyChart'
import { CountryTags } from '@/components/common/CountryTag'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
import { SendToPipelineButton } from '@/components/creative/CreativeActions'
import { CampaignResults } from '@/components/opportunity/CampaignResults'
import { OportunidadeDoProduto } from '@/components/opportunity/OportunidadeDoProduto'
import { PrecificacaoPanel } from '@/components/opportunity/PrecificacaoPanel'
import { CreativeCard } from '@/components/creative/CreativeCard'
import { BrazilMatchPanel } from '@/components/product/BrazilMatchPanel'
import { FunnelPanel } from '@/components/product/FunnelPanel'
import { StoreProofPanel } from '@/components/product/StoreProofPanel'
import { ProductImage } from '@/components/product/ProductCardView'
import { Thermometer } from '@/components/product/Thermometer'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { JobButton } from '@/components/common/JobButton'
import { useProductActions } from '@/hooks/useProductActions'
import { useProduct } from '@/hooks/useProducts'
import { hostDaLoja } from '@/hooks/useStoreProof'
import { ApiError } from '@/lib/api'
import { formatNumber, formatPrice, SEM_DADO } from '@/lib/format'
import { nomeDoProduto } from '@/lib/products'
import { trackingLabel } from '@/lib/tracking'
import { AnimatedNumber, Reveal, Stagger } from '@/lib/motion'
import { cn } from '@/lib/utils'

/** Quantos criativos a tela mostra de início e a cada "Mostrar mais". */
const CRIATIVOS_POR_VEZ = 24

function Numero({ rotulo, valor }: { rotulo: string; valor: number | null | undefined }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{rotulo}</dt>
      <dd className="text-lg font-semibold tabular-nums">
        {valor === null || valor === undefined ? (
          <span className="text-sm font-normal text-muted-foreground">{SEM_DADO}</span>
        ) : (
          <AnimatedNumber value={valor} format={(v) => formatNumber(Math.round(v))} />
        )}
      </dd>
    </div>
  )
}

export default function ProductDetail() {
  const { id } = useParams()
  const { data, isPending, isError, error, refetch } = useProduct(id)
  const acoes = useProductActions(id)
  // Os criativos aparecem em lotes: com 100 cartões de uma vez a tela passava de 17.000 px.
  const [visiveis, setVisiveis] = useState(CRIATIVOS_POR_VEZ)
  const [idAnterior, setIdAnterior] = useState(id)
  if (id !== idAnterior) {
    setIdAnterior(id)
    setVisiveis(CRIATIVOS_POR_VEZ)
  }

  const voltar = (
    <Button asChild variant="ghost" size="sm" className="mb-3">
      <Link to="/produtos">
        <ArrowLeft weight="duotone" />
        Voltar para os Quentes
      </Link>
    </Button>
  )

  if (isError) {
    const naoAchou = error instanceof ApiError && error.status === 404
    return (
      <div>
        {voltar}
        <ErrorState
          message={
            naoAchou
              ? 'Não encontrei este produto. Ele pode ter sido removido, ou o servidor ainda não tem esta tela.'
              : error.message
          }
          onRetry={() => refetch()}
        />
      </div>
    )
  }

  if (isPending) {
    return (
      <div>
        {voltar}
        <Skeleton className="mb-4 h-32 w-full" />
        <Skeleton className="mb-4 h-64 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    )
  }

  const p = data.product
  const nome = nomeDoProduto(p)
  const daily = data.daily ?? []
  const paginas = data.pages ?? []
  const criativos = [...(data.creatives ?? [])].sort((a, b) => (b.score ?? -1) - (a.score ?? -1))
  const melhorId = criativos.length > 1 && (criativos[0].score ?? null) !== null ? criativos[0].id : null
  const criativosNaTela = criativos.slice(0, visiveis)
  // sem imagem própria, a capa é a miniatura do melhor criativo (de preferência um que já tem)
  const candidatos = [...(p.top_creatives ?? []), ...criativos]
  const capa = candidatos.find((c) => c.thumb_url) ?? candidatos[0] ?? null
  const faltam = criativos.length - criativosNaTela.length
  const paises = p.countries ?? []
  const linkDoSite = data.landing_page?.final_url ?? (p.domain ? `https://${p.domain}` : null)

  return (
    <div>
      {voltar}

      <Card className="mb-6">
        <CardContent className="grid gap-5 pt-6 lg:grid-cols-[auto_1fr_20rem]">
          <ProductImage
            src={p.image_url}
            creativeId={capa?.id}
            thumbUrl={capa?.thumb_url}
            alt={nome}
            className="size-28 lg:size-32"
          />

          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="min-w-0 break-words text-xl font-semibold leading-tight">{nome}</h1>
              {p.favorite ? <Badge variant="secondary">Favorito</Badge> : null}
              {p.hidden ? <Badge variant="outline">Oculto</Badge> : null}
            </div>
            <p className="mt-1 text-lg font-medium">
              {p.price !== null && p.price !== undefined ? (
                formatPrice(p.price, p.currency)
              ) : (
                <span className="text-sm font-normal text-muted-foreground">preço: {SEM_DADO}</span>
              )}
            </p>
            {p.domain ? (
              <a
                href={linkDoSite ?? undefined}
                target="_blank"
                rel="noreferrer"
                className="mt-0.5 inline-flex max-w-full items-center gap-1 text-sm text-muted-foreground hover:underline"
              >
                <span className="truncate">{p.domain}</span>
                <ArrowSquareOut weight="bold" className="size-3 shrink-0" />
              </a>
            ) : (
              <p className="mt-0.5 text-sm text-muted-foreground">domínio desconhecido</p>
            )}
            {paises.length > 0 || p.niche ? (
              <p className="mt-1 text-xs text-muted-foreground">
                {paises.length > 0 ? <CountryTags codes={paises} max={6} /> : null}
                {paises.length > 0 && p.niche ? ' · ' : null}
                {p.niche ? `Nicho: ${p.niche}` : null}
              </p>
            ) : null}

            <dl className="mt-4 grid grid-cols-3 gap-4">
              <Numero rotulo="Criativos ativos" valor={p.active_creatives} />
              <Numero rotulo="Anúncios ativos" valor={p.active_ads} />
              <Numero rotulo="Páginas anunciando" valor={p.pages_count} />
            </dl>

            <div className="mt-4 flex flex-wrap gap-2">
              <Button
                variant={p.favorite ? 'secondary' : 'outline'}
                size="sm"
                disabled={acoes.pendente}
                aria-pressed={p.favorite}
                onClick={() => acoes.favoritar(!p.favorite)}
              >
                <Heart weight={p.favorite ? 'fill' : 'duotone'} className={cn(p.favorite && 'text-favorito')} />
                {p.favorite ? 'Tirar dos favoritos' : 'Favoritar'}
              </Button>
              <Button variant="outline" size="sm" disabled={acoes.pendente} onClick={() => acoes.ocultar(!p.hidden)}>
                {p.hidden ? <Eye weight="duotone" /> : <EyeSlash weight="duotone" />}
                {p.hidden ? 'Mostrar de novo' : 'Ocultar'}
              </Button>
              <SendToPipelineButton productId={p.id} />
              <JobButton variant="outline" size="sm" busy={acoes.trabalhando} kind="enrich_landing" onRun={acoes.lerPagina}>
                Ler página de novo
              </JobButton>
              <JobButton variant="outline" size="sm" busy={acoes.trabalhando} kind="render_landing" onRun={acoes.capturarPagina}>
                Capturar página
              </JobButton>
            </div>
          </div>

          <div className="rounded-lg border bg-muted/30 p-4">
            <p className="mb-2 text-sm font-medium">Temperatura do produto</p>
            <Thermometer
              temperature={p.temperature}
              band={p.band}
              breakdown={p.temp_breakdown}
              confidence={p.confidence}
              size="md"
            />
            <p className="mt-3 text-xs text-muted-foreground">
              Passe o mouse (ou toque) no termômetro para ver de onde vem cada ponto.
            </p>
          </div>
        </CardContent>
      </Card>

      <Reveal as="section" className="mb-6">
        <OportunidadeDoProduto productId={p.id} />
      </Reveal>

      <Reveal as="section" className="mb-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Dia a dia</CardTitle>
          </CardHeader>
          <CardContent>
            {daily.length === 0 ? (
              <EmptyState
                title="Ainda não há histórico"
                description="O gráfico começa a aparecer depois das primeiras coletas dos criativos deste produto."
              />
            ) : (
              <>
                {daily.length === 1 ? (
                  <p className="mb-2 text-sm text-muted-foreground">Ainda só há um dia coletado.</p>
                ) : null}
                <ProductDailyChart data={daily} />
              </>
            )}
          </CardContent>
        </Card>
      </Reveal>

      <Reveal as="section" className="mb-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Funil de venda</CardTitle>
          </CardHeader>
          <CardContent>
            <FunnelPanel
              landing={data.landing_page}
              onRead={acoes.lerPagina}
              reading={acoes.trabalhando}
              onCapture={acoes.capturarPagina}
              capturing={acoes.trabalhando}
            />
          </CardContent>
        </Card>
      </Reveal>

      <Reveal as="section" className="mb-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Prova de loja</CardTitle>
          </CardHeader>
          <CardContent>
            <StoreProofPanel
              host={hostDaLoja(data.landing_page?.final_url ?? data.landing_page?.first_url, p.domain)}
              currency={data.landing_page?.currency}
            />
          </CardContent>
        </Card>
      </Reveal>

      <Reveal as="section" className="mb-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Fornecedor no Brasil (para modelar)</CardTitle>
            <p className="text-xs text-muted-foreground">
              Ache o produto na Shopee, cole o link e anote o que você viu lá. Um salvar só guarda o fornecedor, leva o
              custo para a conta de preço e recalcula a nota.
            </p>
          </CardHeader>
          <CardContent>
            <BrazilMatchPanel
              termos={data.brazil_terms ?? []}
              salvo={data.brazil_match}
              precoOrigem={p.price}
              moedaOrigem={p.currency}
              salvando={acoes.salvandoSemelhante}
              onSalvar={acoes.salvarSemelhante}
              onLimpar={acoes.limparSemelhante}
            />
          </CardContent>
        </Card>
      </Reveal>

      <Reveal as="section" className="mb-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Precificação</CardTitle>
            <p className="text-sm text-muted-foreground">
              Informe seus custos para saber o preço de venda, o CPA máximo que ainda dá lucro e se o produto se paga. O que
              você não informar usa o padrão das Configurações e aparece como estimado.
            </p>
          </CardHeader>
          <CardContent>
            <PrecificacaoPanel productId={p.id} />
          </CardContent>
        </Card>
      </Reveal>

      <Reveal as="section" className="mb-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Resultados de campanha</CardTitle>
            <p className="text-sm text-muted-foreground">
              Anote o que aconteceu quando você anunciou este produto. O app compara com o que tinha previsto.
            </p>
          </CardHeader>
          <CardContent>
            <CampaignResults productId={p.id} />
          </CardContent>
        </Card>
      </Reveal>

      <Reveal as="section" className="mb-6">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold">Criativos deste produto ({formatNumber(criativos.length)})</h2>
          <Button asChild variant="ghost" size="sm">
            <Link to={`/criativos?product_id=${p.id}`}>Ver na tela de criativos</Link>
          </Button>
        </div>
        {criativos.length === 0 ? (
          <EmptyState
            title="Nenhum criativo ainda"
            description="Quando algum anúncio apontar para a página deste produto, ele aparece aqui, do melhor para o pior."
          />
        ) : (
          <>
          {/* Cascata só na primeira leva; os de "Mostrar mais" já montam no lugar. */}
          <Stagger className="creative-grid" itemClassName="grid min-w-0">
            {criativosNaTela.map((c) => (
              <div
                key={c.id}
                className={cn('relative rounded-lg', c.id === melhorId && 'ring-2 ring-aviso ring-offset-2 ring-offset-background')}
              >
                {c.id === melhorId ? (
                  <span className="absolute -top-2.5 left-3 z-10 inline-flex items-center gap-1 rounded-full bg-aviso px-2 py-0.5 text-2xs font-semibold text-aviso-foreground">
                    <Trophy weight="bold" className="size-3" />
                    Melhor criativo
                  </span>
                ) : null}
                <CreativeCard creative={c} />
              </div>
            ))}
          </Stagger>
          {faltam > 0 ? (
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm text-muted-foreground" aria-live="polite">
                Mostrando {formatNumber(criativosNaTela.length)} de {formatNumber(criativos.length)}, do melhor para o pior
              </p>
              <Button variant="outline" size="sm" onClick={() => setVisiveis((n) => n + CRIATIVOS_POR_VEZ)}>
                <CaretDown weight="bold" />
                Mostrar mais {formatNumber(Math.min(CRIATIVOS_POR_VEZ, faltam))}
              </Button>
            </div>
          ) : null}
          </>
        )}
      </Reveal>

      <Reveal as="section">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Páginas que anunciam ({formatNumber(paginas.length)})</CardTitle>
          </CardHeader>
          <CardContent>
            {paginas.length === 0 ? (
              <p className="text-sm text-muted-foreground">Nenhuma página anunciante foi ligada a este produto ainda.</p>
            ) : (
              <div className="rounded-lg border">
                <Table>
                  <TableHeader>
                    <TableRow className="hover:bg-transparent">
                      <TableHead>Página</TableHead>
                      <TableHead className="text-right">Curtidas</TableHead>
                      <TableHead className="text-right">Criativos ativos</TableHead>
                      <TableHead>Acompanhamento</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {paginas.map((pg) => (
                      <TableRow key={pg.id}>
                        <TableCell className="font-medium">
                          <Link to={`/paginas/${pg.id}`} className="hover:underline">
                            {pg.name}
                          </Link>
                        </TableCell>
                        <TableCell className="text-right tabular-nums">
                          {pg.like_count !== null && pg.like_count !== undefined ? formatNumber(pg.like_count) : SEM_DADO}
                        </TableCell>
                        <TableCell className="text-right tabular-nums">
                          {pg.active_creatives !== null && pg.active_creatives !== undefined
                            ? formatNumber(pg.active_creatives)
                            : SEM_DADO}
                        </TableCell>
                        <TableCell>{trackingLabel(pg.tracking)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </CardContent>
        </Card>
      </Reveal>
    </div>
  )
}
