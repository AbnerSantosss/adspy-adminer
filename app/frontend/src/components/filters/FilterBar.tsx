import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { CaretDown, MagnifyingGlass, SlidersHorizontal, X } from '@phosphor-icons/react'
import { MarketSelect } from '@/components/layout/MarketSelect'
import { CategorySelect } from '@/components/opportunity/CategorySelect'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { Switch } from '@/components/ui/switch'
import { useMetaOptions } from '@/hooks/useMetaOptions'
import { useCollections } from '@/hooks/useCollections'
import { useCompetitors } from '@/hooks/useCompetitors'
import { usePage } from '@/hooks/usePages'
import { useProduct } from '@/hooks/useProducts'
import { nomeDaCategoria } from '@/lib/categories'
import { nomeDoProduto } from '@/lib/products'
import {
  activeFilterCount,
  DESTINATION_OPTIONS,
  LANDING_STATUS_OPTIONS,
  moreFilterCount,
  OFFER_TYPE_OPTIONS,
  STATUS_OPTIONS,
  type CreativeFilters,
} from '@/lib/filters'
import { formatDate, formatName, formatNumber, languageName } from '@/lib/format'
import { SELO_ORDEM, SELOS, isBadge } from '@/lib/selos'
import type { StatusFilter } from '@/lib/types'

interface FilterBarProps {
  /** Botões extras ao lado de "Mais filtros" (na Biblioteca, as Receitas). */
  extra?: ReactNode
  filters: CreativeFilters
  onChange: (patch: Partial<CreativeFilters>) => void
  onClear: () => void
}

const FORMATOS_PADRAO = ['video', 'image', 'carousel']
/** Formatos que não são anúncio de produto e só atrapalham a lista (plano v3, E-02). */
const FORMATOS_ESCONDIDOS = ['page_like']
const IDIOMAS_PADRAO = ['pt', 'es', 'en']

function comValorAtual(lista: string[], atual: string): string[] {
  return atual && !lista.some((v) => v.toUpperCase() === atual.toUpperCase()) ? [...lista, atual] : lista
}

/** Campo de número que só grava ao sair do campo ou apertar Enter (evita mexer na URL a cada tecla). */
export function NumberField({
  label,
  value,
  onCommit,
  placeholder,
}: {
  label: string
  value: number | null
  onCommit: (v: number | null) => void
  placeholder?: string
}) {
  const [texto, setTexto] = useState(value === null ? '' : String(value))
  const [anterior, setAnterior] = useState(value)
  if (value !== anterior) {
    setAnterior(value)
    setTexto(value === null ? '' : String(value))
  }

  function gravar() {
    const limpo = texto.trim()
    if (limpo === '') return value === null ? undefined : onCommit(null)
    const n = Number.parseInt(limpo, 10)
    if (!Number.isFinite(n) || n < 0) {
      setTexto(value === null ? '' : String(value))
      return
    }
    if (n !== value) onCommit(n)
  }

  return (
    <label className="grid gap-1 text-xs font-medium text-muted-foreground">
      {label}
      <Input
        type="number"
        min={0}
        inputMode="numeric"
        value={texto}
        placeholder={placeholder ?? 'sem limite'}
        onChange={(e) => setTexto(e.target.value)}
        onBlur={gravar}
        onKeyDown={(e) => {
          if (e.key === 'Enter') gravar()
        }}
        className="w-32"
      />
    </label>
  )
}

