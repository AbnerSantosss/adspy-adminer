import { useId, useRef, useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  Binoculars,
  Broadcast,
  CalendarDots,
  CaretDown,
  CaretLeft,
  CaretRight,
  SlidersHorizontal,
  ArrowUpRight,
  Eye,
  Stack,
  Fire,
  Flask,
  Hourglass,
  Info,
  ListNumbers,
  MagnifyingGlass,
  TrendUp,
  Trophy,
  X,
  Warning,
  type Icon,
} from '@phosphor-icons/react'
import { ErrorState } from '@/components/common/ErrorState'
import { Skeleton } from '@/components/common/Skeleton'
import { CompactCreativeCard } from '@/components/creative/CompactCreativeCard'
import { CreativeCard } from '@/components/creative/CreativeCard'
import { MarketSelect } from '@/components/layout/MarketSelect'
import { useNomeDoMercado } from '@/hooks/useMercado'
import { PageHeader } from '@/components/layout/PageHeader'
import { Secao, type TomDaSecao } from '@/components/layout/Secao'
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
import { AnimatedNumber, Reveal, Stagger } from '@/lib/motion'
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
      <Secao
        tom="destaque"
        titulo="Comece em três passos"
        descricao="Faça na ordem: o painel se preenche depois da primeira coleta."
        icone={<ListNumbers size={18} />}
        contagem={`${PASSOS.length} passos`}
      >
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
      </Secao>
    </div>
  )
}

/** Mostra só os primeiros itens; o resto abre no lugar, sem sair da tela. */
function ComMais<T>({
  itens,
  limite,
  children,
}: {
  itens: T[]
  limite: number
  children: (visiveis: T[]) => ReactNode
}) {
  const [tudo, setTudo] = useState(false)
  const resto = itens.length - limite
  return (
    <>
      {children(tudo ? itens : itens.slice(0, limite))}
      {resto > 0 ? (
        <Button variant="ghost" size="sm" className="mt-1" aria-expanded={tudo} onClick={() => setTudo((v) => !v)}>
          {tudo ? 'Mostrar menos' : `Mostrar mais ${resto}`}
          <CaretDown weight="duotone" className={cn('transition-transform', tudo && 'rotate-180')} />
        </Button>
      ) : null}
    </>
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
  acao?: ReactNode
  /** Fundo da seção pelo sentido do bloco (campeões = positivo, crescendo = quente). O trilho principal usa sempre `destaque`. */
  tom?: TomDaSecao
  /** Pílula ao lado do título, ex.: "12 criativos". */
  contagem?: string
  /** Blocos de criativos: o primeiro com dado vira o trilho principal, os outros ficam compactos. */
  criativos?: CreativeListItem[]
  /** Conteúdo dos blocos que não são de criativos. */
  conteudo?: ReactNode
}

/** Seção principal: trilho horizontal com o cartão completo. As setas ficam no cabeçalho. */
function Trilho({ bloco, itens }: { bloco: BlocoDoPainel; itens: CreativeListItem[] }) {
  const rail = useRef<HTMLUListElement>(null)
  const scroll = (direction: number) => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    rail.current?.scrollBy({ left: direction * (rail.current.clientWidth * .85), behavior: reduced ? 'auto' : 'smooth' })
  }
  return (
    <Secao
      tom="destaque"
      titulo={bloco.titulo}
      descricao={bloco.descricao}
      icone={<bloco.icon size={18} />}
      contagem={`${itens.length} ${itens.length === 1 ? 'destaque' : 'destaques'}`}
      acao={
        <>
          <Button variant="outline" size="icon" className="size-10 rounded-xl" aria-label="Ver destaques anteriores" onClick={() => scroll(-1)}>
            <CaretLeft size={18} />
          </Button>
          <Button variant="outline" size="icon" className="size-10 rounded-xl" aria-label="Ver próximos destaques" onClick={() => scroll(1)}>
            <CaretRight size={18} />
          </Button>
          {bloco.acao}
        </>
      }
    >
      <ul ref={rail} className="creative-rail" aria-label={bloco.titulo} tabIndex={0}>
        {itens.map((c) => (
          <li key={c.id}>
            <CreativeCard creative={c} />
          </li>
        ))}
      </ul>
    </Secao>
  )
}

