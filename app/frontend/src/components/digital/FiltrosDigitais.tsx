import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { MagnifyingGlass } from '@phosphor-icons/react'
import { CountryTag } from '@/components/common/CountryTag'
import { SkeletonInline } from '@/components/common/Skeleton'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import {
  DICA_ORIGEM,
  ORDENS,
  ordenarPaises,
  ROTULO_ORDEM,
  ROTULO_ORIGEM,
  rotuloFormato,
  rotuloPlataforma,
  type DigitalFacets,
  type DigitalOrigin,
  type DigitalSort,
  type FiltrosDigitais,
} from '@/lib/digital'
import { countryName, formatNumber, languageName } from '@/lib/format'
import { rotuloNicho } from '@/lib/sensitive'
import { cn } from '@/lib/utils'

/**
 * Filtros da tela Produtos digitais: país (um por vez, nunca "todos"), origem, formato, nicho,
 * plataforma, preço máximo, busca e ordem. Tudo fica no endereço. Ver [[plano-v7-escalando-e-digitais]].
 */

const SEGMENTO =
  'inline-flex min-h-9 items-center justify-center gap-1.5 rounded-md border px-3 text-sm transition-colors duration-rapida ease-saida focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring'

function Segmento({
  ativo,
  onClick,
  children,
  contagem,
  title,
}: {
  ativo: boolean
  onClick: () => void
  children: ReactNode
  contagem?: number
  title?: string
}) {
  return (
    <button
      type="button"
      aria-pressed={ativo}
      onClick={onClick}
      title={title}
      className={cn(
        SEGMENTO,
        ativo ? 'border-primary bg-primary/10 font-medium text-primary' : 'bg-background hover:border-primary/50',
      )}
    >
      <span className="inline-flex min-w-0 items-center gap-1.5">{children}</span>
      {typeof contagem === 'number' ? (
        <span className={cn('text-xs tabular-nums', ativo ? 'text-primary' : 'text-muted-foreground')}>
          {formatNumber(contagem)}
        </span>
      ) : null}
    </button>
  )
}

/** País em destaque: botões com a contagem de ofertas. Um país por vez. */
export function SeletorDePais({
  facets,
  carregando,
  pais,
  onPais,
}: {
  facets?: DigitalFacets
  carregando: boolean
  pais: string
  onPais: (pais: string) => void
}) {
  const paises = ordenarPaises(facets?.countries, pais)
  return (
    <section aria-labelledby="digitais-pais" className="mb-4 rounded-lg border bg-card p-3 shadow-sm">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h2 id="digitais-pais" className="text-sm font-semibold">
          País
        </h2>
        <p className="text-xs text-muted-foreground">
          Cada lista mostra um país só. Escolha onde quer olhar.
        </p>
      </div>
      <div role="group" aria-label="Escolha o país" className="flex max-w-full flex-wrap gap-2">
        {paises.map((c) => (
          <Segmento
            key={c.country}
            ativo={c.country === pais}
            onClick={() => onPais(c.country)}
            contagem={carregando && !facets ? undefined : c.offers}
            title={`${countryName(c.country)}: ${formatNumber(c.offers)} ofertas, ${formatNumber(c.creatives)} criativos`}
          >
            <CountryTag code={c.country} withName />
          </Segmento>
        ))}
        {carregando && !facets ? <SkeletonInline className="h-9 w-40" label="Carregando os países…" /> : null}
      </div>
    </section>
  )
}

function contagemDaOrigem(facets: DigitalFacets | undefined, origem: DigitalOrigin): number | undefined {
  if (!facets) return undefined
  return facets.origins.find((o) => o.value === origem)?.count ?? 0
}

/** Abas de origem: Tudo, Já é digital, Vira ebook. */
export function AbasDeOrigem({
  facets,
  origem,
  onOrigem,
}: {
  facets?: DigitalFacets
  origem: DigitalOrigin | ''
  onOrigem: (origem: DigitalOrigin | '') => void
}) {
  const opcoes: { id: DigitalOrigin | ''; rotulo: string; contagem?: number; dica?: string }[] = [
    { id: '', rotulo: 'Tudo', contagem: facets?.total_offers },
    { id: 'digital', rotulo: ROTULO_ORIGEM.digital, contagem: contagemDaOrigem(facets, 'digital'), dica: DICA_ORIGEM.digital },
    { id: 'angulo', rotulo: ROTULO_ORIGEM.angulo, contagem: contagemDaOrigem(facets, 'angulo'), dica: DICA_ORIGEM.angulo },
  ]
  return (
    <div role="group" aria-label="Origem da oferta" className="flex max-w-full flex-wrap gap-2">
      {opcoes.map((o) => (
        <Segmento key={o.id || 'tudo'} ativo={origem === o.id} onClick={() => onOrigem(o.id)} contagem={o.contagem} title={o.dica}>
          {o.rotulo}
        </Segmento>
      ))}
    </div>
  )
}

/** Campo que só avisa a mudança depois de 400 ms parado (ou no Enter). */
function useTextoComEspera(valor: string, onChange: (v: string) => void) {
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
  return [texto, setTexto] as const
}

