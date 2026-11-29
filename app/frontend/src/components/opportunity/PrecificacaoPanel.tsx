import { useState, type FormEvent } from 'react'
import { ArrowCounterClockwise, CaretDown, CheckCircle, FloppyDisk, XCircle } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { ErrorState } from '@/components/common/ErrorState'
import { ResultState } from '@/components/common/ResultState'
import { Skeleton } from '@/components/common/Skeleton'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { usePricing, useSavePricing, useSimulatePricing } from '@/hooks/useOpportunity'
import { ApiError } from '@/lib/api'
import { Collapse } from '@/lib/motion'
import { formatMoney, formatPercent, SEM_DADO } from '@/lib/format'
import type { PricingIn, PricingOut, PricingResult, ScenarioKey } from '@/lib/types'
import { cn } from '@/lib/utils'

type Chave = keyof PricingIn

interface Campo {
  key: Chave
  rotulo: string
  unidade: 'R$' | '%'
  /** Linha de `costs` que este campo alimenta (para a marca "estimado"). */
  custo?: string
  ajuda?: string
  max?: number
}

const PRINCIPAIS: Campo[] = [
  { key: 'sale_price_brl', rotulo: 'Preço de venda', unidade: 'R$', ajuda: 'Quanto você pretende cobrar. Vazio: usa o preço da loja convertido para reais.' },
  { key: 'supplier_cost_brl', rotulo: 'Fornecedor (custo do produto)', unidade: 'R$', custo: 'supplier', ajuda: 'Vem da ficha do fornecedor quando você salva uma. Vazio: estima uma fração do preço de venda.' },
  { key: 'shipping_brl', rotulo: 'Frete', unidade: 'R$', custo: 'shipping' },
  { key: 'gateway_pct', rotulo: 'Gateway de pagamento', unidade: '%', custo: 'gateway', max: 100 },
  { key: 'gateway_fixed_brl', rotulo: 'Taxa fixa do gateway', unidade: 'R$', custo: 'gateway' },
  { key: 'tax_pct', rotulo: 'Imposto', unidade: '%', custo: 'tax', max: 100 },
  { key: 'platform_pct', rotulo: 'Taxa da plataforma', unidade: '%', custo: 'platform', max: 100 },
  { key: 'min_profit_brl', rotulo: 'Lucro mínimo por venda', unidade: 'R$', ajuda: 'O CPA máximo é o que sobra depois de garantir este lucro.' },
]

const EXTRAS: Campo[] = [
  { key: 'expected_cpa_brl', rotulo: 'CPA esperado', unidade: 'R$', ajuda: 'Quanto você imagina pagar em anúncio por venda.' },
  { key: 'refund_pct', rotulo: 'Reembolsos', unidade: '%', custo: 'refund', max: 100 },
  { key: 'chargeback_pct', rotulo: 'Chargeback', unidade: '%', custo: 'chargeback', max: 100 },
  { key: 'operation_brl', rotulo: 'Operação (por venda)', unidade: 'R$', custo: 'operation' },
  { key: 'target_margin_pct', rotulo: 'Margem desejada', unidade: '%', max: 99.99 },
]

const TODOS = [...PRINCIPAIS, ...EXTRAS]

const CENARIOS: { key: ScenarioKey; rotulo: string; ajuda: string }[] = [
  { key: 'conservador', rotulo: 'Conservador', ajuda: 'CPA 35% acima do esperado e mais reembolso' },
  { key: 'moderado', rotulo: 'Moderado', ajuda: 'CPA esperado' },
  { key: 'otimista', rotulo: 'Otimista', ajuda: 'CPA 30% abaixo do esperado' },
]

const brl = (v: number | null | undefined) => formatMoney(v, 'BRL')
const paraTexto = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) ? String(v).replace('.', ',') : '')

function lerNumero(texto: string): number | null | 'invalido' {
  const t = texto.trim().replace(/\s/g, '').replace('R$', '')
  if (!t) return null
  // Aceita "1.234,56", "1234,56" e "1234.56".
  const normal = t.includes(',') ? t.replace(/\./g, '').replace(',', '.') : t
  const n = Number(normal)
  return Number.isFinite(n) && n >= 0 ? n : 'invalido'
}

function formularioDe(inputs: PricingIn): Record<string, string> {
  return Object.fromEntries(TODOS.map((c) => [c.key, paraTexto(inputs[c.key])]))
}

