import { useState } from 'react'
import { CaretDown, CheckCircle, FloppyDisk, Signpost, XCircle } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { ErrorState } from '@/components/common/ErrorState'
import { ResultState } from '@/components/common/ResultState'
import { Skeleton } from '@/components/common/Skeleton'
import { AiKeyForm } from '@/components/settings/AiKeyForm'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { useSaveAiSwitches } from '@/hooks/useAiConfig'
import { useAiKey } from '@/hooks/useSettings'
import { ApiError } from '@/lib/api'
import { formatUsd } from '@/lib/format'
import { CheckPop, Collapse, GrowBar, useRecibo } from '@/lib/motion'
import type { AiKeyStatus, AiProviderId, AiTask } from '@/lib/types'
import { cn } from '@/lib/utils'

function mensagem(err: unknown, padrao: string) {
  return err instanceof ApiError ? err.detail : padrao
}

/**
 * Seção "Inteligência artificial" de Configurações (plano v4 T2): interruptor, fornecedor e chave,
 * gasto do mês contra o teto e, recolhido, qual fornecedor atende cada tarefa. Lê
 * `GET /api/settings/ai-key`, que nunca devolve uma chave inteira.
 */
export function AiStatusCard() {
  const { data, isPending, isError, error, refetch } = useAiKey()

  if (isPending)
    return (
      <div className="grid gap-3" aria-busy="true" aria-label="Verificando a IA">
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-56 w-full" />
        <Skeleton className="h-16 w-full" />
      </div>
    )

  if (isError || !data)
    return (
      <ErrorState
        compact
        error={error}
        title="Não consegui ler a configuração da IA"
        message="Confira se a API está no ar e atualizada, e tente de novo."
        onRetry={() => void refetch()}
      />
    )

  return (
    <div className="grid gap-3">
      <Interruptor data={data} />
      <AiKeyForm data={data} />
      <Gasto data={data} />
      <Roteamento data={data} />
    </div>
  )
}

function Interruptor({ data }: { data: AiKeyStatus }) {
  const salvar = useSaveAiSwitches()
  const ligado = data.switch_on ?? true
  const pronta = data.enabled ?? data.configured
  const fornecedor = data.providers.find((p) => p.id === data.provider)

  async function aoMudar(valor: boolean) {
    try {
      await salvar.mutateAsync({ ai_on: valor })
      toast.success(valor ? 'IA ligada.' : 'IA desligada. O app segue com o veredito por regras.')
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui mudar o interruptor da IA.'))
    }
  }

  return (
    <div className="grid gap-2 rounded-md border bg-muted/30 p-3 text-sm">
      <div className="flex items-start justify-between gap-4">
        <div className="grid gap-1">
          <label htmlFor="ai-interruptor" className="flex items-center gap-2 font-medium">
            {pronta ? (
              <CheckCircle weight="duotone" className="size-4 text-success" />
            ) : (
              <XCircle weight="duotone" className="size-4 text-perigo" />
            )}
            Usar a IA
          </label>
          <p className="text-muted-foreground">
            {pronta
              ? `Ligada: ${fornecedor?.label ?? data.provider} · ${data.model}.`
              : !ligado
                ? 'Desligada por você. A chave continua guardada; ligue quando quiser.'
                : 'Ligada, mas falta configurar o fornecedor abaixo.'}
          </p>
        </div>
        <Switch
          id="ai-interruptor"
          checked={ligado}
          disabled={salvar.isPending}
          onCheckedChange={(v) => void aoMudar(v)}
        />
      </div>
      {!pronta ? (
        <p className="text-muted-foreground">
          Sem IA, a anatomia, a tradução e os roteiros ficam parados; o resto do app funciona normalmente, com o
          veredito por regras.
        </p>
      ) : null}
    </div>
  )
}

