import { Robot } from '@phosphor-icons/react'
import { ErrorState } from '@/components/common/ErrorState'
import { BlocoIa } from '@/components/opportunity/BlocoIa'
import { VereditoSelo } from '@/components/opportunity/Veredito'
import { useAiResults, useRunProductAi } from '@/hooks/useAiTasks'
import { situacaoDaTarefaIa } from '@/lib/aiTaskState'
import { formatMoney } from '@/lib/format'
import { AnimatedNumber, SwapText } from '@/lib/motion'
import type { AiSummaryOutput, ExecutiveSummary } from '@/lib/types'
import { cn } from '@/lib/utils'

const POTENCIAL: Record<string, string> = { alto: 'alto', medio: 'médio', baixo: 'baixo' }

const brl = (v: number) => formatMoney(v, 'BRL')

/** Preço e CPA são os números do resumo: contam até o valor (sem dado, mostra o traço). */
function Dinheiro({ valor }: { valor: number | null }) {
  return valor === null || valor === undefined ? <>{formatMoney(valor, 'BRL')}</> : <AnimatedNumber value={valor} format={brl} />
}

interface CorpoProps {
  potencial: string | null
  porQue: string[]
  riscos: string[]
  preco: number | null
  cpa: number | null
  texto: string | null
}

function Corpo({ potencial, porQue, riscos, preco, cpa, texto }: CorpoProps) {
  return (
    <div className="grid gap-3 text-sm">
      {texto ? <p className="leading-relaxed">{texto}</p> : null}
      <dl className="flex flex-wrap gap-x-5 gap-y-1">
        {potencial ? (
          <div className="flex gap-1">
            <dt className="text-muted-foreground">Potencial:</dt>
            <dd className="font-medium">{POTENCIAL[potencial] ?? potencial}</dd>
          </div>
        ) : null}
        <div className="flex gap-1">
          <dt className="text-muted-foreground">Preço recomendado:</dt>
          <dd className="font-medium tabular-nums">
            <Dinheiro valor={preco} />
          </dd>
        </div>
        <div className="flex gap-1">
          <dt className="text-muted-foreground">CPA máximo:</dt>
          <dd className="font-medium tabular-nums">
            <Dinheiro valor={cpa} />
          </dd>
        </div>
      </dl>
      {porQue.length ? (
        <div>
          <h4 className="font-semibold">Por que pode funcionar</h4>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {porQue.map((t, i) => (
              <li key={i}>{t}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {riscos.length ? (
        <div>
          <h4 className="font-semibold">Riscos</h4>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 marker:text-danger">
            {riscos.map((t, i) => (
              <li key={i}>{t}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}

const ETAPAS = [
  { key: 'dados', label: 'Juntar nota, preço e veredito' },
  { key: 'ia', label: 'Escrever o resumo', frases: ['A IA está escrevendo o resumo…', 'Organizando motivos e riscos…'] },
  { key: 'pronto', label: 'Conferir os números' },
]

/**
 * Resumo executivo do produto. O da regra (montado pelo app com a nota e a precificação) aparece
 * sempre; o da IA, sob demanda. Preço e CPA vêm sempre da conta do app, nunca da IA.
 */
export function ResumoExecutivo({
  productId,
  rule,
  className,
}: {
  productId: number
  rule: ExecutiveSummary | null
  className?: string
}) {
  const ai = useAiResults('product', productId, 'executive_summary')
  const run = useRunProductAi(productId)
  const situacao = situacaoDaTarefaIa<AiSummaryOutput>(ai.data, 'executive_summary')

  return (
    <div className={cn('grid gap-5 md:grid-cols-2', className)}>
      <section aria-label="Resumo pela regra" className="grid content-start gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-sm font-semibold">Resumo do app</h3>
          <VereditoSelo verdict={rule?.veredito} />
        </div>
        {rule ? (
          <Corpo
            potencial={rule.potencial}
            porQue={rule.por_que_funciona}
            riscos={rule.riscos}
            preco={rule.preco_recomendado_brl}
            cpa={rule.cpa_maximo_brl}
            texto={rule.texto}
          />
        ) : (
          <p className="text-sm text-muted-foreground">O resumo sai junto com a nota de oportunidade, na próxima rodada de cálculo.</p>
        )}
      </section>

      <section aria-label="Resumo pela IA" className="grid content-start gap-2 md:border-l md:pl-5">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="flex items-center gap-1.5 text-sm font-semibold">
            <Robot weight="duotone" className="size-4 text-primary" aria-hidden="true" />
            Resumo da IA
          </h3>
          {situacao.resultado?.output ? (
            <SwapText value={situacao.resultado.output.veredito ?? ''}>
              <VereditoSelo verdict={situacao.resultado.output.veredito} label={situacao.resultado.output.veredito_label} />
            </SwapText>
          ) : null}
        </div>
        {ai.isError ? (
          <ErrorState compact error={ai.error} onRetry={() => void ai.refetch()} />
        ) : (
          <BlocoIa<AiSummaryOutput>
            situacao={situacao}
            habilitada={ai.data?.enabled}
            onPedir={(force) => run.mutateAsync({ task: 'executive-summary', force })}
            pedindo={run.isPending}
            erroPedido={run.error}
            etapas={ETAPAS}
            rotuloPedir="Pedir resumo da IA"
            rotuloRefazer="Refazer resumo"
            tituloAndamento="IA escrevendo o resumo"
            convite="A IA escreve um parágrafo para decidir rápido: potencial, por que funciona e os riscos."
          >
            {(o) => (
              <Corpo
                potencial={o.potencial}
                porQue={o.por_que_funciona ?? []}
                riscos={o.riscos ?? []}
                preco={o.preco_recomendado_brl}
                cpa={o.cpa_maximo_brl}
                texto={o.texto}
              />
            )}
          </BlocoIa>
        )}
      </section>
    </div>
  )
}