function FiltroDeLista({
  rotulo,
  todos,
  valor,
  opcoes,
  onChange,
}: {
  rotulo: string
  todos: string
  valor: string
  opcoes: string[] | { value: string; label: string }[]
  onChange: (v: string) => void
}) {
  const lista = opcoes.map((o) => (typeof o === 'string' ? { value: o, label: o } : o))
  if (valor && !lista.some((o) => o.value === valor)) lista.push({ value: valor, label: valor })
  return (
    <label className="grid gap-1 text-xs font-medium text-muted-foreground">
      {rotulo}
      <Select aria-label={rotulo} value={valor} onChange={(e) => onChange(e.target.value)}>
        <option value="">{todos}</option>
        {lista.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </Select>
    </label>
  )
}

function Chave({ rotulo, ligado, onChange }: { rotulo: string; ligado: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="flex cursor-pointer items-center gap-2 text-sm toque:min-h-11">
      <Switch checked={ligado} onCheckedChange={onChange} aria-label={rotulo} />
      {rotulo}
    </label>
  )
}

function Secao({ titulo, ajuda, children }: { titulo: string; ajuda?: string; children: ReactNode }) {
  return (
    <section className="grid gap-3 border-t pt-4 first:border-t-0 first:pt-0">
      <div>
        <h3 className="text-sm font-semibold">{titulo}</h3>
        {ajuda ? <p className="text-xs text-muted-foreground">{ajuda}</p> : null}
      </div>
      <div className="flex flex-wrap items-end gap-x-4 gap-y-3">{children}</div>
    </section>
  )
}

function ChipDeFiltro({ rotulo, nome, aoTirar }: { rotulo: string; nome?: string; aoTirar: () => void }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full border bg-muted px-2.5 py-1 text-xs">
      {nome ? (
        <>
          {rotulo}: <strong>{nome}</strong>
        </>
      ) : (
        <strong>{rotulo}</strong>
      )}
      <button
        type="button"
        aria-label={`Tirar o filtro: ${rotulo.toLowerCase()}`}
        className="rounded-full p-0.5 hover:bg-background"
        onClick={aoTirar}
      >
        <X weight="bold" className="size-3" />
      </button>
    </span>
  )
}

/**
 * Barra de filtros da grade (plano v3, E-01). Três níveis:
 * linha 1 com o que mais se usa (busca, mercado, tipo de oferta, formato, idioma),
 * depois as abas rápidas (na página) e por fim "Mais filtros" num painel lateral.
 * Todo filtro ligado aparece como etiqueta que sai com um clique.
 */