function Gasto({ data }: { data: AiKeyStatus }) {
  const salvar = useSaveAiSwitches()
  const capAtual = data.cap_usd ?? 0
  const gasto = data.spent_month_usd ?? 0
  // Rascunho do teto digitado; `null` = mostra o valor gravado.
  const [tetoDigitado, setTeto] = useState<string | null>(null)
  const teto = tetoDigitado ?? String(capAtual)
  const tetoSalvo = useRecibo()

  const numero = Number(teto.trim().replace(',', '.'))
  const invalido = teto.trim() === '' || Number.isNaN(numero) || numero < 0 || numero > 1000
  const mudou = !invalido && numero !== capAtual
  const pct = capAtual > 0 ? Math.min(100, Math.round((gasto / capAtual) * 100)) : 0
  const local = data.providers.find((p) => p.id === data.provider)?.local

  async function aoSalvar() {
    try {
      await salvar.mutateAsync({ ai_monthly_cap_usd: numero })
      setTeto(null)
      tetoSalvo.disparar()
      toast.success(`Teto do mês salvo: ${formatUsd(numero)}.`)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui salvar o teto.'))
    }
  }

  return (
    <div className="grid gap-3 rounded-md border p-3 text-sm">
      <div className="grid gap-1.5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <span className="text-muted-foreground">Gasto neste mês</span>
          <span className="font-medium tabular-nums">
            {formatUsd(gasto)}
            {capAtual > 0 ? ` de ${formatUsd(capAtual)}` : ' (teto zerado)'}
          </span>
        </div>
        {capAtual > 0 ? (
          <div
            role="progressbar"
            aria-label="Gasto do mês com IA"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={pct}
            className="h-2 overflow-hidden rounded-full bg-muted"
          >
            <GrowBar
              className={cn('rounded-full', data.cap_reached ? 'bg-perigo' : pct >= 80 ? 'bg-aviso' : 'bg-success')}
              value={pct / 100}
            />
          </div>
        ) : null}
        {data.cap_reached && !local ? (
          <p role="alert" className="text-xs text-destructive">
            O teto do mês foi atingido: a IA paga fica parada até o mês virar ou até você aumentar o teto.
          </p>
        ) : null}
      </div>

      <div className="grid gap-1.5">
        <label htmlFor="ai-teto" className="text-sm font-medium">
          Teto mensal de gasto com IA (US$)
        </label>
        <div className="flex flex-wrap gap-2">
          <Input
            id="ai-teto"
            inputMode="decimal"
            value={teto}
            onChange={(e) => {
              setTeto(e.target.value)
              tetoSalvo.limpar()
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && mudou) void aoSalvar()
            }}
            aria-invalid={invalido}
            aria-describedby="ai-teto-ajuda"
            className="max-w-40"
          />
          <Button variant="outline" onClick={() => void aoSalvar()} loading={salvar.isPending} disabled={!mudou || salvar.isPending}>
            <FloppyDisk weight="duotone" />
            {salvar.isPending ? 'Salvando…' : 'Salvar teto'}
          </Button>
          <CheckPop show={tetoSalvo.ativo} label="Teto salvo" className="self-center" />
        </div>
        <p id="ai-teto-ajuda" className="text-xs text-muted-foreground">
          Ao chegar no teto, a IA paga para até o mês virar. Use 0 para não gastar nada. A IA local (Ollama) não conta.
        </p>
        {invalido ? (
          <p role="alert" className="text-xs text-destructive">
            Digite um valor entre 0 e 1000.
          </p>
        ) : null}
      </div>
    </div>
  )
}

function Roteamento({ data }: { data: AiKeyStatus }) {
  const [aberto, setAberto] = useState(false)
  const salvar = useSaveAiSwitches()
  const tarefas: AiTask[] = data.tasks ?? []
  const nomeDo = (id: string) => data.providers.find((p) => p.id === id)?.label ?? id
  const padrao = nomeDo(data.provider)
  const semChave = tarefas.filter((t) => !data.providers.find((p) => p.id === t.provider)?.configured)

  if (tarefas.length === 0) return null

  async function aoMudar(tarefa: AiTask, rota: 'padrao' | AiProviderId) {
    try {
      await salvar.mutateAsync({ routing: { [tarefa.id]: rota } })
      toast.success(`${tarefa.label}: ${rota === 'padrao' ? `fornecedor padrão (${padrao})` : nomeDo(rota)}.`)
    } catch (err) {
      toast.error(mensagem(err, 'Não consegui trocar o fornecedor da tarefa.'))
    }
  }

  return (
    <div className="rounded-md border text-sm">
      <button
        type="button"
        onClick={() => setAberto((v) => !v)}
        aria-expanded={aberto}
        aria-controls="ai-roteamento"
        className="flex w-full items-center justify-between gap-3 p-3 text-left hover:bg-muted/50 focus-visible:bg-muted/50 focus-visible:outline-none"
      >
        <span className="grid gap-0.5">
          <span className="flex items-center gap-2 font-medium">
            <Signpost weight="duotone" className="size-4" />
            Fornecedor por tarefa (avançado)
          </span>
          <span className="text-muted-foreground">
            Por padrão, todas as tarefas usam {padrao}. Abra para mandar uma tarefa para outro fornecedor.
          </span>
        </span>
        <CaretDown
          weight="bold"
          className={cn('size-4 shrink-0 text-muted-foreground transition-transform', aberto && 'rotate-180')}
        />
      </button>
      <Collapse open={aberto} id="ai-roteamento" className="grid gap-3 border-t p-3">
        {semChave.length > 0 ? (
          <ResultState
            tone="parcial"
            title="Algumas tarefas vão para um fornecedor sem chave."
            description="Elas não rodam até você configurar esse fornecedor ou voltar ao padrão."
            missing={semChave.map((t) => t.label)}
          />
        ) : null}
        {tarefas.map((t) => (
          <div key={t.id} className="flex flex-wrap items-center justify-between gap-2">
            <label htmlFor={`ai-rota-${t.id}`} className="font-medium">
              {t.label}
            </label>
            <Select
              id={`ai-rota-${t.id}`}
              value={t.route}
              disabled={salvar.isPending}
              onChange={(e) => void aoMudar(t, e.target.value as 'padrao' | AiProviderId)}
              className="min-w-[14rem]"
            >
              <option value="padrao">Padrão ({padrao})</option>
              {data.providers.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label}
                  {p.configured ? '' : ' · sem configurar'}
                </option>
              ))}
            </Select>
          </div>
        ))}
      </Collapse>
    </div>
  )
}
