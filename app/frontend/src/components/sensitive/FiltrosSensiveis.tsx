import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { MagnifyingGlass, X } from '@phosphor-icons/react'
import { NumberField } from '@/components/filters/FilterBar'
import { Chip } from '@/components/sensitive/SensitiveBits'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { countryName, formatNumber } from '@/lib/format'
import {
  ABAS,
  ATIVIDADES,
  contagemDe,
  contarFiltrosDoPainel,
  defDaAba,
  FORMATOS,
  FUNIS,
  FUNIS_AJUDA,
  GANCHOS,
  IDIOMAS,
  MERCADOS,
  MIDIAS,
  NICHOS,
  NIVEIS_RISCO,
  NOVOS_DESDE,
  OFERTAS,
  opcoesDoGrupo,
  ORDENS,
  ordemDaVisao,
  paisesDoMercado,
  PLATAFORMAS,
  PUBLICOS,
  RISCOS,
  rotuloDaFaceta,
  subnichosDaAba,
  type CampoLiga,
  type CampoNumero,
  type DimensaoLista,
  type FiltrosSensiveis,
} from '@/lib/sensitive'
import type { SensitiveFacetsOut } from '@/lib/types'
import { cn } from '@/lib/utils'

/**
 * Filtros da tela de nichos sensíveis: o topo (aba do nicho, mercado, países, nichos e subnichos,
 * busca e ordem) e o painel (interruptores, risco, datas, números e os chips de cada dimensão).
 * Cada chip mostra quantos criativos sobram ao ligá-lo. Ver [[plano-v5-nichos-sensiveis]].
 */

type Atualizar = (patch: Partial<FiltrosSensiveis>) => void

function alternar(lista: string[], valor: string): string[] {
  return lista.includes(valor) ? lista.filter((v) => v !== valor) : [...lista, valor]
}

function comLista(f: FiltrosSensiveis, d: DimensaoLista, valores: string[]): Partial<FiltrosSensiveis> {
  return { listas: { ...f.listas, [d]: valores } }
}

const SEGMENTO =
  'inline-flex min-h-9 items-center justify-center gap-1.5 rounded-md border px-3 text-sm transition-colors duration-rapida ease-saida focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring'

function Segmento({
  ativo,
  onClick,
  children,
  contagem,
}: {
  ativo: boolean
  onClick: () => void
  children: ReactNode
  contagem?: number
}) {
  return (
    <button
      type="button"
      aria-pressed={ativo}
      onClick={onClick}
      className={cn(
        SEGMENTO,
        ativo ? 'border-primary bg-primary/10 font-medium text-primary' : 'bg-background hover:border-primary/50',
      )}
    >
      <span>{children}</span>
      {typeof contagem === 'number' ? (
        <span className={cn('text-xs tabular-nums', ativo ? 'text-primary' : 'text-muted-foreground')}>
          {formatNumber(contagem)}
        </span>
      ) : null}
    </button>
  )
}

/** Busca com espera de 400 ms (igual às outras telas). */
function Busca({ valor, onChange }: { valor: string; onChange: (q: string) => void }) {
  const [texto, setTexto] = useState(valor)
  const [anterior, setAnterior] = useState(valor)
  if (valor !== anterior) {
    setAnterior(valor)
    setTexto(valor)
  }
  useEffect(() => {
    if (texto.trim() === valor) return
    const t = window.setTimeout(() => onChange(texto.trim()), 400)
    return () => window.clearTimeout(t)
  }, [texto, valor, onChange])

  return (
    <div className="relative min-w-0 flex-1 sm:min-w-[14rem]">
      <MagnifyingGlass
        weight="duotone"
        className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
        aria-hidden="true"
      />
      <Input
        value={texto}
        onChange={(e) => setTexto(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter') onChange(texto.trim())
          if (e.key === 'Escape') e.currentTarget.blur()
        }}
        placeholder="Buscar no texto do anúncio ou no anunciante…"
        aria-label="Buscar no texto do anúncio ou no nome do anunciante"
        className="pl-9"
      />
    </div>
  )
}

