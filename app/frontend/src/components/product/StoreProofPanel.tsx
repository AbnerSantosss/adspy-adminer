import type { ReactNode } from 'react'
import { ArrowDown, ArrowUp, Info, Minus, Package, Tag, Warning } from '@phosphor-icons/react'
import { Skeleton } from '@/components/common/Skeleton'
import { Badge } from '@/components/ui/badge'
import { useStoreProof } from '@/hooks/useStoreProof'
import { formatDate, formatDayMonth, formatNumber, formatPrice } from '@/lib/format'
import type { StoreProof } from '@/lib/types'
import { cn } from '@/lib/utils'

interface StoreProofPanelProps {
  /** Endereço exato da loja, sem `www.` (ex.: `minhaloja.myshopify.com`). */
  host: string | null
  /** Moeda da página de venda, para os preços do catálogo. */
  currency?: string | null
}

type Evento = StoreProof['catalog']['events'][number]

const ROTULO_EVENTO: Record<Evento['kind'], string> = {
  novo: 'Produto novo',
  preco: 'Preço mudou',
  voltou: 'Voltou ao estoque',
}

function Bloco({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">{titulo}</h3>
      {children}
    </div>
  )
}

function Nota({ children }: { children: ReactNode }) {
  return <p className="text-sm text-muted-foreground">{children}</p>
}

function Numero({ valor, rotulo }: { valor: ReactNode; rotulo: string }) {
  return (
    <div className="rounded-md border bg-muted/30 px-3 py-2">
      <div className="text-lg font-semibold tabular-nums">{valor}</div>
      <div className="text-xs text-muted-foreground">{rotulo}</div>
    </div>
  )
}

function Tendencia({ trend }: { trend: StoreProof['tranco']['trend'] }) {
  if (!trend) return null
  const Icone = trend === 'subindo' ? ArrowUp : trend === 'caindo' ? ArrowDown : Minus
  const texto = trend === 'subindo' ? 'subindo' : trend === 'caindo' ? 'caindo' : 'estável'
  return (
    <Badge
      variant="outline"
      className={cn(
        'gap-1',
        trend === 'subindo' && 'border-emerald-500/40 text-emerald-700 dark:text-emerald-400',
        trend === 'caindo' && 'border-amber-500/40 text-amber-700 dark:text-amber-400',
      )}
    >
      <Icone size={12} weight="bold" aria-hidden />
      {texto} em 30 dias
    </Badge>
  )
}

function Trafego({ t }: { t: StoreProof['tranco'] }) {
  if (!t.applicable) {
    return (
      <Nota>
        Este endereço fica numa plataforma usada por muitas lojas; a posição na lista seria da plataforma, não
        da loja.
      </Nota>
    )
  }
  if (!t.checked_day) return <Nota>A lista ainda não foi conferida. A conferência é diária.</Nota>
  if (t.rank === null) {
    return (
      <Nota>
        Fora do top 1 milhão de sites em {formatDate(t.checked_day)}. É o normal para loja pequena; aparecer
        já seria sinal de tráfego alto.
      </Nota>
    )
  }
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
        <span className="text-2xl font-semibold tabular-nums">#{formatNumber(t.rank)}</span>
        <span className="text-sm text-muted-foreground">entre 1 milhão de sites</span>
        <Tendencia trend={t.trend} />
      </div>
      <p className="text-xs text-muted-foreground">
        Conferido em {formatDate(t.checked_day)}
        {t.best_rank !== null && t.best_rank !== t.rank ? ` · melhor posição em 30 dias: #${formatNumber(t.best_rank)}` : ''}
        {' · '}posição menor = mais tráfego.
      </p>
    </div>
  )
}

function preco(v: string | number | null, currency: string | null | undefined) {
  return v === null ? null : formatPrice(Number(v), currency)
}

