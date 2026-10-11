import { useRef, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  Binoculars,
  CaretDown,
  CaretLeft,
  CaretRight,
  SlidersHorizontal,
  ArrowUpRight,
  Eye,
  Fire,
  Hourglass,
  RocketLaunch,
  Info,
  MagnifyingGlass,
  TrendUp,
  Trophy,
  X,
  Warning,
  type Icon,
} from '@phosphor-icons/react'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
import { CreativeCard } from '@/components/creative/CreativeCard'
import { MarketSelect, useNomeDoMercado } from '@/components/layout/MarketSelect'
import { PageHeader } from '@/components/layout/PageHeader'
import { OverviewIntro } from '@/components/layout/OverviewIntro'
import { ProductImage } from '@/components/product/ProductCardView'
import { Thermometer } from '@/components/product/Thermometer'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { useMetaOptions } from '@/hooks/useMetaOptions'
import { TODAY_FILTER_KEYS, useToday, type TodayFilters } from '@/hooks/useToday'
import { qs } from '@/lib/api'
import { OFFER_TYPE_OPTIONS } from '@/lib/filters'
import {
  formatDateTime,
  formatName,
  formatNumber,
  formatRelative,
  languageName,
  runStatusLabel,
  SEM_DADO,
} from '@/lib/format'
import { useMarket } from '@/lib/market'
import type { CreativeListItem, TodayData } from '@/lib/types'
import { cn } from '@/lib/utils'

interface Passo {
  numero: number
  titulo: string
  texto: string
  icon: Icon
  botao: string
  to: string
}

const PASSOS: Passo[] = [
  {
    numero: 1,
    titulo: 'Cadastre palavras-chave',
    texto: 'Diga o que o sistema deve procurar, por exemplo “escova alisadora”. Pode colar vários termos de uma vez.',
    icon: MagnifyingGlass,
    botao: 'Cadastrar palavras-chave',
    to: '/coleta',
  },
  {
    numero: 2,
    titulo: 'Cadastre concorrentes',
    texto: 'Informe as páginas que você quer vigiar para ver o que elas lançam, pausam e escalam.',
    icon: Eye,
    botao: 'Cadastrar concorrentes',
    to: '/concorrentes',
  },
  {
    numero: 3,
    titulo: 'Aguarde a primeira coleta',
    texto: 'Depois da primeira rodada, os criativos aparecem na grade e este painel começa a se preencher.',
    icon: Hourglass,
    botao: 'Ver as execuções',
    to: '/coleta?aba=execucoes',
  },
]