/** Chips de uma linha do topo, com "ver todos" quando passam do limite. */
function LinhaDeChips({
  rotulo,
  itens,
  limite = 12,
}: {
  rotulo: string
  itens: { value: string; node: ReactNode; ativo: boolean }[]
  limite?: number
}) {
  const [todos, setTodos] = useState(false)
  if (!itens.length) return null
  // Os escolhidos sempre aparecem, mesmo depois do limite.
  const visiveis = todos ? itens : itens.filter((it, i) => i < limite || it.ativo)
  const escondidos = itens.length - visiveis.length
  return (
    <div className="grid gap-1.5">
      <span className="text-xs font-medium text-muted-foreground">{rotulo}</span>
      <div className="flex flex-wrap gap-1.5">
        {visiveis.map((it) => (
          <span key={it.value} className="contents">
            {it.node}
          </span>
        ))}
        {escondidos > 0 ? (
          <button
            type="button"
            onClick={() => setTodos(true)}
            className="inline-flex min-h-8 items-center rounded-full px-2 text-sm text-primary underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Ver mais {escondidos}
          </button>
        ) : todos && itens.length > limite ? (
          <button
            type="button"
            onClick={() => setTodos(false)}
            className="inline-flex min-h-8 items-center rounded-full px-2 text-sm text-muted-foreground underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Ver menos
          </button>
        ) : null}
      </div>
    </div>
  )
}