function Busca({ valor, onChange }: { valor: string; onChange: (q: string) => void }) {
  const [texto, setTexto] = useTextoComEspera(valor, onChange)
  return (
    <div className="relative min-w-0 flex-1 sm:min-w-[14rem]">
      <MagnifyingGlass
        weight="duotone"
        className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
        aria-hidden="true"
      />
      <Input
        type="search"
        value={texto}
        onChange={(e) => setTexto(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter') onChange(texto.trim())
          if (e.key === 'Escape') e.currentTarget.blur()
        }}
        placeholder="Buscar no título, no domínio ou no anúncio…"
        aria-label="Buscar no título, no domínio ou no texto do anúncio"
        className="pl-9"
      />
    </div>
  )
}

function PrecoMaximo({ valor, onChange }: { valor: number | null; onChange: (v: number | null) => void }) {
  const aoMudar = useCallback(
    (v: string) => {
      const n = Number.parseInt(v.replace(/\D/g, ''), 10)
      onChange(Number.isFinite(n) && n > 0 ? n : null)
    },
    [onChange],
  )
  const [texto, setTexto] = useTextoComEspera(valor === null ? '' : String(valor), aoMudar)
  return (
    <label className="flex min-w-0 items-center gap-2 text-sm">
      <span className="shrink-0 text-muted-foreground">Preço até R$</span>
      <Input
        inputMode="numeric"
        value={texto}
        onChange={(e) => setTexto(e.target.value.replace(/\D/g, ''))}
        onKeyDown={(e) => {
          if (e.key === 'Enter') e.currentTarget.blur()
        }}
        placeholder="qualquer"
        aria-label="Preço máximo em reais"
        className="w-24"
      />
    </label>
  )
}

/** Chips de formato, nicho, plataforma, preço, busca e ordem. */
export function FiltrosDaLista({
  f,
  facets,
  atualizar,
}: {
  f: FiltrosDigitais
  facets?: DigitalFacets
  atualizar: (patch: Partial<FiltrosDigitais>) => void
}) {
  // Funções estáveis: a busca e o preço esperam 400 ms e não podem reiniciar a cada render.
  const aoBuscar = useCallback((q: string) => atualizar({ q }), [atualizar])
  const aoPreco = useCallback((precoMax: number | null) => atualizar({ precoMax }), [atualizar])
  const formatos = facets?.formats ?? []
  const nichos = facets?.niches ?? []
  const plataformas = facets?.platforms ?? []
  const linguas = facets?.langs ?? []
  // O valor escolhido continua na lista mesmo se a contagem do país não tiver ele.
  const comEscolhido = (lista: { value: string; count: number }[], v: string) =>
    v && !lista.some((x) => x.value === v) ? [...lista, { value: v, count: 0 }] : lista

  return (
    <div className="mb-4 grid gap-3">
      {formatos.length || f.formato ? (
        <div role="group" aria-label="Formato" className="flex max-w-full flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-muted-foreground">Formato</span>
          <Segmento ativo={!f.formato} onClick={() => atualizar({ formato: '' })}>
            Todos
          </Segmento>
          {comEscolhido(formatos, f.formato).map((x) => (
            <Segmento
              key={x.value}
              ativo={f.formato === x.value}
              onClick={() => atualizar({ formato: f.formato === x.value ? '' : x.value })}
              contagem={x.count}
            >
              {rotuloFormato(x.value)}
            </Segmento>
          ))}
        </div>
      ) : null}

      {linguas.length > 1 || f.lingua ? (
        <div role="group" aria-label="Língua do anúncio" className="flex max-w-full flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-muted-foreground">Língua</span>
          <Segmento ativo={!f.lingua} onClick={() => atualizar({ lingua: '' })}>
            Todas
          </Segmento>
          {comEscolhido(linguas, f.lingua).map((x) => (
            <Segmento
              key={x.value}
              ativo={f.lingua === x.value}
              onClick={() => atualizar({ lingua: f.lingua === x.value ? '' : x.value })}
              contagem={x.count}
            >
              {languageName(x.value)}
            </Segmento>
          ))}
        </div>
      ) : null}

      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <Busca valor={f.q} onChange={aoBuscar} />
        <Select
          value={f.nicho}
          onChange={(e) => atualizar({ nicho: e.target.value })}
          aria-label="Nicho"
          className="w-full sm:w-44"
        >
          <option value="">Todos os nichos</option>
          {comEscolhido(nichos, f.nicho).map((x) => (
            <option key={x.value} value={x.value}>
              {rotuloNicho(x.value)} ({formatNumber(x.count)})
            </option>
          ))}
        </Select>
        <Select
          value={f.plataforma}
          onChange={(e) => atualizar({ plataforma: e.target.value })}
          aria-label="Plataforma de venda"
          className="w-full sm:w-44"
        >
          <option value="">Todas as plataformas</option>
          {comEscolhido(plataformas, f.plataforma).map((x) => (
            <option key={x.value} value={x.value}>
              {rotuloPlataforma(x.value)} ({formatNumber(x.count)})
            </option>
          ))}
        </Select>
        <PrecoMaximo valor={f.precoMax} onChange={aoPreco} />
        <Select
          value={f.ordem}
          onChange={(e) => atualizar({ ordem: e.target.value as DigitalSort })}
          aria-label="Ordenar por"
          className="w-full sm:w-52"
        >
          {ORDENS.map((o) => (
            <option key={o} value={o}>
              {ROTULO_ORDEM[o]}
            </option>
          ))}
        </Select>
      </div>
    </div>
  )
}
