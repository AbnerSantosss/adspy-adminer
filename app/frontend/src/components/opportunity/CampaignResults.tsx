import { useState, type FormEvent, type ReactNode } from 'react'
import { ChartLineUp, PencilSimple, Plus, Trash } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { EmptyState } from '@/components/common/EmptyState'
import { ErrorState } from '@/components/common/ErrorState'
import { SkeletonBlock } from '@/components/common/Skeleton'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Textarea } from '@/components/ui/input'
import {
  useCampaignResults,
  useCreateCampaignResult,
  useDeleteCampaignResult,
  useUpdateCampaignResult,
} from '@/hooks/useOpportunity'
import { ApiError } from '@/lib/api'
import { formatDate, formatMoney, formatNumber, formatPercent, SEM_DADO } from '@/lib/format'
import { AnimatedNumber, Reveal, SkeletonSwap, Stagger, staggerDelay } from '@/lib/motion'
import type { CampaignOutcome, CampaignResult, CampaignResultIn } from '@/lib/types'
import { cn } from '@/lib/utils'

const brl = (v: number | null | undefined) => formatMoney(v, 'BRL')
const dec = (v: number | null | undefined, casas = 2) =>
  v === null || v === undefined ? SEM_DADO : new Intl.NumberFormat('pt-BR', { maximumFractionDigits: casas }).format(v)

const DESFECHO: Record<string, { rotulo: string; tom: string }> = {
  melhor: { rotulo: 'Melhor que o previsto', tom: 'border-success/30 bg-success-bg text-success' },
  dentro: { rotulo: 'Dentro do previsto', tom: 'border-info/30 bg-info-bg text-info' },
  pior: { rotulo: 'Pior que o previsto', tom: 'border-danger/30 bg-danger-bg text-danger' },
  sem_dados: { rotulo: 'Sem dados para comparar', tom: 'border-border bg-muted text-muted-foreground' },
}

function DesfechoTag({ outcome }: { outcome: CampaignOutcome }) {
  const d = DESFECHO[outcome] ?? DESFECHO.sem_dados
  return <span className={cn('inline-flex shrink-0 items-center rounded-full border px-2 text-xs font-semibold leading-5', d.tom)}>{d.rotulo}</span>
}

// ------------------------------------------------------------------ formulário

type Form = Record<'name' | 'started_on' | 'ended_on' | 'spend_brl' | 'impressions' | 'clicks' | 'conversions' | 'revenue_brl' | 'refunds' | 'notes', string>

const VAZIO: Form = {
  name: '',
  started_on: '',
  ended_on: '',
  spend_brl: '',
  impressions: '',
  clicks: '',
  conversions: '',
  revenue_brl: '',
  refunds: '',
  notes: '',
}

const NUMEROS: { key: keyof Form; rotulo: string; dinheiro?: boolean }[] = [
  { key: 'spend_brl', rotulo: 'Gasto em anúncio (R$)', dinheiro: true },
  { key: 'revenue_brl', rotulo: 'Faturamento (R$)', dinheiro: true },
  { key: 'impressions', rotulo: 'Impressões' },
  { key: 'clicks', rotulo: 'Cliques' },
  { key: 'conversions', rotulo: 'Vendas' },
  { key: 'refunds', rotulo: 'Reembolsos (quantidade)' },
]

const txt = (v: number | null | undefined) => (v ? String(v).replace('.', ',') : '')

function formDe(r: CampaignResult | null): Form {
  if (!r) return VAZIO
  return {
    name: r.name,
    started_on: r.started_on ?? '',
    ended_on: r.ended_on ?? '',
    spend_brl: txt(r.spend_brl),
    impressions: txt(r.impressions),
    clicks: txt(r.clicks),
    conversions: txt(r.conversions),
    revenue_brl: txt(r.revenue_brl),
    refunds: txt(r.refunds),
    notes: r.notes ?? '',
  }
}