function placeholderDe(c: Campo, out: PricingOut): string {
  if (c.key === 'sale_price_brl') return out.price_brl ? `loja: ${brl(out.price_brl)}` : 'sem preço da loja'
  if (c.key === 'supplier_cost_brl') {
    const ratio = out.defaults.supplier_cost_ratio
    return typeof ratio === 'number' ? `estimado: ${formatPercent(ratio * 100)} do preço` : 'estimado'
  }
  const padrao = out.defaults[c.key]
  if (typeof padrao !== 'number') return 'padrão'
  return `padrão: ${c.unidade === '%' ? formatPercent(padrao, padrao % 1 ? 2 : 0) : brl(padrao)}`
}

function Numero({ rotulo, valor, destaque, ajuda }: { rotulo: string; valor: string; destaque?: boolean; ajuda?: string }) {
  return (
    <div className="min-w-0" title={ajuda}>
      <dt className="text-xs text-muted-foreground">{rotulo}</dt>
      <dd className={cn('font-semibold tabular-nums', destaque ? 'text-xl' : 'text-base')}>{valor}</dd>
    </div>
  )
}

function Resultado({ p, simulacao }: { p: PricingResult; simulacao?: boolean }) {
  if (p.sale_price === null) {
    return (
      <ResultState
        tone="insuficiente"
        title="Sem preço para fazer a conta"
        description="A loja não mostrou o preço (ou não deu para ler). Informe o preço de venda ao lado e grave."
      />
    )
  }
  const custos = p.costs ? Object.entries(p.costs) : []
  return (
    <div className="grid gap-4">
      {simulacao ? (
        <p className="rounded-md border border-dashed border-info/40 bg-info-bg px-3 py-1.5 text-xs text-info">
          Simulação: nada foi gravado. Grave para valer na nota.
        </p>
      ) : null}
      <div className="flex flex-wrap items-center gap-2">
        {p.viable ? (
          <span className="inline-flex items-center gap-1 rounded-full border border-success/30 bg-success-bg px-2.5 py-0.5 text-sm font-semibold text-success">
            <CheckCircle weight="fill" className="size-4" aria-hidden="true" />
            Viável se o CPA ficar até {brl(p.cpa_max)}
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 rounded-full border border-danger/30 bg-danger-bg px-2.5 py-0.5 text-sm font-semibold text-danger">
            <XCircle weight="fill" className="size-4" aria-hidden="true" />
            Não viável
          </span>
        )}
        {p.reason ? <span className="text-sm text-muted-foreground">{p.reason}</span> : null}
      </div>

      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3">
        <Numero rotulo="Preço recomendado" valor={brl(p.recommended_price)} destaque ajuda="Maior entre o preço mínimo e o preço que dá a margem desejada, terminado em ,90." />
        <Numero rotulo="Preço mínimo" valor={brl(p.min_price)} destaque ajuda="Menor preço que paga os custos, o CPA esperado e o lucro mínimo." />
        <Numero rotulo="CPA máximo" valor={brl(p.cpa_max)} destaque ajuda="Quanto dá para pagar em anúncio por venda e ainda ter o lucro mínimo." />
        <Numero rotulo="Lucro por venda" valor={brl(p.profit)} ajuda="Com o CPA esperado." />
        <Numero rotulo="Margem" valor={p.margin_pct === null ? SEM_DADO : formatPercent(p.margin_pct, 1)} />
        <Numero rotulo="Custo total por venda" valor={brl(p.total_cost)} ajuda="Sem o anúncio." />
      </dl>

      {p.scenarios ? (
        <div className="overflow-x-auto">
          <Table className="text-sm">
            <TableHeader>
              <TableRow>
                <TableHead>Cenário</TableHead>
                <TableHead className="text-right">CPA</TableHead>
                <TableHead className="text-right">Lucro</TableHead>
                <TableHead className="text-right">Margem</TableHead>
                <TableHead className="text-right">ROAS</TableHead>
                <TableHead className="text-right">Situação</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {CENARIOS.map(({ key, rotulo, ajuda }) => {
                const s = p.scenarios?.[key]
                if (!s) return null
                return (
                  <TableRow key={key}>
                    <TableCell>
                      <span className="font-medium">{rotulo}</span>
                      <span className="block text-xs text-muted-foreground">{ajuda}</span>
                    </TableCell>
                    <TableCell className="text-right tabular-nums">{brl(s.cpa)}</TableCell>
                    <TableCell className={cn('text-right tabular-nums', (s.profit ?? 0) < 0 && 'text-danger')}>{brl(s.profit)}</TableCell>
                    <TableCell className="text-right tabular-nums">{s.margin_pct === null ? SEM_DADO : formatPercent(s.margin_pct, 1)}</TableCell>
                    <TableCell className="text-right tabular-nums">
                      {s.roas === null ? SEM_DADO : new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 }).format(s.roas)}
                    </TableCell>
                    <TableCell
                      className={cn(
                        'text-right font-medium',
                        s.viable ? 'text-success' : (s.profit ?? 0) > 0 ? 'text-warning' : 'text-danger',
                      )}
                    >
                      {s.viable ? 'Dá lucro' : (s.profit ?? 0) > 0 ? 'Lucro abaixo do mínimo' : 'Prejuízo'}
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </div>
      ) : null}

      {custos.length ? (
        <div>
          <h4 className="text-sm font-semibold">Custos por venda</h4>
          <ul className="mt-1 divide-y text-sm">
            {custos.map(([k, c]) => (
              <li key={k} className="flex items-center justify-between gap-3 py-1.5">
                <span className="min-w-0">
                  {c.label}
                  {c.estimated ? (
                    <span className="ml-1.5 rounded-full border border-dashed border-estimado/40 bg-estimado-bg px-1.5 text-2xs text-estimado">
                      estimado
                    </span>
                  ) : null}
                </span>
                <span className="shrink-0 tabular-nums">{brl(c.value)}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}

function CampoNumero({
  c,
  valor,
  erro,
  estimado,
  placeholder,
  onChange,
}: {
  c: Campo
  valor: string
  erro?: string
  estimado: boolean
  placeholder: string
  onChange: (v: string) => void
}) {
  const id = `preco-${c.key}`
  return (
    <div className="grid content-start gap-1">
      <label htmlFor={id} className="flex flex-wrap items-center gap-1.5 text-sm font-medium">
        {c.rotulo}
        <span className="text-xs font-normal text-muted-foreground">({c.unidade})</span>
        {estimado ? (
          <span className="rounded-full border border-dashed border-estimado/40 bg-estimado-bg px-1.5 text-2xs font-normal text-estimado" title="Sem valor informado: vale o padrão das configurações.">
            estimado
          </span>
        ) : null}
      </label>
      <Input
        id={id}
        inputMode="decimal"
        autoComplete="off"
        value={valor}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
        aria-invalid={!!erro}
        aria-describedby={erro ? `${id}-erro` : c.ajuda ? `${id}-ajuda` : undefined}
        className={cn('tabular-nums', erro && 'border-danger')}
      />
      {erro ? (
        <p id={`${id}-erro`} className="text-xs text-danger">
          {erro}
        </p>
      ) : c.ajuda ? (
        <p id={`${id}-ajuda`} className="text-xs text-muted-foreground">
          {c.ajuda}
        </p>
      ) : null}
    </div>
  )
}

/**
 * Precificação do produto: custos por venda editáveis (vazio = padrão das configurações, marcado
 * "estimado"), a conta (preço recomendado, mínimo, CPA máximo, lucro, margem, viável) e os três
 * cenários. Gravar recalcula a nota de oportunidade. Ver [[plano-v4-inteligencia-de-oportunidades]].
 */
export function PrecificacaoPanel({ productId, className }: { productId: number; className?: string }) {
  const { data, isPending, isError, error, refetch } = usePricing(productId)
  const salvar = useSavePricing(productId)
  // "Voltar ao padrão" grava um corpo vazio: assim cada botão sabe se o pedido em andamento é dele.
  const voltando = !!salvar.variables && Object.keys(salvar.variables).length === 0
  const simular = useSimulatePricing()
  const [form, setForm] = useState<Record<string, string>>({})
  const [erros, setErros] = useState<Record<string, string>>({})
  const [base, setBase] = useState<string | null>(null)
  const [maisAberto, setMaisAberto] = useState(false)
  /** Formulário usado na última simulação: ela só vale enquanto o formulário for o mesmo. */
  const [simuladoCom, setSimuladoCom] = useState<string | null>(null)

  // Volta o formulário para o que está gravado sempre que a conta gravada muda.
  const assinatura = data ? JSON.stringify(data.inputs) : null
  if (data && assinatura !== base) {
    setBase(assinatura)
    setForm(formularioDe(data.inputs))
    setErros({})
  }

  if (isPending) {
    return (
      <div className={cn('grid gap-3', className)} aria-busy="true" aria-label="Carregando a precificação">
        <Skeleton className="h-5 w-48" />
        <div className="grid gap-3 sm:grid-cols-2">
          {Array.from({ length: 6 }, (_, i) => (
            <Skeleton key={i} className="h-14" />
          ))}
        </div>
      </div>
    )
  }
  if (isError || !data) return <ErrorState compact error={error} onRetry={() => void refetch()} className={className} />

  const out = data
  const sujo = JSON.stringify(form) !== JSON.stringify(formularioDe(out.inputs))
  const temInformado = Object.values(out.inputs ?? {}).some((v) => v !== null && v !== undefined)

  function montar(): PricingIn | null {
    const corpo: PricingIn = {}
    const novos: Record<string, string> = {}
    for (const c of TODOS) {
      const n = lerNumero(form[c.key] ?? '')
      if (n === 'invalido') novos[c.key] = 'Use só número (ex.: 49,90).'
      else if (n !== null && c.max !== undefined && n > c.max) novos[c.key] = `No máximo ${String(c.max).replace('.', ',')}.`
      else if (n !== null && c.key === 'sale_price_brl' && n === 0) novos[c.key] = 'O preço precisa ser maior que zero.'
      else if (n !== null) corpo[c.key] = n
    }
    setErros(novos)
    return Object.keys(novos).length ? null : corpo
  }

  function mensagemDe(e: unknown) {
    return e instanceof ApiError ? e.detail : e instanceof Error ? e.message : 'erro desconhecido'
  }

  async function gravar(e: FormEvent) {
    e.preventDefault()
    const corpo = montar()
    if (!corpo) return
    try {
      const r = await salvar.mutateAsync(corpo)
      toast.success(
        r.opportunity !== null ? `Custos gravados. Nota de oportunidade agora: ${Math.round(r.opportunity)}.` : 'Custos gravados.',
      )
    } catch (err) {
      toast.error(`Não deu para gravar: ${mensagemDe(err)}`)
    }
  }

  async function voltarAoPadrao() {
    try {
      await salvar.mutateAsync({})
      toast.success('Custos de volta ao padrão das configurações.')
    } catch (err) {
      toast.error(`Não deu para voltar ao padrão: ${mensagemDe(err)}`)
    }
  }

  function verSemGravar() {
    const corpo = montar()
    if (!corpo) return
    setSimuladoCom(JSON.stringify(form))
    simular.mutate({ ...corpo, product_id: productId })
  }

  const estimadoDe = (c: Campo) =>
    !(form[c.key] ?? '').trim() &&
    (c.custo ? !!out.pricing.costs?.[c.custo]?.estimated || out.pricing.costs === null : true)

  const campo = (c: Campo) => (
    <CampoNumero
      key={c.key}
      c={c}
      valor={form[c.key] ?? ''}
      erro={erros[c.key]}
      estimado={c.key !== 'sale_price_brl' && estimadoDe(c)}
      placeholder={placeholderDe(c, out)}
      onChange={(v) => setForm((f) => ({ ...f, [c.key]: v }))}
    />
  )

  const mostrando = simular.data && sujo && simuladoCom === JSON.stringify(form) ? simular.data.pricing : out.pricing

  return (
    <div className={cn('grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]', className)}>
      <form onSubmit={gravar} className="grid content-start gap-4" aria-label="Custos por venda">
        <p className="text-sm text-muted-foreground">
          Deixe vazio o que você não sabe: vale o padrão das configurações e o campo fica marcado como estimado.
        </p>
        <div className="grid gap-3 sm:grid-cols-2">{PRINCIPAIS.map(campo)}</div>
        <div>
          <button
            type="button"
            className="inline-flex min-h-9 items-center gap-1 text-sm font-medium text-primary hover:underline"
            aria-expanded={maisAberto}
            aria-controls="precificacao-mais"
            onClick={() => setMaisAberto((v) => !v)}
          >
            <CaretDown weight="bold" className={cn('size-3.5 transition-transform duration-rapida ease-saida', maisAberto && 'rotate-180')} />
            Mais custos e metas
          </button>
          <Collapse open={maisAberto} id="precificacao-mais">
            <div className="grid gap-3 pt-2 sm:grid-cols-2">{EXTRAS.map(campo)}</div>
          </Collapse>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" size="sm" loading={salvar.isPending && !voltando} disabled={salvar.isPending || !sujo}>
            <FloppyDisk weight="duotone" />
            {salvar.isPending && !voltando ? 'Gravando…' : 'Gravar custos'}
          </Button>
          <Button type="button" variant="outline" size="sm" loading={simular.isPending} disabled={!sujo || simular.isPending} onClick={verSemGravar}>
            {simular.isPending ? 'Calculando…' : 'Ver a conta sem gravar'}
          </Button>
          <Button type="button" variant="ghost" size="sm" loading={salvar.isPending && voltando} disabled={salvar.isPending || !temInformado} onClick={() => void voltarAoPadrao()}>
            <ArrowCounterClockwise weight="bold" />
            Voltar ao padrão
          </Button>
        </div>
        {simular.isError ? <ErrorState compact error={simular.error} /> : null}
      </form>

      <section aria-label="Resultado da precificação" aria-live="polite" className="grid content-start gap-2 lg:border-l lg:pl-6">
        <Resultado p={mostrando} simulacao={mostrando !== out.pricing} />
      </section>
    </div>
  )
}
