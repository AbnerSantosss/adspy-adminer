import { CheckCircle, Flask, Robot, XCircle } from '@phosphor-icons/react'
import { ErrorState } from '@/components/common/ErrorState'
import { BlocoIa } from '@/components/opportunity/BlocoIa'
import { useAiResults, useRunProductAi } from '@/hooks/useAiTasks'
import { situacaoDaTarefaIa } from '@/lib/aiTaskState'
import { formatPercent } from '@/lib/format'
import { AnimatedNumber, SwapText } from '@/lib/motion'
import type { AiVerdictOutput, RuleVerdict, VerdictKey } from '@/lib/types'
import { cn } from '@/lib/utils'

const SELO: Record<string, { rotulo: string; tom: string; Icone: typeof CheckCircle }> = {
  modelar: { rotulo: 'Modelar', tom: 'border-success/30 bg-success-bg text-success', Icone: CheckCircle },
  validar: { rotulo: 'Validar antes', tom: 'border-warning/30 bg-warning-bg text-warning', Icone: Flask },
  descartar: { rotulo: 'Descartar', tom: 'border-danger/30 bg-danger-bg text-danger', Icone: XCircle },
}

/** Selo do veredito: modelar (verde), validar (amarelo), descartar (vermelho). */
export function VereditoSelo({
  verdict,
  label,
  size = 'sm',
  className,
}: {
  verdict: VerdictKey | null | undefined
  label?: string | null
  size?: 'sm' | 'md'
  className?: string
}) {
  if (!verdict) return null
  const s = SELO[verdict] ?? { rotulo: label ?? verdict, tom: 'border-border bg-muted text-muted-foreground', Icone: Flask }
  const { Icone } = s
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1 rounded-full border font-semibold',
        size === 'md' ? 'px-2.5 py-0.5 text-sm' : 'px-2 text-xs leading-5',
        s.tom,
        className,
      )}
      title={label ?? undefined}
    >
      <Icone weight="fill" className={size === 'md' ? 'size-4' : 'size-3.5'} aria-hidden="true" />
      {s.rotulo}
    </span>
  )
}

function Lista({ titulo, itens, tom }: { titulo: string; itens: string[]; tom?: 'risco' }) {
  if (!itens.length) return null
  return (
    <div>
      <h4 className="text-sm font-semibold">{titulo}</h4>
      <ul className="mt-1 grid gap-1 text-sm">
        {itens.map((t, i) => (
          <li key={i} className="flex gap-2">
            <span aria-hidden="true" className={cn('mt-2 size-1.5 shrink-0 rounded-full', tom === 'risco' ? 'bg-danger' : 'bg-muted-foreground/60')} />
            <span className="min-w-0">{t}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

const POTENCIAL: Record<string, string> = { alto: 'Alto', medio: 'Médio', baixo: 'Baixo' }

const ETAPAS = [
  { key: 'dados', label: 'Juntar os dados do produto', frases: ['Lendo nota, preço e anúncios…'] },
  { key: 'ia', label: 'Pedir a leitura da IA', frases: ['A IA está pesando os sinais…', 'Comparando com o mercado brasileiro…'] },
  { key: 'pronto', label: 'Montar o veredito' },
]

/**
 * Veredito do produto. O de regra (da nota) sempre aparece; o da IA aparece quando existe, com o
 * botão para pedir ou refazer. Se os dados mudaram depois da análise da IA, avisa.
 */
export function Veredito({ productId, rule, className }: { productId: number; rule: RuleVerdict | null; className?: string }) {
  const ai = useAiResults('product', productId, 'opportunity_verdict')
  const run = useRunProductAi(productId)
  const situacao = situacaoDaTarefaIa<AiVerdictOutput>(ai.data, 'opportunity_verdict')

  return (
    <div className={cn('grid gap-5 md:grid-cols-2', className)}>
      <section aria-label="Veredito pela regra" className="grid content-start gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-sm font-semibold">Pela regra</h3>
          <VereditoSelo verdict={rule?.verdict} label={rule?.label} size="md" />
        </div>
        {rule ? (
          <>
            <p className="text-sm text-muted-foreground">{rule.label}</p>
            <Lista titulo="Por quê" itens={rule.reasons} />
          </>
        ) : (
          <p className="text-sm text-muted-foreground">Sem veredito ainda: a nota de oportunidade não foi calculada.</p>
        )}
        <p className="text-xs text-muted-foreground">Conta fixa do app: 70 ou mais modelar; 50 a 69 validar; abaixo, descartar.</p>
      </section>

      <section aria-label="Veredito da IA" className="grid content-start gap-2 md:border-l md:pl-5">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="flex items-center gap-1.5 text-sm font-semibold">
            <Robot weight="duotone" className="size-4 text-primary" aria-hidden="true" />
            Pela IA
          </h3>
          {situacao.resultado?.output ? (
            // Selo troca (sai e entra) quando a IA refaz e muda de ideia.
            <SwapText value={situacao.resultado.output.verdict}>
              <VereditoSelo verdict={situacao.resultado.output.verdict} label={situacao.resultado.output.label} size="md" />
            </SwapText>
          ) : null}
        </div>
        {ai.isError ? null : (
          <BlocoIa<AiVerdictOutput>
            situacao={situacao}
            habilitada={ai.data?.enabled}
            onPedir={(force) => run.mutateAsync({ task: 'opportunity-verdict', force })}
            pedindo={run.isPending}
            erroPedido={run.error}
            etapas={ETAPAS}
            rotuloPedir="Pedir veredito da IA"
            rotuloRefazer="Refazer veredito"
            tituloAndamento="IA analisando o produto"
            convite="Uma segunda opinião: a IA lê os mesmos dados e diz se vale modelar no Brasil, com motivos e riscos."
          >
            {(o) => (
              <div className="grid gap-3">
                <p className="text-sm">{o.label}</p>
                <dl className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
                  <div className="flex gap-1">
                    <dt className="text-muted-foreground">Potencial no Brasil:</dt>
                    <dd className="font-medium">{POTENCIAL[o.br_potential] ?? o.br_potential}</dd>
                  </div>
                  {typeof o.confidence === 'number' ? (
                    <div className="flex gap-1">
                      <dt className="text-muted-foreground">Confiança da IA:</dt>
                      <dd className="font-medium tabular-nums">
                        <AnimatedNumber value={o.confidence * 100} format={(v) => formatPercent(v)} />
                      </dd>
                    </div>
                  ) : null}
                </dl>
                <Lista titulo="Motivos" itens={o.reasons ?? []} />
                <Lista titulo="Riscos" itens={o.risks ?? []} tom="risco" />
                {o.br_adaptation ? (
                  <div>
                    <h4 className="text-sm font-semibold">Como adaptar para o Brasil</h4>
                    <p className="mt-1 text-sm">{o.br_adaptation}</p>
                  </div>
                ) : null}
              </div>
            )}
          </BlocoIa>
        )}
        {ai.isError ? <ErrorState compact error={ai.error} onRetry={() => void ai.refetch()} /> : null}
      </section>
    </div>
  )
}
