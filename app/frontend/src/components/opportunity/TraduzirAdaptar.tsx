import { useState } from 'react'
import { CheckCircle, CircleNotch, Translate, WarningCircle } from '@phosphor-icons/react'
import { CopyButton } from '@/components/common/CopyButton'
import { ErrorState } from '@/components/common/ErrorState'
import { BlocoIa } from '@/components/opportunity/BlocoIa'
import { AvisoNaoModelar } from '@/components/sensitive/RoteiroConforme'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { useAiResults, useRunTranslateAdapt } from '@/hooks/useAiTasks'
import { situacaoDaTarefaIa } from '@/lib/aiTaskState'
import { ehNaoModelar } from '@/lib/api'
import { languageName } from '@/lib/format'
import { capitalizar } from '@/lib/sensitive'
import type { AiTranslateOutput } from '@/lib/types'
import { cn } from '@/lib/utils'
import { SkeletonBlock } from '@/components/common/Skeleton'

const ETAPAS = [
  { key: 'ler', label: 'Ler o anúncio', frases: ['Lendo a copy e a transcrição…'] },
  { key: 'traduzir', label: 'Traduzir e adaptar', frases: ['Traduzindo para o português…', 'Trocando referências que não funcionam aqui…'] },
  { key: 'conferir', label: 'Conferir riscos culturais' },
]

function Texto({ titulo, texto }: { titulo: string; texto: string | null | undefined }) {
  if (!texto?.trim()) return null
  return (
    <section className="grid gap-1">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{titulo}</h3>
        <CopyButton text={texto} label="Copiar" variant="ghost" aria-label={`Copiar ${titulo.toLowerCase()}`} />
      </div>
      <p className="whitespace-pre-line rounded-md bg-muted/50 px-3 py-2 text-sm leading-relaxed">{texto}</p>
    </section>
  )
}

function Lista({ titulo, itens, risco }: { titulo: string; itens: string[]; risco?: boolean }) {
  if (!itens.length) return null
  return (
    <section>
      <h3 className="text-sm font-semibold">{titulo}</h3>
      <ul className={cn('mt-1 list-disc space-y-0.5 pl-5 text-sm', risco && 'marker:text-danger')}>
        {itens.map((t, i) => (
          <li key={i}>{t}</li>
        ))}
      </ul>
    </section>
  )
}

function Saida({ o }: { o: AiTranslateOutput }) {
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="text-muted-foreground">
          Idioma original: <span className="font-medium text-foreground">{o.idioma_original ? languageName(o.idioma_original) : 'não identificado'}</span>
        </span>
        {o.ja_em_portugues ? <span className="rounded-full border px-2 text-xs leading-5 text-muted-foreground">Já estava em português</span> : null}
        {o.pode_modelar_br ? (
          <span className="inline-flex items-center gap-1 rounded-full border border-success/30 bg-success-bg px-2 text-xs font-semibold leading-5 text-success">
            <CheckCircle weight="fill" className="size-3.5" aria-hidden="true" />
            Pode modelar no Brasil
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 rounded-full border border-warning/30 bg-warning-bg px-2 text-xs font-semibold leading-5 text-warning">
            <WarningCircle weight="fill" className="size-3.5" aria-hidden="true" />
            Modelar no Brasil exige mudanças
          </span>
        )}
      </div>
      <Texto titulo="Gancho" texto={o.gancho_pt} />
      <Texto titulo="Copy" texto={o.copy_pt} />
      <Texto titulo="Chamada para ação (CTA)" texto={o.cta_pt} />
      <Texto titulo="Transcrição" texto={o.transcricao_pt} />
      {o.adaptacao_cultural ? (
        <section className="grid gap-1">
          <h3 className="text-sm font-semibold">Adaptação cultural</h3>
          <p className="text-sm leading-relaxed">{o.adaptacao_cultural}</p>
        </section>
      ) : null}
      <Lista titulo="Ajustes para o Brasil" itens={o.ajustes ?? []} />
      <Lista titulo="Riscos culturais" itens={o.riscos_culturais ?? []} risco />
    </div>
  )
}

/**
 * Botão "Traduzir e adaptar para o Brasil" do painel de ações do criativo. Abre uma janela com o
 * pedido à IA, o progresso e o resultado (transcrição, copy, gancho e CTA em português, adaptação
 * cultural, se dá para modelar no Brasil, ajustes e riscos).
 * Criativo "não modelar" (plano v5) não é traduzido: a janela mostra o aviso e o roteiro em
 * conformidade. O bloqueio vem do dossiê (`naoModelar`), de `blocked` nos resultados ou do 409.
 */
export function TraduzirAdaptar({
  creativeId,
  naoModelar,
  className,
}: {
  creativeId: number
  /** Motivos do "não modelar" já conhecidos pelo dossiê (null: livre). */
  naoModelar?: string[] | null
  className?: string
}) {
  const [aberto, setAberto] = useState(false)
  const ai = useAiResults('creative', creativeId, 'translate_adapt')
  const run = useRunTranslateAdapt(creativeId)
  const situacao = situacaoDaTarefaIa<AiTranslateOutput>(ai.data, 'translate_adapt')
  const andamento = situacao.estado === 'fila' || situacao.estado === 'rodando'
  const erroDoPedido = run.error
  const motivosBloqueio =
    naoModelar ??
    (ai.data?.blocked
      ? ai.data.blocked.reasons.map(capitalizar)
      : ehNaoModelar(erroDoPedido)
        ? (erroDoPedido.reasons ?? []).map(capitalizar)
        : null)

  const rotulo = andamento
    ? 'Traduzindo…'
    : situacao.resultado
      ? 'Ver tradução para o Brasil'
      : 'Traduzir e adaptar para o Brasil'

  return (
    <>
      <Button variant="secondary" size="sm" className={className} onClick={() => setAberto(true)} aria-haspopup="dialog">
        {andamento ? (
          <CircleNotch weight="bold" className="size-4 animate-spin text-primary" />
        ) : (
          <Translate weight="duotone" className="size-4 text-primary" />
        )}
        <span className="min-w-0">{rotulo}</span>
      </Button>
      <Dialog open={aberto} onOpenChange={setAberto}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Traduzir e adaptar para o Brasil</DialogTitle>
            <DialogDescription>
              A IA traduz a fala e o texto do anúncio e diz o que mudar para funcionar aqui.
            </DialogDescription>
          </DialogHeader>
          {motivosBloqueio ? (
            <AvisoNaoModelar creativeId={creativeId} motivos={motivosBloqueio} />
          ) : ai.isPending ? (
            <SkeletonBlock variant="analise" label="Carregando a tradução…" />
          ) : ai.isError ? (
            <ErrorState compact error={ai.error} onRetry={() => void ai.refetch()} />
          ) : (
            <BlocoIa<AiTranslateOutput>
              situacao={situacao}
              habilitada={ai.data?.enabled}
              onPedir={(force) => run.mutateAsync({ force })}
              pedindo={run.isPending}
              erroPedido={run.error}
              etapas={ETAPAS}
              rotuloPedir="Traduzir e adaptar"
              rotuloRefazer="Refazer a tradução"
              tituloAndamento="IA traduzindo o anúncio"
              convite="Ainda não traduzido. A tradução usa a transcrição do vídeo quando ela existe."
            >
              {(o) => <Saida o={o} />}
            </BlocoIa>
          )}
        </DialogContent>
      </Dialog>
    </>
  )
}