function PassoAPasso() {
  return (
    <div>
      <PageHeader
        title="Hoje"
        description="O resumo do que mudou desde a última vez. Ainda não há dados, então comece pelos três passos abaixo."
      />
      <div className="grid gap-4 md:grid-cols-3">
        {PASSOS.map((p) => (
          <Card key={p.numero} className="flex flex-col">
            <CardHeader>
              <div className="mb-1 flex items-center gap-3">
                <span className="flex size-8 items-center justify-center rounded-full bg-primary text-sm font-bold text-primary-foreground">
                  {p.numero}
                </span>
                <p.icon className="size-5 text-muted-foreground" weight="duotone" />
              </div>
              <CardTitle className="text-base">{p.titulo}</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-1 flex-col gap-4">
              <p className="text-sm text-muted-foreground">{p.texto}</p>
              <Button asChild variant={p.numero === 1 ? 'default' : 'outline'} className="mt-auto self-start">
                <Link to={p.to}>{p.botao}</Link>
              </Button>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  )
}

function Bloco({
  titulo,
  descricao,
  icon: Icon,
  children,
  acao,
}: {
  titulo: string
  descricao?: string
  icon: Icon
  children: ReactNode
  acao?: ReactNode
}) {
  return (
    <section className="dashboard-section">
      <div className="section-heading">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <Icon className="size-4 text-muted-foreground" weight="duotone" />
            {titulo}
          </h2>
          {descricao ? <p className="text-xs text-muted-foreground">{descricao}</p> : null}
        </div>
        {acao}
      </div>
      {children}
    </section>
  )
}

function FilaDeCriativos({ itens }: { itens: CreativeListItem[] }) {
  const rail = useRef<HTMLUListElement>(null)
  const scroll = (direction: number) => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    rail.current?.scrollBy({ left: direction * (rail.current.clientWidth * .85), behavior: reduced ? 'auto' : 'smooth' })
  }
  return (
    <div className="min-w-0">
    <ul ref={rail} className="creative-rail" aria-label="Criativos em destaque" tabIndex={0}>
      {itens.map((c) => (
        <li key={c.id}>
          <CreativeCard creative={c} />
        </li>
      ))}
    </ul>
    <div className="mt-2 flex items-center justify-between"><span className="text-xs text-muted-foreground">{itens.length} destaques nesta seleção</span><div className="flex gap-1"><Button variant="outline" size="icon" aria-label="Ver destaques anteriores" onClick={() => scroll(-1)}><CaretLeft weight="duotone" /></Button><Button variant="outline" size="icon" aria-label="Ver próximos destaques" onClick={() => scroll(1)}><CaretRight weight="duotone" /></Button></div></div>
    </div>
  )
}

function Avisos({ alertas }: { alertas: NonNullable<TodayData['alerts']> }) {
  if (alertas.length === 0) return null
  return (
    <section aria-label="Avisos" className="grid gap-2">
      {alertas.map((a, i) => {
        const erro = a.level === 'erro'
        const Icone = erro ? Warning : Info
        return (
          <div
            key={`${a.code}-${i}`}
            role={erro ? 'alert' : 'status'}
            className={cn(
              'flex flex-wrap items-center gap-3 rounded-lg border px-4 py-3 text-sm',
              erro
                ? 'border-red-500/40 bg-red-500/10 text-red-700 dark:text-red-300'
                : 'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300',
            )}
          >
            <Icone className="size-4 shrink-0" weight="duotone" />
            <span className="min-w-0 flex-1">{a.message}</span>
            <Link to="/coleta?aba=saude" className="shrink-0 text-xs font-medium underline underline-offset-2">
              Ver a saúde da coleta
            </Link>
          </div>
        )
      })}
    </section>
  )
}

function ResumoDaColeta({ coleta }: { coleta: NonNullable<TodayData['collect']> }) {
  const pausa = coleta.paused_until ? new Date(coleta.paused_until) : null
  const pausada = pausa !== null && !Number.isNaN(pausa.getTime()) && pausa > new Date()
  const dado = (rotulo: string, valor: ReactNode) => (
    <div>
      <dt className="text-xs text-muted-foreground">{rotulo}</dt>
      <dd className="text-sm font-semibold">{valor}</dd>
    </div>
  )
  return (
    <Card>
      <CardContent className="pt-6">
        <dl className="grid grid-cols-2 gap-4 md:grid-cols-4">
          {dado(
            'Última coleta',
            coleta.last_run_at ? (
              <span title={formatDateTime(coleta.last_run_at)}>
                {formatRelative(coleta.last_run_at)}
                {coleta.last_status ? (
                  <span className="font-normal text-muted-foreground"> · {runStatusLabel(coleta.last_status)}</span>
                ) : null}
              </span>
            ) : (
              <span className="font-normal text-muted-foreground">sem coleta ainda</span>
            ),
          )}
          {dado('Anúncios vistos hoje', coleta.ads_seen_today == null ? SEM_DADO : formatNumber(coleta.ads_seen_today))}
          {dado('Execuções hoje', coleta.runs_today == null ? SEM_DADO : formatNumber(coleta.runs_today))}
          {dado(
            'Situação',
            pausada ? (
              <span className="text-red-500">bloqueada até {formatDateTime(pausa)}</span>
            ) : (coleta.failing_streak ?? 0) > 0 ? (
              <span className="text-amber-500">
                {coleta.failing_streak} {coleta.failing_streak === 1 ? 'falha seguida' : 'falhas seguidas'}
              </span>
            ) : (
              <span className="text-emerald-500">tudo certo</span>
            ),
          )}
        </dl>
      </CardContent>
    </Card>
  )
}

const FORMATOS_PADRAO = ['video', 'image', 'carousel']
const FORMATOS_ESCONDIDOS = ['page_like']
const IDIOMAS_PADRAO = ['pt', 'es', 'en']

/** Filtros do painel: valem para os criativos e para os produtos esquentando. Moram na URL. */
function Filtros({
  filtros,
  onChange,
  onClear,
}: {
  filtros: TodayFilters
  onChange: (chave: keyof TodayFilters, valor: string) => void
  onClear: () => void
}) {
  const { data: opcoes } = useMetaOptions()
  const formatos = (opcoes?.formats?.length ? opcoes.formats : FORMATOS_PADRAO).filter(
    (f) => !FORMATOS_ESCONDIDOS.includes(f.toLowerCase()),
  )
  const idiomas = opcoes?.languages?.length ? opcoes.languages.map((l) => l.value) : IDIOMAS_PADRAO
  const ligados = TODAY_FILTER_KEYS.filter((k) => filtros[k]).length

  return (
    <details className="filter-panel today-filters border bg-card" open={ligados > 0 || undefined}>
      <summary><SlidersHorizontal size={17} weight="duotone" aria-hidden="true" />Personalizar resultados{ligados > 0 ? ` · ${ligados} ${ligados === 1 ? "filtro ativo" : "filtros ativos"}` : ''}<CaretDown size={17} weight="duotone" aria-hidden="true" /></summary>
      <div className="filter-fields">
      <MarketSelect />
      <Select
        aria-label="Tipo de oferta"
        value={filtros.offer_type}
        onChange={(e) => onChange('offer_type', e.target.value)}
      >
        <option value="">Todos os tipos de oferta</option>
        {(opcoes?.offer_types?.length ? opcoes.offer_types : OFFER_TYPE_OPTIONS).map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </Select>
      <Select
        aria-label="Nicho adulto"
        value={filtros.adult_niche}
        onChange={(e) => onChange('adult_niche', e.target.value)}
      >
        <option value="">Nicho adulto: desligado</option>
        {(opcoes?.adult_niches ?? []).map((n) => (
          <option key={n.value} value={n.value}>
            {n.label}
          </option>
        ))}
      </Select>
      <Select aria-label="Formato" value={filtros.format} onChange={(e) => onChange('format', e.target.value)}>
        <option value="">Todos os formatos</option>
        {formatos.map((f) => (
          <option key={f} value={f}>
            {formatName(f, opcoes?.format_labels)}
          </option>
        ))}
      </Select>
      <Select
        aria-label="Idioma do anúncio"
        value={filtros.language}
        onChange={(e) => onChange('language', e.target.value)}
      >
        <option value="">Todos os idiomas</option>
        {idiomas.map((l) => (
          <option key={l} value={l}>
            {languageName(l)}
          </option>
        ))}
      </Select>
      {ligados > 0 ? (
        <Button variant="ghost" size="sm" className="ml-auto" onClick={onClear}>
          <X weight="duotone" />
          Limpar filtros ({ligados})
        </Button>
      ) : null}
      </div>
    </details>
  )
}

interface BlocoDoPainel {
  chave: string
  titulo: string
  descricao: string
  icon: Icon
  /** Texto curto mostrado no rodapé quando o bloco não tem nada. */
  vazio: string
  temDados: boolean
  /** Bloco estreito: divide a linha com outro estreito. */
  estreito?: boolean
  acao?: ReactNode
  conteudo: ReactNode
}

/** Blocos sem nada: uma linha por bloco, no fim da página, para não empurrar o que tem dado. */
function SemNovidades({ blocos }: { blocos: BlocoDoPainel[] }) {
  if (blocos.length === 0) return null
  return (
    <section aria-label="Sem novidades agora">
      <h2 className="mb-2 text-sm font-semibold text-muted-foreground">Sem novidades agora</h2>
      <ul className="divide-y rounded-lg border border-dashed">
        {blocos.map((b) => (
          <li key={b.chave} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2.5 text-sm">
            <b.icon className="size-4 shrink-0 text-muted-foreground" weight="duotone" />
            <span className="font-medium">{b.titulo}</span>
            <span className="min-w-0 flex-1 text-muted-foreground">{b.vazio}</span>
            {b.acao}
          </li>
        ))}
      </ul>
    </section>
  )
}

function Painel({ dados, mercado, filtros }: { dados: TodayData; mercado: string; filtros: TodayFilters }) {
  const emAlta = dados.trending ?? []
  const campeoes = dados.new_champions ?? []
  const ascensao = dados.rising ?? []
  const concorrentes = dados.competitor_news ?? []
  const produtos = (dados.heating_products ?? []).slice(0, 5)
  const filtrado = TODAY_FILTER_KEYS.some((k) => filtros[k])
  const comFiltro = filtrado ? ' com estes filtros' : ''
  // Os atalhos para a grade levam os mesmos filtros do painel.
  const grade = (extra: Record<string, string | number | boolean>) => `/criativos${qs({ ...extra, ...filtros })}`
  const atalho = (to: string, rotulo: string) => (
    <Button asChild variant="ghost" size="sm">
      <Link to={to}>
        {rotulo} <ArrowUpRight weight="duotone" />
      </Link>
    </Button>
  )

  const blocos: BlocoDoPainel[] = [
    {
      chave: 'em-alta',
      titulo: 'Em alta agora',
      descricao: `Anúncios novos que mais ganharam variações entre uma coleta e outra. Mercado: ${mercado}.`,
      icon: RocketLaunch,
      vazio: `Nenhum criativo em alta${comFiltro}. O crescimento só aparece depois de duas coletas do mesmo anúncio.`,
      temDados: emAlta.length > 0,
      acao: atalho(grade({ growing: true, min_ads: 3, max_days: 14, sort: 'growth' }), 'Ver todos em alta'),
      conteudo: <FilaDeCriativos itens={emAlta} />,
    },
    {
      chave: 'campeoes',
      titulo: 'Campeões novos',
      descricao: 'Criativos que ganharam o selo de campeão nas últimas 24 horas.',
      icon: Trophy,
      vazio: `Nenhum campeão novo nas últimas 24 h${comFiltro}.`,
      temDados: campeoes.length > 0,
      acao: atalho(grade({ badge: 'campeao' }), 'Ver todos os campeões'),
      conteudo: <FilaDeCriativos itens={campeoes} />,
    },
    {
      chave: 'ascensao',
      titulo: 'Em ascensão',
      descricao: 'Criativos que estão crescendo mais rápido.',
      icon: TrendUp,
      vazio: `Nenhum criativo em ascensão${comFiltro}.`,
      temDados: ascensao.length > 0,
      acao: atalho(grade({ badge: 'ascensao' }), 'Ver todos'),
      conteudo: <FilaDeCriativos itens={ascensao} />,
    },
    {
      chave: 'concorrentes',
      titulo: 'Novidades dos concorrentes',
      descricao: 'O que cada página vigiada fez desde a última coleta. Os filtros não valem aqui.',
      icon: Binoculars,
      vazio: 'Nenhuma novidade dos concorrentes por enquanto.',
      temDados: concorrentes.length > 0,
      estreito: true,
      conteudo: (
        <ul className="today-competitors divide-y rounded-lg border bg-card">
          {concorrentes.map((c) => (
            <li key={c.competitor_id}>
              <Link
                to={`/concorrentes/${c.competitor_id}`}
                className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <span className="min-w-0 truncate font-medium">{c.name}</span>
                <span className="shrink-0 tabular-nums text-muted-foreground">
                  <span className="text-emerald-500">+{c.new_ads} {c.new_ads === 1 ? 'novo' : 'novos'}</span>
                  {' · '}
                  <span className="text-red-500">−{c.paused_ads} {c.paused_ads === 1 ? 'pausado' : 'pausados'}</span>
                  {' · '}
                  <span className="text-amber-500">↑{c.scaled} {c.scaled === 1 ? 'escalado' : 'escalados'}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      ),
    },
    {
      chave: 'produtos',
      titulo: 'Produtos esquentando',
      descricao: 'Os que mais subiram de temperatura em 24 horas.',
      icon: Fire,
      vazio: `Nenhum produto esquentando${comFiltro}.`,
      temDados: produtos.length > 0,
      estreito: true,
      conteudo: (
        <ul className="today-products divide-y rounded-lg border bg-card">
          {produtos.map((p) => {
            const nome = p.name?.trim() || `Produto ${p.id}`
            const delta = p.delta_24h
            return (
              <li key={p.id} className="flex items-center gap-3 px-4 py-3">
                <Link
                  to={`/produtos/${p.id}`}
                  className="flex min-w-0 flex-1 items-center gap-3 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <ProductImage src={p.image_url} alt={nome} className="size-10" />
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium hover:underline">{nome}</span>
                    <span className="block text-xs text-muted-foreground">
                      {p.ads_active == null
                        ? `anúncios ativos: ${SEM_DADO}`
                        : `${formatNumber(p.ads_active)} ${p.ads_active === 1 ? 'anúncio ativo' : 'anúncios ativos'}`}
                    </span>
                  </span>
                </Link>
                <div className="w-28 shrink-0">
                  <Thermometer temperature={p.temperature} band={p.band} hideLabel />
                </div>
                <span
                  className={cn(
                    'w-16 shrink-0 text-right text-xs font-medium tabular-nums',
                    delta == null ? 'text-muted-foreground' : delta > 0 ? 'text-emerald-500' : 'text-red-500',
                  )}
                  title="Variação da temperatura em 24 horas"
                >
                  {delta == null ? '—' : `${delta > 0 ? '+' : ''}${formatNumber(Math.round(delta))} °C`}
                </span>
              </li>
            )
          })}
        </ul>
      ),
    },
  ]

  const desenhar = (b: BlocoDoPainel) => (
    <Bloco key={b.chave} titulo={b.titulo} descricao={b.descricao} icon={b.icon} acao={b.acao}>
      {b.conteudo}
    </Bloco>
  )
  const cheios = blocos.filter((b) => b.temDados)
  const largos = cheios.filter((b) => !b.estreito)
  const estreitos = cheios.filter((b) => b.estreito)

  // Ordem da página: primeiro o que tem dado; blocos vazios, coleta e avisos de erro ficam no fim.
  return (
    <div className="dashboard-panel">
      {largos.map(desenhar)}
      {estreitos.length > 0 ? (
        <div className={cn('grid gap-6', estreitos.length > 1 && 'lg:grid-cols-2')}>{estreitos.map(desenhar)}</div>
      ) : null}
      <SemNovidades blocos={blocos.filter((b) => !b.temDados)} />
      {dados.collect ? <ResumoDaColeta coleta={dados.collect} /> : null}
      <Avisos alertas={dados.alerts ?? []} />
    </div>
  )
}

export default function Today() {
  const mercado = useMarket()
  const nomeDoMercado = useNomeDoMercado(mercado)
  const [sp, setSp] = useSearchParams()
  const filtros: TodayFilters = {
    adult_niche: sp.get('adult_niche') ?? '',
    offer_type: sp.get('offer_type') ?? '',
    format: sp.get('format') ?? '',
    language: sp.get('language') ?? '',
  }
  const { data, isPending, isError, error, refetch } = useToday(mercado, filtros)

  function mudar(chave: keyof TodayFilters, valor: string) {
    setSp(
      (antes) => {
        const novo = new URLSearchParams(antes)
        if (valor) novo.set(chave, valor)
        else novo.delete(chave)
        return novo
      },
      { replace: true },
    )
  }

  function limpar() {
    setSp(
      (antes) => {
        const novo = new URLSearchParams(antes)
        for (const k of TODAY_FILTER_KEYS) novo.delete(k)
        return novo
      },
      { replace: true },
    )
  }

  if (isPending) {
    return (
      <div>
        <PageHeader title="Hoje" description="O resumo do que mudou desde a última vez." />
        <div className="grid gap-4">
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-64 w-full" />
          <Skeleton className="h-40 w-full" />
        </div>
      </div>
    )
  }

  if (data?.empty) return <PassoAPasso />

  // Erro ao carregar: os filtros continuam em cima e a mensagem de erro vai para o fim.
  return (
    <div>
      <OverviewIntro data={data} />
      <div className="min-w-0">
        <Filtros filtros={filtros} onChange={mudar} onClear={limpar} />
        {data ? <Painel dados={data} mercado={nomeDoMercado} filtros={filtros} /> : null}
        {isError ? (
          <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
        ) : null}
      </div>
    </div>
  )
}