/** Seção secundária: título menor e conteúdo enxuto, para dividir a linha com outra. */
function BlocoCompacto({ bloco, tom, className }: { bloco: BlocoDoPainel; tom: TomDaSecao; className?: string }) {
  return (
    <Secao
      tom={tom}
      compacta
      titulo={bloco.titulo}
      descricao={bloco.descricao}
      icone={<bloco.icon size={18} />}
      contagem={bloco.contagem}
      acao={bloco.acao}
      className={cn('h-full min-w-0', className)}
    >
      {bloco.criativos ? <GradeCompacta itens={bloco.criativos} /> : bloco.conteudo}
    </Secao>
  )
}

const TONS_COLORIDOS: TomDaSecao[] = ['destaque', 'quente', 'positivo', 'aviso']

/**
 * Tom de cada bloco secundário sem repetir cor com o vizinho. A grade tem duas colunas no `lg`
 * (com número ímpar, o primeiro ocupa a linha toda) e uma no celular. Quem repetiria a cor do bloco
 * ao lado ou do de cima vira `faixa`.
 */
function tonsSemRepetir(blocos: BlocoDoPainel[], impar: boolean): TomDaSecao[] {
  const tons: TomDaSecao[] = []
  blocos.forEach((b, i) => {
    const desejado = b.tom ?? 'faixa'
    const deCima = impar ? (i <= 2 ? 0 : i - 2) : i - 2
    const vizinhos = [i - 1, deCima].filter((v) => v >= 0 && v < i).map((v) => tons[v])
    const repete = TONS_COLORIDOS.includes(desejado) && vizinhos.includes(desejado)
    tons.push(repete ? 'faixa' : desejado)
  })
  return tons
}

function GradeCompacta({ itens }: { itens: CreativeListItem[] }) {
  return (
    <ComMais itens={itens} limite={4}>
      {(visiveis) => (
        <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,260px),1fr))] gap-2">
          {visiveis.map((c) => (
            <li key={c.id} className="min-w-0">
              <CompactCreativeCard creative={c} />
            </li>
          ))}
        </ul>
      )}
    </ComMais>
  )
}