function Catalogo({ c, platform, currency }: { c: StoreProof['catalog']; platform: string | null; currency?: string | null }) {
  if (!c.tracked_since) {
    return platform === 'Shopify' ? (
      <Nota>O catálogo desta loja ainda não foi lido. A leitura é diária, das lojas com produto com nota.</Nota>
    ) : (
      <Nota>Só lojas Shopify têm o catálogo acompanhado.</Nota>
    )
  }
  if (c.ok === false) {
    return (
      <p className="flex items-start gap-2 text-sm text-amber-700 dark:text-amber-400">
        <Warning size={16} className="mt-0.5 shrink-0" aria-hidden />
        <span>
          A última leitura ({formatDate(c.last_day)}) falhou: {c.error ?? 'motivo não informado'}.
        </span>
      </p>
    )
  }
  const primeiraLeitura = c.days_read <= 1
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Numero
          valor={c.products_count === null ? '—' : `${formatNumber(c.products_count)}${c.truncated ? '+' : ''}`}
          rotulo={c.truncated ? 'produtos (lidos só os primeiros)' : 'produtos à venda'}
        />
        <Numero valor={primeiraLeitura ? '—' : formatNumber(c.new_count)} rotulo="produtos novos" />
        <Numero valor={primeiraLeitura ? '—' : formatNumber(c.price_changes)} rotulo="preços mudados" />
        <Numero valor={primeiraLeitura ? '—' : formatNumber(c.restocks)} rotulo="voltaram ao estoque" />
      </div>
      <p className="text-xs text-muted-foreground">
        Acompanhando desde {formatDate(c.tracked_since)} · {formatNumber(c.days_read)}{' '}
        {c.days_read === 1 ? 'leitura' : 'leituras'} nos últimos 30 dias
        {primeiraLeitura ? '. A primeira leitura vira a base; as mudanças aparecem a partir da próxima.' : '.'}
      </p>
      {c.events.length > 0 && (
        <ul className="divide-y rounded-md border">
          {c.events.map((e) => (
            <li key={`${e.kind}-${e.handle}-${e.day}`} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 text-sm">
              <span className="w-12 shrink-0 text-xs tabular-nums text-muted-foreground">{formatDayMonth(e.day)}</span>
              <Badge variant="secondary" className="shrink-0 gap-1">
                {e.kind === 'preco' ? <Tag size={12} aria-hidden /> : <Package size={12} aria-hidden />}
                {ROTULO_EVENTO[e.kind]}
              </Badge>
              <span className="min-w-0 flex-1 truncate" title={e.title ?? e.handle}>
                {e.title ?? e.handle}
              </span>
              {e.price !== null && (
                <span className="shrink-0 tabular-nums">
                  {e.kind === 'preco' && e.prev_price !== null && (
                    <span className="mr-1 text-muted-foreground line-through">{preco(e.prev_price, currency)}</span>
                  )}
                  {preco(e.price, currency)}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/** Cartão "Prova de loja": tráfego pela lista Tranco e movimento do catálogo Shopify. */
export function StoreProofPanel({ host, currency }: StoreProofPanelProps) {
  const q = useStoreProof(host)

  if (!host) return <Nota>Sem endereço de loja para conferir.</Nota>
  if (q.isPending) {
    return (
      <div className="space-y-3">
        <Skeleton className="h-6 w-40" />
        <Skeleton className="h-16 w-full" />
      </div>
    )
  }
  if (q.isError || !q.data) return <Nota>Não foi possível carregar a prova de loja agora.</Nota>

  const d = q.data
  return (
    <div className="space-y-5">
      <p className="text-xs text-muted-foreground">
        Loja: <span className="font-medium text-foreground">{d.domain}</span>
      </p>
      <Bloco titulo="Tráfego (lista Tranco)">
        <Trafego t={d.tranco} />
      </Bloco>
      <Bloco titulo="Catálogo nos últimos 30 dias">
        <Catalogo c={d.catalog} platform={d.platform} currency={currency} />
      </Bloco>
      <p className="flex items-start gap-2 border-t pt-3 text-xs text-muted-foreground">
        <Info size={14} className="mt-0.5 shrink-0" aria-hidden />
        <span>
          É sinal, não número de vendas: mostra que a loja recebe visitas e mexe no catálogo, não quanto ela vende.
        </span>
      </p>
    </div>
  )
}