function lerNumero(t: string, inteiro: boolean): number | 'invalido' {
  const limpo = t.trim().replace(/\s/g, '')
  if (!limpo) return 0
  const normal = limpo.includes(',') ? limpo.replace(/\./g, '').replace(',', '.') : inteiro ? limpo.replace(/\./g, '') : limpo
  const n = Number(normal)
  if (!Number.isFinite(n) || n < 0) return 'invalido'
  return inteiro ? Math.round(n) : n
}

function FormularioResultado({
  open,
  onOpenChange,
  productId,
  editando,
}: {
  open: boolean
  onOpenChange: (v: boolean) => void
  productId?: number | null
  editando: CampaignResult | null
}) {
  const criar = useCreateCampaignResult()
  const atualizar = useUpdateCampaignResult()
  const [form, setForm] = useState<Form>(() => formDe(editando))
  const [erros, setErros] = useState<Partial<Record<keyof Form, string>>>({})
  const [chave, setChave] = useState<string>('')
  const chaveAtual = `${open}-${editando?.id ?? 'novo'}`
  if (chaveAtual !== chave) {
    setChave(chaveAtual)
    setForm(formDe(editando))
    setErros({})
  }
  const pendente = criar.isPending || atualizar.isPending

  async function enviar(e: FormEvent) {
    e.preventDefault()
    const novos: Partial<Record<keyof Form, string>> = {}
    if (!form.name.trim()) novos.name = 'Dê um nome (ex.: "Teste 1 - criativo do antes e depois").'
    if (form.started_on && form.ended_on && form.ended_on < form.started_on) novos.ended_on = 'O fim não pode ser antes do início.'
    const corpo: CampaignResultIn = {
      name: form.name.trim(),
      product_id: productId ?? editando?.product_id ?? null,
      creative_id: editando?.creative_id ?? null,
      started_on: form.started_on || null,
      ended_on: form.ended_on || null,
      notes: form.notes.trim() || null,
    }
    for (const n of NUMEROS) {
      const v = lerNumero(form[n.key], !n.dinheiro)
      if (v === 'invalido') novos[n.key] = 'Use só número (ex.: 1234,50).'
      else (corpo as unknown as Record<string, number>)[n.key] = v
    }
    setErros(novos)
    if (Object.keys(novos).length) return
    try {
      if (editando) await atualizar.mutateAsync({ id: editando.id, body: corpo })
      else await criar.mutateAsync(corpo)
      toast.success(editando ? 'Resultado atualizado.' : 'Resultado registrado.')
      onOpenChange(false)
    } catch (err) {
      toast.error(`Não deu para gravar: ${err instanceof ApiError ? err.detail : 'erro desconhecido'}`)
    }
  }

  const set = (k: keyof Form) => (v: string) => setForm((f) => ({ ...f, [k]: v }))

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>{editando ? 'Editar resultado' : 'Registrar resultado de campanha'}</DialogTitle>
          <DialogDescription>
            Copie os números do gerenciador de anúncios. O app calcula CPA, ROAS e lucro e compara com o que a precificação previa.
          </DialogDescription>
        </DialogHeader>
        <form id="form-resultado" onSubmit={enviar} className="grid gap-3">
          <Linha id="cr-name" rotulo="Nome" erro={erros.name}>
            <Input id="cr-name" value={form.name} onChange={(e) => set('name')(e.target.value)} autoFocus aria-invalid={!!erros.name} />
          </Linha>
          <div className="grid gap-3 sm:grid-cols-2">
            <Linha id="cr-ini" rotulo="Início" erro={erros.started_on}>
              <Input id="cr-ini" type="date" value={form.started_on} onChange={(e) => set('started_on')(e.target.value)} />
            </Linha>
            <Linha id="cr-fim" rotulo="Fim" erro={erros.ended_on}>
              <Input id="cr-fim" type="date" value={form.ended_on} onChange={(e) => set('ended_on')(e.target.value)} aria-invalid={!!erros.ended_on} />
            </Linha>
            {NUMEROS.map((n) => (
              <Linha key={n.key} id={`cr-${n.key}`} rotulo={n.rotulo} erro={erros[n.key]}>
                <Input
                  id={`cr-${n.key}`}
                  inputMode={n.dinheiro ? 'decimal' : 'numeric'}
                  autoComplete="off"
                  placeholder="0"
                  value={form[n.key]}
                  onChange={(e) => set(n.key)(e.target.value)}
                  aria-invalid={!!erros[n.key]}
                  className="tabular-nums"
                />
              </Linha>
            ))}
          </div>
          <Linha id="cr-notes" rotulo="Observações (opcional)">
            <Textarea id="cr-notes" rows={2} value={form.notes} onChange={(e) => set('notes')(e.target.value)} />
          </Linha>
        </form>
        <DialogFooter>
          <Button variant="ghost" type="button" onClick={() => onOpenChange(false)}>
            Cancelar
          </Button>
          <Button type="submit" form="form-resultado" disabled={pendente}>
            {pendente ? 'Gravando…' : editando ? 'Salvar' : 'Registrar'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function Linha({ id, rotulo, erro, children }: { id: string; rotulo: string; erro?: string; children: ReactNode }) {
  return (
    <div className="grid gap-1">
      <label htmlFor={id} className="text-sm font-medium">
        {rotulo}
      </label>
      {children}
      {erro ? <p className="text-xs text-danger">{erro}</p> : null}
    </div>
  )
}

// ------------------------------------------------------------------ lista

const METRICAS = 6

/**
 * Métrica do resultado: o número conta até o valor e as seis entram em sequência ao aparecer na tela
 * (camadas do movimento-hyperframes: número, depois as métricas).
 */
function Metrica({
  rotulo,
  valor,
  format,
  indice,
}: {
  rotulo: string
  valor: number | null | undefined
  format: (v: number) => string
  indice: number
}) {
  return (
    <Reveal className="min-w-0" y={6} delay={staggerDelay(indice, METRICAS)}>
      <dt className="text-xs text-muted-foreground">{rotulo}</dt>
      <dd className="text-sm font-semibold tabular-nums">
        {valor === null || valor === undefined ? SEM_DADO : <AnimatedNumber value={valor} format={format} />}
      </dd>
    </Reveal>
  )
}

function ItemResultado({ r, onEditar, onApagar }: { r: CampaignResult; onEditar: () => void; onApagar: () => void }) {
  const m = r.metrics
  const c = r.comparison
  const periodo =
    r.started_on || r.ended_on ? `${r.started_on ? formatDate(r.started_on) : '?'} a ${r.ended_on ? formatDate(r.ended_on) : 'hoje'}` : null
  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium">{r.name}</p>
          <p className="text-xs text-muted-foreground">
            {periodo ?? 'Sem período'} · gasto {brl(r.spend_brl)} · {formatNumber(r.conversions)} {r.conversions === 1 ? 'venda' : 'vendas'}
          </p>
        </div>
        <div className="flex items-center gap-1">
          <DesfechoTag outcome={c.outcome} />
          <Button variant="ghost" size="icon" className="size-9" onClick={onEditar} aria-label={`Editar ${r.name}`}>
            <PencilSimple weight="duotone" />
          </Button>
          <Button variant="ghost" size="icon" className="size-9 text-danger" onClick={onApagar} aria-label={`Apagar ${r.name}`}>
            <Trash weight="duotone" />
          </Button>
        </div>
      </div>
      <dl className="grid grid-cols-3 gap-x-4 gap-y-2 sm:grid-cols-6">
        <Metrica indice={0} rotulo="CPA" valor={m.cpa} format={brl} />
        <Metrica indice={1} rotulo="ROAS" valor={m.roas} format={dec} />
        <Metrica indice={2} rotulo="CTR" valor={m.ctr_pct} format={(v) => formatPercent(v, 2)} />
        <Metrica indice={3} rotulo="CPC" valor={m.cpc} format={brl} />
        <Metrica indice={4} rotulo="Lucro" valor={m.profit} format={brl} />
        <Metrica indice={5} rotulo="Margem" valor={m.margin_pct} format={(v) => formatPercent(v, 1)} />
      </dl>
      <div className="grid gap-1 text-sm">
        <p className="font-medium">Previsto × real</p>
        <dl className="flex flex-wrap gap-x-5 gap-y-1">
          <div className="flex gap-1">
            <dt className="text-muted-foreground">CPA máximo previsto:</dt>
            <dd className="tabular-nums">{brl(c.cpa_max)}</dd>
          </div>
          <div className="flex gap-1">
            <dt className="text-muted-foreground">CPA real:</dt>
            <dd className={cn('tabular-nums', c.cpa_within_max === false && 'text-danger', c.cpa_within_max === true && 'text-success')}>
              {brl(m.cpa)}
            </dd>
          </div>
          <div className="flex gap-1">
            <dt className="text-muted-foreground">Lucro por venda previsto:</dt>
            <dd className="tabular-nums">{brl(c.predicted_profit_per_sale)}</dd>
          </div>
          <div className="flex gap-1">
            <dt className="text-muted-foreground">real:</dt>
            <dd className="tabular-nums">{brl(c.real_profit_per_sale)}</dd>
          </div>
        </dl>
        {c.summary ? <p className="text-muted-foreground">{c.summary}</p> : null}
      </div>
    </div>
  )
}

/**
 * Resultados reais de campanha: registrar o que aconteceu no gerenciador e ver as métricas e a
 * comparação com a precificação (melhor, dentro, pior ou sem dados).
 */
export function CampaignResults({ productId, className }: { productId?: number | null; className?: string }) {
  const { data, isPending, isError, error, refetch } = useCampaignResults(productId)
  const apagar = useDeleteCampaignResult()
  const [aberto, setAberto] = useState(false)
  const [editando, setEditando] = useState<CampaignResult | null>(null)
  const [paraApagar, setParaApagar] = useState<CampaignResult | null>(null)

  function novo() {
    setEditando(null)
    setAberto(true)
  }

  return (
    <div className={cn('grid gap-4', className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">Testou o produto? Registre o resultado e veja se bateu com a conta.</p>
        <Button size="sm" variant="secondary" onClick={novo}>
          <Plus weight="bold" />
          Registrar resultado
        </Button>
      </div>

      <SkeletonSwap
        loading={isPending}
        skeleton={<SkeletonBlock variant="linha-tabela" count={2} label="Carregando resultados" />}
      >
        {() =>
          isError ? (
            <ErrorState compact error={error} onRetry={() => void refetch()} />
          ) : !data?.items.length ? (
            <EmptyState
              compact
              icon={ChartLineUp}
              title="Nenhum resultado registrado"
              description="Quando rodar uma campanha com este produto, registre gasto, cliques e vendas. O app mostra CPA, ROAS e lucro, e se ficou melhor ou pior que o previsto."
            />
          ) : (
            // Resultado apagado sai com opacidade e escala; os de baixo sobem (sem FLIP).
            <Stagger as="ul" itemAs="li" className="divide-y" itemClassName="py-4 first:pt-0 last:pb-0" removivel>
              {data.items.map((r) => (
                <ItemResultado
                  key={r.id}
                  r={r}
                  onEditar={() => {
                    setEditando(r)
                    setAberto(true)
                  }}
                  onApagar={() => setParaApagar(r)}
                />
              ))}
            </Stagger>
          )
        }
      </SkeletonSwap>

      <FormularioResultado open={aberto} onOpenChange={setAberto} productId={productId} editando={editando} />
      <ConfirmDialog
        open={!!paraApagar}
        onOpenChange={(v) => !v && setParaApagar(null)}
        title="Apagar este resultado?"
        description={paraApagar ? `"${paraApagar.name}" sai da lista. Não dá para desfazer.` : ''}
        confirmLabel="Apagar"
        destructive
        pending={apagar.isPending}
        onConfirm={() => {
          if (!paraApagar) return
          apagar.mutate(paraApagar.id, {
            onSuccess: () => {
              toast.success('Resultado apagado.')
              setParaApagar(null)
            },
            onError: (e) => toast.error(`Não deu para apagar: ${e instanceof ApiError ? e.detail : 'erro desconhecido'}`),
          })
        }}
      />
    </div>
  )
}