function Avisos({ alertas }: { alertas: NonNullable<TodayData['alerts']> }) {
  if (alertas.length === 0) return null
  return (
    <Secao
      tom="aviso"
      compacta
      titulo="Avisos"
      icone={<Warning size={18} />}
      contagem={alertas.length}
    >
      {/* Avisos em cascata curta (≤ 0,5 s no total). */}
      <Stagger className="grid gap-2">
        {alertas.map((a, i) => {
          const erro = a.level === 'erro'
          const Icone = erro ? Warning : Info
          return (
            <div
              key={`${a.code}-${i}`}
              role={erro ? 'alert' : 'status'}
              className={cn(
                'flex flex-wrap items-center gap-3 rounded-lg border bg-card px-4 py-3 text-sm',
                erro ? 'border-perigo/40 text-perigo' : 'border-aviso/40 text-aviso',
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
      </Stagger>
    </Secao>
  )
}

/** Uma linha só: os números do dia já estão na faixa do topo. */
function ResumoDaColeta({ coleta }: { coleta: NonNullable<TodayData['collect']> }) {
  const pausa = coleta.paused_until ? new Date(coleta.paused_until) : null
  const pausada = pausa !== null && !Number.isNaN(pausa.getTime()) && pausa > new Date()
  return (
    <Secao
      tom="faixa"
      compacta
      titulo="Situação da coleta"
      icone={<Broadcast size={18} />}
      acao={
        <Link to="/coleta?aba=execucoes" className="text-xs font-medium underline underline-offset-2">
          Ver as execuções
        </Link>
      }
    >
      <div className="flex flex-wrap items-center gap-x-6 gap-y-1 text-xs">
        <span className="text-muted-foreground">
          Última coleta:{' '}
          {coleta.last_run_at ? (
            <span className="font-semibold text-foreground" title={formatDateTime(coleta.last_run_at)}>
              {formatRelative(coleta.last_run_at)}
              {coleta.last_status ? <span className="font-normal text-muted-foreground"> · {runStatusLabel(coleta.last_status)}</span> : null}
            </span>
          ) : (
            'sem coleta ainda'
          )}
        </span>
        <span className="text-muted-foreground">
          Situação:{' '}
          <span className="font-semibold">
            {pausada ? (
              <span className="text-destructive">bloqueada até {formatDateTime(pausa)}</span>
            ) : (coleta.failing_streak ?? 0) > 0 ? (
              <span className="text-aviso">
                {coleta.failing_streak} {coleta.failing_streak === 1 ? 'falha seguida' : 'falhas seguidas'}
              </span>
            ) : (
              <span className="text-success">tudo certo</span>
            )}
          </span>
        </span>
      </div>
    </Secao>
  )
}

const FORMATOS_PADRAO = ['video', 'image', 'carousel']
const FORMATOS_ESCONDIDOS = ['page_like']
const IDIOMAS_PADRAO = ['pt', 'es', 'en']

/**
 * Faixa do topo: os quatro números do dia em uma linha e o botão dos filtros.
 * Os filtros valem para os criativos e para os produtos esquentando. Moram na URL.
 */
function FaixaDoDia({
  dados,
  filtros,
  onChange,
  onClear,
}: {
  dados?: TodayData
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
  // Com filtro ligado o painel já nasce aberto, para ficar claro por que a lista mudou.
  const [aberto, setAberto] = useState(ligados > 0)
  const idDoPainel = useId()

  const numeros: { rotulo: string; valor: number | null | undefined; dica: string; icon: Icon }[] = [
    { rotulo: 'Anúncios vistos hoje', valor: dados?.collect?.ads_seen_today, dica: 'Volume da coleta diária', icon: Stack },
    { rotulo: 'Campeões novos', valor: dados?.new_champions?.length, dica: 'Seleção das últimas 24 horas', icon: Trophy },
    { rotulo: 'Concorrentes com novidades', valor: dados?.competitor_news?.length, dica: 'Páginas monitoradas no painel', icon: Eye },
    { rotulo: 'Coletas hoje', valor: dados?.collect?.runs_today, dica: 'Execuções de hoje', icon: Broadcast },
  ]
  const dataReferencia = dados?.date ? new Date(`${dados.date.slice(0, 10)}T12:00:00`) : new Date()

  return (
    <Secao tom="filtros" compacta aria-label="Resumo do dia e filtros">
      <div className="day-strip flex flex-wrap items-center gap-x-6 gap-y-3 sm:flex-nowrap">
        <dl
          aria-label="Resumo do dia"
          className="grid min-w-0 flex-1 grid-cols-2 gap-x-5 gap-y-3 sm:flex sm:flex-wrap sm:items-center sm:gap-x-0"
        >
          {numeros.map((n) => (
            <div key={n.rotulo} className="day-strip-item flex min-w-0 items-center gap-3" title={n.dica}>
              <n.icon className="size-7 shrink-0 text-primary" aria-hidden="true" />
              <div className="flex min-w-0 flex-col">
                <dt className="order-2 min-w-0 text-xs text-foreground/80">{n.rotulo}</dt>
                {/* Herói da tela: os números do dia contam até o valor (mola sem passar do alvo). */}
                <dd className="font-display text-lg font-bold leading-tight tabular-nums">{n.valor == null ? '-' : <AnimatedNumber value={n.valor} />}</dd>
              </div>
            </div>
          ))}
        </dl>
        <span className="hidden items-center gap-2 whitespace-nowrap text-sm text-foreground/90 2xl:flex">
          <CalendarDots className="size-6 text-primary" aria-hidden="true" />
          {dataReferencia.toLocaleDateString('pt-BR', { day: 'numeric', month: 'long', timeZone: 'America/Fortaleza' })}
        </span>
        <Button
          variant="outline"
          className="h-11 w-full shrink-0 rounded-xl border-[1.5px] border-primary font-semibold shadow-[0_0_18px_hsl(var(--primary)/.18)] hover:bg-primary/10 sm:w-auto"
          aria-expanded={aberto}
          aria-controls={idDoPainel}
          onClick={() => setAberto((v) => !v)}
        >
          <SlidersHorizontal size={18} aria-hidden="true" />
          Personalizar resultados
          {ligados > 0 ? ` · ${ligados} ${ligados === 1 ? 'filtro ativo' : 'filtros ativos'}` : ''}
          <CaretDown weight="bold" aria-hidden="true" className={cn('transition-transform', aberto && 'rotate-180')} />
        </Button>
      </div>
      {aberto ? (
        <div id={idDoPainel} className="filter-panel mt-3 border-t">
          <div className="filter-fields pt-4">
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
            <Select
              aria-label="Nicho black: saúde e bem-estar"
              value={filtros.health_niche}
              onChange={(e) => onChange('health_niche', e.target.value)}
            >
              <option value="">Nicho black (saúde): desligado</option>
              {(opcoes?.health_niches ?? []).map((n) => (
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
        </div>
      ) : null}
    </Secao>
  )
}

const ATALHOS: { titulo: string; texto: string; to: string; icon: Icon }[] = [
  { titulo: 'Explore a biblioteca', texto: 'Descubra anúncios com sinais de escala', to: '/criativos', icon: Stack },
  { titulo: 'Modele uma ideia', texto: 'Da referência ao seu roteiro', to: '/modelar', icon: TrendUp },
  { titulo: 'Organize seus testes', texto: 'Acompanhe cada etapa da validação', to: '/esteira', icon: Flask },
]

/** Os três atalhos do fluxo de trabalho, em formato compacto, no pé da página. */
function Atalhos() {
  return (
    <Secao
      tom="faixa"
      compacta
      titulo="Próximos passos"
      descricao="Siga o fluxo de trabalho a partir do que você viu hoje."
      icone={<ArrowUpRight size={18} />}
    >
      <nav aria-label="Fluxo de trabalho" className="grid gap-2 sm:grid-cols-3">
        {ATALHOS.map((a) => (
          <Link
            key={a.to}
            to={a.to}
            className="flex min-w-0 items-center gap-3 rounded-lg border bg-card px-3 py-2 transition-colors hover:border-primary/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <a.icon className="size-5 text-primary" weight="duotone" aria-hidden="true" />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-xs font-semibold">{a.titulo}</span>
              <span className="block truncate text-2xs text-muted-foreground">{a.texto}</span>
            </span>
            <ArrowUpRight className="size-4 text-muted-foreground" weight="duotone" aria-hidden="true" />
          </Link>
        ))}
      </nav>
    </Secao>
  )
}

/** Blocos sem nada: uma linha por bloco, no fim da página, para não empurrar o que tem dado. */
function SemNovidades({ blocos }: { blocos: BlocoDoPainel[] }) {
  if (blocos.length === 0) return null
  return (
    <Secao
      tom="filtros"
      compacta
      titulo="Sem novidades agora"
      icone={<Hourglass size={18} />}
      contagem={`${blocos.length} ${blocos.length === 1 ? 'bloco' : 'blocos'}`}
    >
      <ul className="divide-y">
        {blocos.map((b) => (
          <li key={b.chave} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-1 py-2.5 text-sm">
            <b.icon className="size-4 shrink-0 text-muted-foreground" weight="duotone" />
            <span className="font-medium">{b.titulo}</span>
            <span className="min-w-0 flex-1 text-muted-foreground">{b.vazio}</span>
            {b.acao}
          </li>
        ))}
      </ul>
    </Secao>
  )
}

function Painel({ dados, mercado, filtros }: { dados: TodayData; mercado: string; filtros: TodayFilters }) {
  const emAlta = dados.trending ?? []
  const campeoes = dados.new_champions ?? []
  const ascensao = dados.rising ?? []
  const concorrentes = dados.competitor_news ?? []
  const produtos = dados.heating_products ?? []
  const filtrado = TODAY_FILTER_KEYS.some((k) => filtros[k])
  const comFiltro = filtrado ? ' com estes filtros' : ''
  // Os atalhos para a grade levam os mesmos filtros do painel.
  const grade = (extra: Record<string, string | number | boolean>) => `/criativos${qs({ ...extra, ...filtros })}`
  const atalho = (to: string, rotulo: string) => (
    <Button asChild variant="ghost" size="sm" className="font-semibold">
      <Link to={to}>
        {rotulo} <ArrowUpRight weight="bold" />
      </Link>
    </Button>
  )

  const conta = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`

  const blocos: BlocoDoPainel[] = [
    {
      chave: 'em-alta',
      titulo: 'Em alta agora',
      descricao: `Anúncios novos que mais ganharam variações entre uma coleta e outra. Mercado: ${mercado}.`,
      icon: Fire,
      vazio: `Nenhum criativo em alta${comFiltro}. O crescimento só aparece depois de duas coletas do mesmo anúncio.`,
      temDados: emAlta.length > 0,
      tom: 'quente',
      contagem: conta(emAlta.length, 'criativo', 'criativos'),
      acao: atalho(grade({ growing: true, min_ads: 3, max_days: 14, sort: 'growth' }), 'Ver todos em alta'),
      criativos: emAlta,
    },
    {
      chave: 'campeoes',
      titulo: 'Campeões novos',
      descricao: 'Criativos que ganharam o selo de campeão nas últimas 24 horas.',
      icon: Trophy,
      vazio: `Nenhum campeão novo nas últimas 24 h${comFiltro}.`,
      temDados: campeoes.length > 0,
      tom: 'positivo',
      contagem: conta(campeoes.length, 'campeão', 'campeões'),
      acao: atalho(grade({ badge: 'campeao' }), 'Ver todos os campeões'),
      criativos: campeoes,
    },
    {
      chave: 'ascensao',
      titulo: 'Em ascensão',
      descricao: 'Criativos que estão crescendo mais rápido.',
      icon: TrendUp,
      vazio: `Nenhum criativo em ascensão${comFiltro}.`,
      temDados: ascensao.length > 0,
      tom: 'quente',
      contagem: conta(ascensao.length, 'criativo', 'criativos'),
      acao: atalho(grade({ badge: 'ascensao' }), 'Ver todos'),
      criativos: ascensao,
    },
    {
      chave: 'concorrentes',
      titulo: 'Novidades dos concorrentes',
      descricao: 'O que cada página vigiada fez desde a última coleta. Os filtros não valem aqui.',
      icon: Binoculars,
      vazio: 'Nenhuma novidade dos concorrentes por enquanto.',
      temDados: concorrentes.length > 0,
      tom: 'faixa',
      contagem: conta(concorrentes.length, 'página', 'páginas'),
      acao: atalho('/concorrentes', 'Ver concorrentes'),
      conteudo: (
        <ComMais itens={concorrentes} limite={5}>
          {(visiveis) => (
            <ul className="today-competitors divide-y rounded-lg border bg-card">
              {visiveis.map((c) => (
                <li key={c.competitor_id}>
                  <Link
                    to={`/concorrentes/${c.competitor_id}`}
                    className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-sm hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <span className="min-w-0 truncate font-medium">{c.name}</span>
                    <span className="shrink-0 tabular-nums text-muted-foreground">
                      <span className="text-success">+{c.new_ads} {c.new_ads === 1 ? 'novo' : 'novos'}</span>
                      {' · '}
                      <span className="text-perigo">−{c.paused_ads} {c.paused_ads === 1 ? 'pausado' : 'pausados'}</span>
                      {' · '}
                      <span className="text-aviso">↑{c.scaled} {c.scaled === 1 ? 'escalado' : 'escalados'}</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </ComMais>
      ),
    },
    {
      chave: 'produtos',
      titulo: 'Produtos esquentando',
      descricao: 'Os que mais subiram de temperatura em 24 horas.',
      icon: Fire,
      vazio: `Nenhum produto esquentando${comFiltro}.`,
      temDados: produtos.length > 0,
      tom: 'quente',
      contagem: conta(produtos.length, 'produto', 'produtos'),
      acao: atalho('/produtos', 'Ver produtos quentes'),
      conteudo: (
        <ComMais itens={produtos} limite={5}>
          {(visiveis) => (
            <ul className="today-products divide-y rounded-lg border bg-card">
              {visiveis.map((p) => {
                const nome = p.name?.trim() || `Produto ${p.id}`
                const delta = p.delta_24h
                return (
                  <li key={p.id} className="flex items-center gap-3 px-4 py-2">
                    <Link
                      to={`/produtos/${p.id}`}
                      className="flex min-w-0 flex-1 items-center gap-3 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      <ProductImage
                        src={p.image_url}
                        creativeId={p.main_creative?.id}
                        thumbUrl={p.main_creative?.thumb_url}
                        alt={nome}
                        className="size-10"
                      />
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
                        delta == null ? 'text-muted-foreground' : delta > 0 ? 'text-success' : 'text-perigo',
                      )}
                      title="Variação da temperatura em 24 horas"
                    >
                      {delta == null ? '—' : `${delta > 0 ? '+' : ''}${formatNumber(Math.round(delta))} °C`}
                    </span>
                  </li>
                )
              })}
            </ul>
          )}
        </ComMais>
      ),
    },
  ]

  const cheios = blocos.filter((b) => b.temDados)
  // O primeiro bloco de criativos com dado ganha o trilho grande; o resto fica compacto, dois por linha.
  const principal = cheios.find((b) => b.criativos)
  const secundarios = cheios.filter((b) => b !== principal)
  const impar = secundarios.length % 2 === 1
  const tons = tonsSemRepetir(secundarios, impar)
  const vazios = blocos.filter((b) => !b.temDados)

  // Ordem da página: primeiro o que tem dado; blocos vazios, coleta e avisos de erro ficam no fim.
  // Cada bloco revela uma vez ao entrar na tela (Reveal); voltar a rolar não reanima.
  return (
    <div className="pilha-de-secoes">
      {principal?.criativos ? (
        <Reveal className="min-w-0">
          <Trilho bloco={principal} itens={principal.criativos} />
        </Reveal>
      ) : null}
      {secundarios.length > 0 ? (
        <div className="grid gap-[18px] lg:grid-cols-2">
          {secundarios.map((b, i) => (
            <Reveal key={b.chave} className={cn('min-w-0', impar && i === 0 && 'lg:col-span-2')}>
              <BlocoCompacto bloco={b} tom={tons[i]} />
            </Reveal>
          ))}
        </div>
      ) : null}
      {/* Sem o invólucro vazio: ele contaria como uma linha a mais no `gap` do painel. */}
      {vazios.length > 0 ? (
        <Reveal className="min-w-0">
          <SemNovidades blocos={vazios} />
        </Reveal>
      ) : null}
      {dados.collect ? (
        <Reveal className="min-w-0">
          <ResumoDaColeta coleta={dados.collect} />
        </Reveal>
      ) : null}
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
    health_niche: sp.get('health_niche') ?? '',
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
        {/* Mesmas caixas de seção da tela pronta, para nada pular quando os dados chegam. */}
        <div className="pilha-de-secoes" aria-busy="true">
          <Secao tom="filtros" compacta aria-label="Carregando o resumo do dia">
            <Skeleton className="h-11 w-full" />
          </Secao>
          <Secao tom="destaque" aria-label="Carregando os destaques">
            <Skeleton className="mb-3 h-7 w-56 max-w-full" />
            <Skeleton className="h-80 w-full" />
          </Secao>
          <div className="grid gap-[18px] lg:grid-cols-2">
            <Secao tom="positivo" compacta aria-label="Carregando os campeões">
              <Skeleton className="mb-2 h-5 w-40 max-w-full" />
              <Skeleton className="h-40 w-full" />
            </Secao>
            <Secao tom="quente" compacta aria-label="Carregando o que está crescendo">
              <Skeleton className="mb-2 h-5 w-40 max-w-full" />
              <Skeleton className="h-40 w-full" />
            </Secao>
          </div>
        </div>
      </div>
    )
  }

  if (data?.empty) return <PassoAPasso />

  // Erro ao carregar: a faixa do topo continua em cima e a mensagem de erro vai para o fim.
  return (
    <div>
      <OverviewIntro />
      <div className="pilha-de-secoes min-w-0">
        <FaixaDoDia dados={data} filtros={filtros} onChange={mudar} onClear={limpar} />
        {data ? <Painel dados={data} mercado={nomeDoMercado} filtros={filtros} /> : null}
        {isError ? (
          <ErrorState message={error instanceof Error ? error.message : undefined} onRetry={() => refetch()} />
        ) : null}
        <Atalhos />
      </div>
    </div>
  )
}