/** Topo: aba do nicho, mercado, países, nichos e subnichos, busca, ordem e o botão do painel. */
export function FiltrosDoTopo({
  f,
  facets,
  atualizar,
  botaoFiltros,
}: {
  f: FiltrosSensiveis
  facets: SensitiveFacetsOut | undefined
  atualizar: Atualizar
  /** Botão "Filtros" (só aparece abaixo da largura com painel lateral). */
  botaoFiltros?: ReactNode
}) {
  const aba = defDaAba(f.aba)
  const nichoUnico = aba.nichos.length === 1
  const nichosDaAba = aba.nichos.length ? NICHOS.filter((n) => aba.nichos.includes(n.key)) : NICHOS
  // Com um nicho só (abas prioritárias) vão direto os subnichos; nas outras, primeiro o nicho.
  const subs = nichoUnico || f.listas.niche.length ? subnichosDaAba(f.aba, f.listas.niche) : []
  const ordens = ORDENS[f.visao] ?? []
  const buscar = useCallback((q: string) => atualizar({ q }), [atualizar])

  return (
    <div className="filter-panel mb-4 flex min-w-0 flex-col gap-3 rounded-lg border bg-card p-4">
      <div className="filter-primary flex min-w-0 flex-wrap gap-1.5" role="group" aria-label="Nicho">
        {ABAS.map((a) => (
          <Segmento
            key={a.id}
            ativo={f.aba === a.id}
            contagem={facets?.tabs?.[a.id]}
            onClick={() =>
              atualizar({
                aba: a.id,
                // Nicho e subnicho escolhidos em outra aba não valem nesta.
                listas: { ...f.listas, niche: [], subniche: [] },
              })
            }
          >
            {a.label}
          </Segmento>
        ))}
      </div>

      <div className="flex min-w-0 flex-wrap items-start gap-x-4 gap-y-3">
        <div className="grid gap-1.5">
          <span className="text-xs font-medium text-muted-foreground">Onde roda</span>
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Onde roda">
            {MERCADOS.map((m) => (
              <Segmento
                key={m.value}
                ativo={f.market === m.value}
                contagem={facets?.market?.[m.value]}
                onClick={() => {
                  const permitidos = paisesDoMercado(m.value)
                  atualizar({
                    market: m.value,
                    ...comLista(
                      f,
                      'country',
                      f.listas.country.filter((c) => permitidos.includes(c)),
                    ),
                  })
                }}
              >
                {m.label}
              </Segmento>
            ))}
          </div>
        </div>
        {f.market !== 'br' ? (
          <div className="min-w-0 flex-1">
            <LinhaDeChips
              rotulo="Países"
              limite={16}
              itens={opcoesDoGrupo(facets, 'country', paisesDoMercado(f.market), f.listas.country)
                .filter((o) => o.value !== 'GLOBAL' && (paisesDoMercado(f.market).includes(o.value) || f.listas.country.includes(o.value)))
                .map((o) => {
                  const ativo = f.listas.country.includes(o.value)
                  return {
                    value: o.value,
                    ativo,
                    node: (
                      <Chip
                        ativo={ativo}
                        contagem={facets ? o.count : undefined}
                        title={countryName(o.value)}
                        onClick={() => atualizar(comLista(f, 'country', alternar(f.listas.country, o.value)))}
                      >
                        {o.value}
                      </Chip>
                    ),
                  }
                })}
            />
          </div>
        ) : null}
      </div>

      {!nichoUnico ? (
        <LinhaDeChips
          rotulo="Nicho"
          limite={10}
          itens={opcoesDoGrupo(
            facets,
            'niche',
            nichosDaAba.map((n) => n.key),
            f.listas.niche,
          )
            .filter((o) => !aba.nichos.length || aba.nichos.includes(o.value) || f.listas.niche.includes(o.value))
            .map((o) => {
              const ativo = f.listas.niche.includes(o.value)
              return {
                value: o.value,
                ativo,
                node: (
                  <Chip
                    ativo={ativo}
                    contagem={facets ? o.count : undefined}
                    onClick={() => {
                      const niche = alternar(f.listas.niche, o.value)
                      // Subnicho de nicho desmarcado sai junto.
                      const subsValidos = new Set(subnichosDaAba(f.aba, niche).map((x) => x.key))
                      atualizar({
                        listas: {
                          ...f.listas,
                          niche,
                          subniche: niche.length ? f.listas.subniche.filter((x) => subsValidos.has(x)) : [],
                        },
                      })
                    }}
                  >
                    {rotuloDaFaceta('niche', o.value)}
                  </Chip>
                ),
              }
            })}
        />
      ) : null}

      {subs.length ? (
        <LinhaDeChips
          rotulo="Subnicho"
          limite={12}
          itens={opcoesDoGrupo(
            facets,
            'subniche',
            subs.map((x) => x.key),
            f.listas.subniche,
          )
            .filter((o) => subs.some((x) => x.key === o.value) || f.listas.subniche.includes(o.value))
            .map((o) => {
              const ativo = f.listas.subniche.includes(o.value)
              return {
                value: o.value,
                ativo,
                node: (
                  <Chip
                    ativo={ativo}
                    contagem={facets ? o.count : undefined}
                    onClick={() => atualizar(comLista(f, 'subniche', alternar(f.listas.subniche, o.value)))}
                  >
                    {rotuloDaFaceta('subniche', o.value)}
                  </Chip>
                ),
              }
            })}
        />
      ) : null}

      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <Busca valor={f.q} onChange={buscar} />
        {ordens.length > 1 ? (
          <Select
            aria-label="Ordem"
            value={ordemDaVisao(f.visao, f.sort)}
            onChange={(e) => atualizar({ sort: e.target.value })}
            className="w-full sm:w-auto"
          >
            {ordens.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
        ) : null}
        {botaoFiltros}
      </div>

      {f.foco ? (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="text-muted-foreground">
            {f.foco.tipo === 'page_id' ? 'Só do anunciante' : f.foco.tipo === 'product_id' ? 'Só do produto' : 'Só da página de venda'}
          </span>
          <button
            type="button"
            onClick={() => atualizar({ foco: null })}
            className="inline-flex min-h-8 max-w-full items-center gap-1 rounded-full border border-primary bg-primary/10 px-3 font-medium text-primary transition-colors duration-rapida ease-saida hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            aria-label={`Tirar o filtro ${f.foco.nome || `#${f.foco.id}`}`}
          >
            <span className="truncate">{f.foco.nome || `#${f.foco.id}`}</span>
            <X weight="bold" className="size-3.5 shrink-0" aria-hidden="true" />
          </button>
        </div>
      ) : null}
    </div>
  )
}

/** Um interruptor do painel, com a contagem ao lado quando ela existe. */
function Liga({
  f,
  campo,
  atualizar,
  children,
  contagem,
  ajuda,
}: {
  f: FiltrosSensiveis
  campo: CampoLiga
  atualizar: Atualizar
  children: ReactNode
  contagem?: number
  ajuda?: string
}) {
  return (
    <div className="grid gap-0.5">
      <label className="flex cursor-pointer items-center gap-2 text-sm">
        <Switch
          checked={f.liga[campo]}
          onCheckedChange={(v) => atualizar({ liga: { ...f.liga, [campo]: v } })}
        />
        <span className="min-w-0 flex-1">{children}</span>
        {typeof contagem === 'number' ? (
          <span className="text-xs tabular-nums text-muted-foreground">{formatNumber(contagem)}</span>
        ) : null}
      </label>
      {ajuda ? <p className="pl-11 text-xs text-muted-foreground">{ajuda}</p> : null}
    </div>
  )
}

/** Grupo de chips do painel (uma dimensão). */
function GrupoDeChips({
  titulo,
  grupo,
  dim,
  conhecidas,
  f,
  facets,
  atualizar,
  ajudas,
  limite = 8,
}: {
  titulo: string
  grupo: string
  dim: DimensaoLista
  conhecidas: string[]
  f: FiltrosSensiveis
  facets: SensitiveFacetsOut | undefined
  atualizar: Atualizar
  ajudas?: Record<string, string>
  limite?: number
}) {
  const [todos, setTodos] = useState(false)
  const escolhidas = f.listas[dim]
  // Sem lista conhecida (ingrediente, conceito, checkout, selo), só o que tem contagem.
  const opcoes = opcoesDoGrupo(facets, grupo, conhecidas, escolhidas).filter(
    (o) => conhecidas.length > 0 || o.count > 0 || escolhidas.includes(o.value),
  )
  if (!opcoes.length) return null
  const visiveis = todos ? opcoes : opcoes.filter((o, i) => i < limite || escolhidas.includes(o.value))
  const escondidos = opcoes.length - visiveis.length

  return (
    <fieldset className="grid gap-1.5">
      <legend className="mb-1.5 flex w-full items-center justify-between gap-2 text-xs font-medium text-muted-foreground">
        <span>{titulo}</span>
        {escolhidas.length ? (
          <button
            type="button"
            onClick={() => atualizar(comLista(f, dim, []))}
            className="rounded text-primary underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Limpar ({escolhidas.length})
          </button>
        ) : null}
      </legend>
      <div className="flex flex-wrap gap-1.5">
        {visiveis.map((o) => (
          <Chip
            key={o.value}
            ativo={escolhidas.includes(o.value)}
            contagem={facets ? o.count : undefined}
            title={ajudas?.[o.value]}
            onClick={() => atualizar(comLista(f, dim, alternar(escolhidas, o.value)))}
            className="min-h-7 px-2.5 text-xs"
          >
            {rotuloDaFaceta(grupo, o.value)}
          </Chip>
        ))}
        {escondidos > 0 ? (
          <button
            type="button"
            onClick={() => setTodos(true)}
            className="inline-flex min-h-7 items-center px-1 text-xs text-primary underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Ver mais {escondidos}
          </button>
        ) : null}
      </div>
    </fieldset>
  )
}

const NUMEROS: { campo: CampoNumero; rotulo: string }[] = [
  { campo: 'min_days_active', rotulo: 'Dias no ar (mínimo)' },
  { campo: 'max_days_active', rotulo: 'Dias no ar (máximo)' },
  { campo: 'min_replicas', rotulo: 'Variações (mínimo)' },
  { campo: 'min_active_ads', rotulo: 'Anúncios ativos (mínimo)' },
  { campo: 'min_page_sens_ads', rotulo: 'Anunciante com N sensíveis' },
  { campo: 'growth_min', rotulo: 'Crescimento em 7 dias (%)' },
  { campo: 'min_price_brl', rotulo: 'Preço em R$ (mínimo)' },
  { campo: 'max_price_brl', rotulo: 'Preço em R$ (máximo)' },
]

const CERTEZAS = [
  { value: '', label: 'Qualquer' },
  { value: '0.5', label: '50% ou mais' },
  { value: '0.7', label: '70% ou mais' },
  { value: '0.9', label: '90% ou mais' },
]

function Campo({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <label className="grid gap-1 text-xs font-medium text-muted-foreground">
      {rotulo}
      {children}
    </label>
  )
}

/**
 * Painel de filtros (lateral na tela larga, gaveta no resto). Cada mudança vale na hora.
 */
export function PainelDeFiltros({
  f,
  facets,
  atualizar,
  onLimpar,
  className,
}: {
  f: FiltrosSensiveis
  facets: SensitiveFacetsOut | undefined
  atualizar: Atualizar
  onLimpar: () => void
  className?: string
}) {
  const ligados = contarFiltrosDoPainel(f)
  const t = facets?.toggles
  const numero = (campo: CampoNumero) => {
    const v = f.numeros[campo]
    return typeof v === 'number' ? v : null
  }
  const gravarNumero = (campo: CampoNumero, v: number | null) => {
    const numeros = { ...f.numeros }
    if (v === null) delete numeros[campo]
    else numeros[campo] = v
    atualizar({ numeros })
  }
  const props = { f, facets, atualizar }
  const minScore = typeof f.numeros.min_score === 'number' ? String(f.numeros.min_score) : ''

  return (
    <div className={cn('grid gap-5', className)}>
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">Filtros{ligados ? ` (${ligados})` : ''}</h2>
        {ligados ? (
          <Button variant="ghost" size="sm" onClick={onLimpar}>
            <X weight="bold" />
            Limpar
          </Button>
        ) : null}
      </div>

      <div className="grid gap-3">
        <Liga {...props} campo="hide_do_not_model" contagem={t?.do_not_model} ajuda="Some com os anúncios que não devem ser copiados.">
          Esconder os "não modelar"
        </Liga>
        <Liga {...props} campo="duvidosos" contagem={contagemDe(facets, 'status', 'duvidoso')} ajuda="Mostra também os que o sistema não tem certeza.">
          Incluir os duvidosos
        </Liga>
        <Liga {...props} campo="obfuscated" contagem={t?.obfuscated} ajuda='Só os que trocam letras por números, como "v1agra".'>
          Só escrita disfarçada
        </Liga>
        <Liga {...props} campo="growing" contagem={t?.growing}>
          Só os em alta
        </Liga>
        <Liga {...props} campo="has_vsl" contagem={t?.has_vsl}>
          Só com vídeo de vendas (VSL)
        </Liga>
        <Liga {...props} campo="cloaker" contagem={t?.cloaker} ajuda="Página que mostra uma coisa para a Meta e outra para o cliente.">
          Só com suspeita de página disfarçada
        </Liga>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <Campo rotulo="Certeza mínima">
          <Select
            value={minScore}
            onChange={(e) => {
              const numeros = { ...f.numeros }
              if (e.target.value) numeros.min_score = Number(e.target.value)
              else delete numeros.min_score
              atualizar({ numeros })
            }}
          >
            {CERTEZAS.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </Select>
        </Campo>
        <Campo rotulo="Risco de regra até">
          <Select
            value={f.max_reg_risk}
            onChange={(e) => atualizar({ max_reg_risk: e.target.value as FiltrosSensiveis['max_reg_risk'] })}
          >
            <option value="">Qualquer</option>
            {NIVEIS_RISCO.map((n) => (
              <option key={n.value} value={n.value}>
                {n.label}
              </option>
            ))}
          </Select>
        </Campo>
        <Campo rotulo="Novos">
          <Select value={f.new_since} onChange={(e) => atualizar({ new_since: e.target.value as FiltrosSensiveis['new_since'] })}>
            {NOVOS_DESDE.map((n) => {
              const c = n.value ? contagemDe(facets, 'new_since', n.value) : undefined
              return (
                <option key={n.value} value={n.value}>
                  {n.label}
                  {typeof c === 'number' ? ` (${formatNumber(c)})` : ''}
                </option>
              )
            })}
          </Select>
        </Campo>
        <Campo rotulo="No ar">
          <Select value={f.activity} onChange={(e) => atualizar({ activity: e.target.value as FiltrosSensiveis['activity'] })}>
            {ATIVIDADES.map((a) => (
              <option key={a.value} value={a.value}>
                {a.label}
              </option>
            ))}
          </Select>
        </Campo>
      </div>

      <GrupoDeChips {...props} titulo="Caminho da venda (funil)" grupo="funnel" dim="funnel" conhecidas={Object.keys(FUNIS)} ajudas={FUNIS_AJUDA} />
      <GrupoDeChips {...props} titulo="Bandeiras de risco" grupo="risk" dim="risk" conhecidas={Object.keys(RISCOS)} />
      <GrupoDeChips {...props} titulo="Formato do produto" grupo="format" dim="format" conhecidas={Object.keys(FORMATOS)} />
      <GrupoDeChips {...props} titulo="Gancho" grupo="hook" dim="hook" conhecidas={Object.keys(GANCHOS)} />
      <GrupoDeChips {...props} titulo="Oferta" grupo="offer" dim="offer" conhecidas={Object.keys(OFERTAS)} />
      <GrupoDeChips {...props} titulo="Público" grupo="audience" dim="audience" conhecidas={Object.keys(PUBLICOS)} />
      <GrupoDeChips {...props} titulo="Ângulo ou mecanismo" grupo="concept" dim="concept" conhecidas={[]} />
      <GrupoDeChips {...props} titulo="Ingrediente" grupo="ingredient" dim="ingredient" conhecidas={[]} />
      <GrupoDeChips {...props} titulo="Tipo de mídia" grupo="media_type" dim="media_type" conhecidas={Object.keys(MIDIAS)} />
      <GrupoDeChips {...props} titulo="Onde aparece" grupo="platform" dim="platform" conhecidas={Object.keys(PLATAFORMAS)} />
      <GrupoDeChips {...props} titulo="Idioma" grupo="lang" dim="lang" conhecidas={Object.keys(IDIOMAS)} />
      <GrupoDeChips {...props} titulo="Checkout ou loja" grupo="checkout" dim="checkout" conhecidas={[]} />
      <GrupoDeChips {...props} titulo="Selo" grupo="badge" dim="badge" conhecidas={[]} />

      <div className="grid grid-cols-2 gap-3">
        {NUMEROS.map((n) => (
          <NumberField key={n.campo} label={n.rotulo} value={numero(n.campo)} onCommit={(v) => gravarNumero(n.campo, v)} />
        ))}
      </div>
    </div>
  )
}