export function FilterBar({ filters, onChange, onClear, extra }: FilterBarProps) {
  const { data: opcoes } = useMetaOptions()

  // Texto da busca: edição local com envio após uma pausa na digitação.
  const [texto, setTexto] = useState(filters.q)
  const [qAnterior, setQAnterior] = useState(filters.q)
  if (filters.q !== qAnterior) {
    // A URL mudou por fora (botão voltar, busca global): acompanha.
    setQAnterior(filters.q)
    setTexto(filters.q)
  }

  useEffect(() => {
    if (texto.trim() === filters.q) return
    const t = window.setTimeout(() => onChange({ q: texto.trim() }), 400)
    return () => window.clearTimeout(t)
  }, [texto, filters.q, onChange])

  const rotulosDeFormato = opcoes?.format_labels
  const formatos = useMemo(() => {
    const base = (opcoes?.formats?.length ? opcoes.formats : FORMATOS_PADRAO).filter(
      (f) => !FORMATOS_ESCONDIDOS.includes(f.toLowerCase()),
    )
    return comValorAtual(base, filters.format[0] ?? '')
  }, [opcoes, filters.format])
  const idiomas = useMemo(() => {
    const base = opcoes?.languages?.length
      ? opcoes.languages.map((l) => ({ value: l.value, label: `${l.label} (${formatNumber(l.count)})` }))
      : IDIOMAS_PADRAO.map((v) => ({ value: v, label: languageName(v) }))
    const atual = filters.language[0]
    return atual && !base.some((l) => l.value === atual) ? [...base, { value: atual, label: languageName(atual) }] : base
  }, [opcoes, filters.language])
  const gatilhos = opcoes?.triggers ?? []
  const nichosAdultos = opcoes?.adult_niches ?? []
  const nichosSaude = opcoes?.health_niches ?? []
  const categorias = (opcoes?.page_categories ?? []).map((c) => ({
    value: c.value,
    label: `${c.label} (${formatNumber(c.count)})`,
  }))

  const total = activeFilterCount(filters)
  const nMais = moreFilterCount(filters)
  const [maisAberto, setMaisAberto] = useState(false)
  const pagina = usePage(filters.pageId)
  const produto = useProduct(filters.productId ?? undefined)
  const concorrentes = useCompetitors()
  const colecoes = useCollections()
  const concorrente = concorrentes.data?.items?.find((c) => c.id === filters.competitorId)
  const colecao = colecoes.data?.items?.find((c) => c.id === filters.collectionId)

  function alternarGatilho(valor: string) {
    onChange({
      trigger: filters.trigger.includes(valor) ? filters.trigger.filter((t) => t !== valor) : [...filters.trigger, valor],
    })
  }

  // Etiquetas dos filtros ligados (fora a busca e o mercado, que já aparecem na linha 1).
  const chips: { chave: string; rotulo: string; nome?: string; tirar: () => void }[] = []
  const chip = (chave: string, rotulo: string, nome: string | undefined, tirar: () => void) =>
    chips.push({ chave, rotulo, nome, tirar })
  if (filters.offerType)
    chip('tipo', 'Tipo de oferta', OFFER_TYPE_OPTIONS.find((o) => o.value === filters.offerType)?.label, () =>
      onChange({ offerType: '' }),
    )
  if (filters.adultNiche)
    chip('adulto', 'Nicho adulto', nichosAdultos.find((n) => n.value === filters.adultNiche)?.label ?? filters.adultNiche, () =>
      onChange({ adultNiche: '' }),
    )
  if (filters.healthNiche)
    chip('saude', 'Nicho black: saúde', nichosSaude.find((n) => n.value === filters.healthNiche)?.label ?? filters.healthNiche, () =>
      onChange({ healthNiche: '' }),
    )
  if (filters.format.length)
    chip('formato', 'Formato', filters.format.map((f) => formatName(f, rotulosDeFormato)).join(', '), () =>
      onChange({ format: [] }),
    )
  if (filters.language.length)
    chip('idioma', 'Idioma', filters.language.map(languageName).join(', '), () => onChange({ language: [] }))
  if (filters.status !== 'active')
    chip('situacao', 'Situação', STATUS_OPTIONS.find((o) => o.value === filters.status)?.label, () =>
      onChange({ status: 'active' }),
    )
  if (filters.badge.length)
    chip('selo', 'Selo', filters.badge.map((b) => (isBadge(b) ? SELOS[b].label : b)).join(', '), () =>
      onChange({ badge: [] }),
    )
  if (filters.growing) chip('crescendo', 'Só os que estão crescendo', undefined, () => onChange({ growing: false }))
  if (filters.minDays !== null || filters.maxDays !== null)
    chip(
      'dias',
      'Dias ativo',
      filters.minDays !== null && filters.maxDays !== null
        ? `${filters.minDays} a ${filters.maxDays}`
        : filters.minDays !== null
          ? `${filters.minDays} ou mais`
          : `até ${filters.maxDays}`,
      () => onChange({ minDays: null, maxDays: null }),
    )
  if (filters.minAds !== null)
    chip('variacoes', 'Variações', `${filters.minAds} ou mais`, () => onChange({ minAds: null }))
  if (filters.minReplicas !== null)
    chip('copias', 'Páginas copiando', `${filters.minReplicas} ou mais`, () => onChange({ minReplicas: null }))
  if (filters.minGrowthPct !== null)
    chip('crescimento', 'Crescimento em 7 dias', `${filters.minGrowthPct}% ou mais`, () => onChange({ minGrowthPct: null }))
  for (const t of filters.trigger)
    chip(`gatilho-${t}`, 'Gatilho', gatilhos.find((g) => g.value === t)?.label ?? t, () =>
      onChange({ trigger: filters.trigger.filter((x) => x !== t) }),
    )
  if (filters.pageCategory.length)
    chip('categoria', 'Categoria da página', filters.pageCategory.join(', '), () => onChange({ pageCategory: [] }))
  if (filters.cta) chip('cta', 'Botão do anúncio', filters.cta, () => onChange({ cta: '' }))
  if (filters.landingStatus)
    chip('leitura', LANDING_STATUS_OPTIONS.find((o) => o.value === filters.landingStatus)?.label ?? 'Página de venda', undefined, () =>
      onChange({ landingStatus: '' }),
    )
  if (filters.checkout) chip('checkout', 'Checkout', filters.checkout, () => onChange({ checkout: '' }))
  if (filters.infoPlatform)
    chip('info', 'Plataforma de infoproduto', filters.infoPlatform, () => onChange({ infoPlatform: '' }))
  if (filters.storePlatform)
    chip('loja', 'Plataforma de loja', filters.storePlatform, () => onChange({ storePlatform: '' }))
  if (filters.vslPlayer) chip('vsl', 'Player do vídeo de vendas', filters.vslPlayer, () => onChange({ vslPlayer: '' }))
  if (filters.minImpressionsIndex !== null)
    chip(
      'impressoes',
      filters.minImpressionsIndex === 0 ? 'Com impressões publicadas pela Meta' : 'Impressões acima da menor faixa',
      undefined,
      () => onChange({ minImpressionsIndex: null }),
    )
  if (filters.minPageLikes !== null)
    chip('curtidas', 'Curtidas da página', `${formatNumber(filters.minPageLikes)} ou mais`, () =>
      onChange({ minPageLikes: null }),
    )
  if (filters.hasEuReach) chip('europa', 'Com alcance na Europa', undefined, () => onChange({ hasEuReach: false }))
  if (filters.category)
    chip('categoria', 'Categoria', nomeDaCategoria(filters.category) ?? filters.category, () => onChange({ category: '' }))
  if (filters.excludeNoise) chip('ruido', 'Sem ruído', undefined, () => onChange({ excludeNoise: false }))
  if (filters.minPriceBrl !== null || filters.maxPriceBrl !== null)
    chip(
      'preco_brl',
      'Preço em R$',
      filters.minPriceBrl !== null && filters.maxPriceBrl !== null
        ? `${filters.minPriceBrl} a ${filters.maxPriceBrl}`
        : filters.minPriceBrl !== null
          ? `a partir de ${filters.minPriceBrl}`
          : `até ${filters.maxPriceBrl}`,
      () => onChange({ minPriceBrl: null, maxPriceBrl: null }),
    )
  if (filters.hasVideoArchived)
    chip('video', 'Com vídeo arquivado', undefined, () => onChange({ hasVideoArchived: false }))
  if (filters.hasAnalysis) chip('anatomia', 'Com anatomia', undefined, () => onChange({ hasAnalysis: false }))
  if (filters.hasTranscript) chip('fala', 'Com transcrição', undefined, () => onChange({ hasTranscript: false }))
  if (filters.collectionId !== null)
    chip('colecao', 'Coleção', colecao?.name ?? `nº ${filters.collectionId}`, () => onChange({ collectionId: null }))
  if (filters.favorite) chip('favoritos', 'Só favoritos', undefined, () => onChange({ favorite: false }))
  if (filters.includeUnqualified)
    chip(
      'naoqualificados',
      'Mostrando não qualificados',
      filters.destination !== 'all'
        ? DESTINATION_OPTIONS.find((o) => o.value === filters.destination)?.label
        : undefined,
      () => onChange({ includeUnqualified: false, destination: 'all' }),
    )
  if (filters.pageId !== null)
    chip('pagina', 'Só da página', pagina.data?.name ?? `nº ${filters.pageId}`, () => onChange({ pageId: null }))
  if (filters.productId !== null)
    chip(
      'produto',
      'Só do produto',
      nomeDoProduto(produto.data?.product ?? { id: filters.productId, title: null, domain: null }),
      () => onChange({ productId: null }),
    )
  if (filters.competitorId !== null)
    chip('concorrente', 'Só do concorrente', concorrente?.name ?? `nº ${filters.competitorId}`, () =>
      onChange({ competitorId: null }),
    )
  if (filters.startedAfter)
    chip('inicio', 'Começaram depois de', formatDate(filters.startedAfter), () => onChange({ startedAfter: '' }))

  return (
    <div className="filter-panel mb-5 flex min-w-0 flex-col gap-3 rounded-lg border bg-card p-4">
      <div className="filter-primary">
        <div className="relative min-w-[14rem] flex-1">
          <MagnifyingGlass weight="duotone" className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            data-busca-grade
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') onChange({ q: texto.trim() })
              if (e.key === 'Escape') e.currentTarget.blur()
            }}
            placeholder="Buscar no texto dos anúncios…"
            aria-label="Buscar no texto dos anúncios"
            className="pl-9"
          />
        </div>

        <details className="quick-filters w-full">
        <summary><SlidersHorizontal weight="duotone" size={15} aria-hidden="true" />Mercado, formato e oferta<CaretDown weight="bold" size={16} aria-hidden="true" /></summary>
        <div className="filter-primary pb-2 pt-3">
        <MarketSelect />

        <Select
          aria-label="Tipo de oferta"
          value={filters.offerType}
          onChange={(e) => onChange({ offerType: e.target.value })}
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
          value={filters.adultNiche}
          onChange={(e) => onChange({ adultNiche: e.target.value })}
        >
          <option value="">Nicho adulto: desligado</option>
          {nichosAdultos.map((n) => (
            <option key={n.value} value={n.value}>
              {n.label}
            </option>
          ))}
        </Select>

        <Select
          aria-label="Nicho black: saúde e bem-estar"
          value={filters.healthNiche}
          onChange={(e) => onChange({ healthNiche: e.target.value })}
        >
          <option value="">Nicho black (saúde): desligado</option>
          {nichosSaude.map((n) => (
            <option key={n.value} value={n.value}>
              {n.label}
            </option>
          ))}
        </Select>

        <Select
          aria-label="Formato"
          value={filters.format[0] ?? ''}
          onChange={(e) => onChange({ format: e.target.value ? [e.target.value] : [] })}
        >
          <option value="">Todos os formatos</option>
          {formatos.map((f) => (
            <option key={f} value={f}>
              {formatName(f, rotulosDeFormato)}
            </option>
          ))}
        </Select>

        <Select
          aria-label="Idioma do anúncio"
          value={filters.language[0] ?? ''}
          onChange={(e) => onChange({ language: e.target.value ? [e.target.value] : [] })}
        >
          <option value="">Todos os idiomas</option>
          {idiomas.map((l) => (
            <option key={l.value} value={l.value}>
              {l.label}
            </option>
          ))}
        </Select>
        </div>
        </details>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Sheet open={maisAberto} onOpenChange={setMaisAberto}>
          <SheetTrigger asChild>
            <Button variant="outline" size="sm">
              <SlidersHorizontal weight="duotone" />
              Mais filtros{nMais > 0 ? ` (${nMais})` : ''}
            </Button>
          </SheetTrigger>
          <SheetContent className="max-w-lg gap-5">
            <SheetHeader>
              <SheetTitle>Mais filtros</SheetTitle>
              <SheetDescription>
                Cada filtro vale na hora. Os que estiverem ligados aparecem como etiquetas acima da lista.
              </SheetDescription>
            </SheetHeader>

            <Secao titulo="Escala do anúncio" ajuda="Quanto tempo está no ar e quantas variações tem.">
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Selo
                <Select
                  aria-label="Selo"
                  value={filters.badge[0] ?? ''}
                  onChange={(e) => onChange({ badge: e.target.value ? [e.target.value] : [] })}
                >
                  <option value="">Todos os selos</option>
                  {SELO_ORDEM.map((b) => (
                    <option key={b} value={b}>
                      {SELOS[b].label}
                    </option>
                  ))}
                </Select>
              </label>
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Situação
                <Select
                  aria-label="Situação do anúncio"
                  value={filters.status}
                  onChange={(e) => onChange({ status: e.target.value as StatusFilter })}
                >
                  {STATUS_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>
                      {o.label}
                    </option>
                  ))}
                </Select>
              </label>
              <NumberField label="Dias ativo (mínimo)" value={filters.minDays} onCommit={(v) => onChange({ minDays: v })} />
              <NumberField label="Dias ativo (máximo)" value={filters.maxDays} onCommit={(v) => onChange({ maxDays: v })} />
              <NumberField label="Variações (mínimo)" value={filters.minAds} onCommit={(v) => onChange({ minAds: v })} />
              <NumberField
                label="Páginas copiando (mínimo)"
                value={filters.minReplicas}
                onCommit={(v) => onChange({ minReplicas: v })}
              />
              <NumberField
                label="Crescimento em 7 dias (% mínimo)"
                value={filters.minGrowthPct}
                onCommit={(v) => onChange({ minGrowthPct: v })}
              />
              <Chave
                rotulo="Só os que estão crescendo"
                ligado={filters.growing}
                onChange={(v) => onChange({ growing: v })}
              />
            </Secao>

            <Secao titulo="Produto" ajuda="Categoria e preço do produto anunciado, com o preço já convertido para reais.">
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Categoria
                <CategorySelect value={filters.category} onChange={(v) => onChange({ category: v })} />
              </label>
              <NumberField
                label="Preço em R$ (mínimo)"
                value={filters.minPriceBrl}
                onCommit={(v) => onChange({ minPriceBrl: v })}
              />
              <NumberField
                label="Preço em R$ (máximo)"
                value={filters.maxPriceBrl}
                onCommit={(v) => onChange({ maxPriceBrl: v })}
              />
              <Chave
                rotulo="Esconder ruído (infoproduto, serviço local, imóveis, finanças e apostas)"
                ligado={filters.excludeNoise}
                onChange={(v) => onChange({ excludeNoise: v })}
              />
            </Secao>

            <Secao titulo="Oferta" ajuda="Gatilhos procurados no texto do anúncio, em português, espanhol e inglês.">
              {gatilhos.length ? (
                <fieldset className="grid w-full gap-2 toque:gap-y-0 sm:grid-cols-2">
                  <legend className="sr-only">Gatilhos de oferta</legend>
                  {gatilhos.map((g) => (
                    <label key={g.value} className="flex cursor-pointer items-center gap-2 text-sm toque:min-h-11">
                      <Checkbox checked={filters.trigger.includes(g.value)} onChange={() => alternarGatilho(g.value)} />
                      {g.label}
                    </label>
                  ))}
                </fieldset>
              ) : null}
              <FiltroDeLista
                rotulo="Categoria da página"
                todos="Todas as categorias"
                valor={filters.pageCategory[0] ?? ''}
                opcoes={categorias}
                onChange={(v) => onChange({ pageCategory: v ? [v] : [] })}
              />
              <FiltroDeLista
                rotulo="Botão do anúncio"
                todos="Todos os botões"
                valor={filters.cta}
                opcoes={opcoes?.ctas ?? []}
                onChange={(v) => onChange({ cta: v })}
              />
            </Secao>

            <Secao titulo="Página de venda" ajuda="O que o sistema achou ao abrir o link do anúncio.">
              <FiltroDeLista
                rotulo="Leitura da página"
                todos="Qualquer situação"
                valor={filters.landingStatus}
                opcoes={opcoes?.landing_statuses?.length ? opcoes.landing_statuses : LANDING_STATUS_OPTIONS}
                onChange={(v) => onChange({ landingStatus: v })}
              />
              <FiltroDeLista
                rotulo="Checkout"
                todos="Todos os checkouts"
                valor={filters.checkout}
                opcoes={opcoes?.checkouts ?? []}
                onChange={(v) => onChange({ checkout: v })}
              />
              <FiltroDeLista
                rotulo="Plataforma de loja"
                todos="Todas"
                valor={filters.storePlatform}
                opcoes={opcoes?.store_platforms ?? []}
                onChange={(v) => onChange({ storePlatform: v })}
              />
              <FiltroDeLista
                rotulo="Plataforma de infoproduto"
                todos="Todas"
                valor={filters.infoPlatform}
                opcoes={opcoes?.info_platforms ?? []}
                onChange={(v) => onChange({ infoPlatform: v })}
              />
              <FiltroDeLista
                rotulo="Player do vídeo de vendas"
                todos="Todos"
                valor={filters.vslPlayer}
                opcoes={opcoes?.vsl_players ?? []}
                onChange={(v) => onChange({ vslPlayer: v })}
              />
            </Secao>

            <Secao
              titulo="Alcance (dado da Meta)"
              ajuda="A Meta só publica isto em parte dos anúncios. Quem não tem o dado fica de fora destes filtros. O sistema não estima nada."
            >
              <FiltroDeLista
                rotulo="Impressões publicadas"
                todos="Tanto faz"
                valor={filters.minImpressionsIndex === null ? '' : String(Math.min(filters.minImpressionsIndex, 1))}
                opcoes={[
                  { value: '0', label: 'Só os que têm a faixa publicada' },
                  { value: '1', label: 'Acima da menor faixa (mais de 100)' },
                ]}
                onChange={(v) => onChange({ minImpressionsIndex: v === '' ? null : Number(v) })}
              />
              <NumberField
                label="Curtidas da página (mínimo)"
                value={filters.minPageLikes}
                onCommit={(v) => onChange({ minPageLikes: v })}
              />
              <Chave
                rotulo="Só com alcance na Europa"
                ligado={filters.hasEuReach}
                onChange={(v) => onChange({ hasEuReach: v })}
              />
            </Secao>

            <Secao titulo="Seu material">
              <Chave
                rotulo="Só com vídeo arquivado"
                ligado={filters.hasVideoArchived}
                onChange={(v) => onChange({ hasVideoArchived: v })}
              />
              <Chave rotulo="Só com anatomia" ligado={filters.hasAnalysis} onChange={(v) => onChange({ hasAnalysis: v })} />
              <Chave
                rotulo="Só com transcrição"
                ligado={filters.hasTranscript}
                onChange={(v) => onChange({ hasTranscript: v })}
              />
              <Chave rotulo="Só favoritos" ligado={filters.favorite} onChange={(v) => onChange({ favorite: v })} />
              <label className="grid gap-1 text-xs font-medium text-muted-foreground">
                Coleção
                <Select
                  aria-label="Coleção"
                  value={filters.collectionId === null ? '' : String(filters.collectionId)}
                  onChange={(e) => onChange({ collectionId: e.target.value ? Number(e.target.value) : null })}
                >
                  <option value="">Todas as coleções</option>
                  {(colecoes.data?.items ?? []).map((c) => (
                    <option key={c.id} value={String(c.id)}>
                      {c.name}
                    </option>
                  ))}
                  {filters.collectionId !== null && !colecao ? (
                    <option value={String(filters.collectionId)}>Coleção nº {filters.collectionId}</option>
                  ) : null}
                </Select>
              </label>
            </Secao>

            <Secao
              titulo="Anúncios não qualificados"
              ajuda="Anúncios que levam para WhatsApp, redes sociais, aplicativos e lojas online. Ficam escondidos por padrão."
            >
              <Chave
                rotulo="Mostrar não qualificados"
                ligado={filters.includeUnqualified}
                onChange={(v) => onChange({ includeUnqualified: v })}
              />
              {filters.includeUnqualified ? (
                <Select
                  aria-label="Tipo de destino"
                  value={filters.destination}
                  onChange={(e) => onChange({ destination: e.target.value })}
                >
                  {DESTINATION_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>
                      {o.label}
                    </option>
                  ))}
                </Select>
              ) : null}
            </Secao>
          </SheetContent>
        </Sheet>
        {extra}

        {chips.map((c) => (
          <ChipDeFiltro key={c.chave} rotulo={c.rotulo} nome={c.nome} aoTirar={c.tirar} />
        ))}

        {total > 0 ? (
          <Button variant="ghost" size="sm" className="ml-auto" onClick={onClear}>
            <X weight="bold" />
            Limpar filtros ({total})
          </Button>
        ) : null}
      </div>
    </div>
  )
}
