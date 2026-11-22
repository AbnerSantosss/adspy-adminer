import { useState } from 'react'
import { CheckCircle, CircleNotch, ProhibitInset, ShieldCheck, WarningCircle } from '@phosphor-icons/react'
import { CopyButton } from '@/components/common/CopyButton'
import { ErrorState } from '@/components/common/ErrorState'
import { BlocoIa } from '@/components/opportunity/BlocoIa'
import { Button, type ButtonProps } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { useCompliantScript, useRunCompliantScript } from '@/hooks/useSensitive'
import { situacaoDaTarefaIa } from '@/lib/aiTaskState'
import { textoDoRoteiro } from '@/lib/sensitive'
import type { AiCompliantScriptOutput } from '@/lib/types'
import { cn } from '@/lib/utils'
import { SkeletonBlock } from '@/components/common/Skeleton'

/**
 * Roteiro em conformidade: para anúncio "não modelar", a IA escreve um anúncio novo para o mesmo
 * público, sem promessa de cura, sem antes e depois e com o aviso de saúde. O anúncio original
 * nunca é copiado. Ver [[plano-v5-nichos-sensiveis]].
 */

const ETAPAS = [
  { key: 'ler', label: 'Entender o anúncio', frases: ['Lendo o público, a dor e o ângulo…'] },
  {
    key: 'escrever',
    label: 'Escrever um roteiro novo',
    frases: ['Trocando a promessa por um benefício possível…', 'Montando as cenas…'],
  },
  { key: 'conferir', label: 'Conferir as regras de anúncio', frases: ['Conferindo as regras da Meta e da Anvisa…'] },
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

function Lista({ titulo, itens, tom }: { titulo: string; itens: string[] | undefined; tom?: 'aviso' | 'perigo' }) {
  if (!itens?.length) return null
  return (
    <section>
      <h3 className="text-sm font-semibold">{titulo}</h3>
      <ul
        className={cn(
          'mt-1 list-disc space-y-0.5 pl-5 text-sm',
          tom === 'aviso' && 'marker:text-warning',
          tom === 'perigo' && 'marker:text-danger',
        )}
      >
        {itens.map((t, i) => (
          <li key={i}>{t}</li>
        ))}
      </ul>
    </section>
  )
}

function Saida({ o }: { o: AiCompliantScriptOutput }) {
  const inteiro = textoDoRoteiro(o)
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          {o.titulo ? <p className="text-base font-semibold text-balance">{o.titulo}</p> : null}
          {o.conforme === false ? (
            <span className="mt-1 inline-flex items-center gap-1 rounded-full border border-warning/30 bg-warning-bg px-2 text-xs font-semibold leading-5 text-warning">
              <WarningCircle weight="fill" className="size-3.5" aria-hidden="true" />
              Revise antes de usar
            </span>
          ) : (
            <span className="mt-1 inline-flex items-center gap-1 rounded-full border border-success/30 bg-success-bg px-2 text-xs font-semibold leading-5 text-success">
              <CheckCircle weight="fill" className="size-3.5" aria-hidden="true" />
              Dentro das regras de anúncio
            </span>
          )}
        </div>
        {inteiro ? <CopyButton text={inteiro} label="Copiar roteiro inteiro" /> : null}
      </div>

      <Lista titulo="Atenção" itens={o.alertas} tom="aviso" />

      {o.angulo || o.gancho || o.publico ? (
        <dl className="grid gap-2 rounded-md border px-3 py-2 text-sm sm:grid-cols-3">
          {o.angulo ? (
            <div className="min-w-0">
              <dt className="text-xs text-muted-foreground">Ângulo</dt>
              <dd>{o.angulo}</dd>
            </div>
          ) : null}
          {o.gancho ? (
            <div className="min-w-0">
              <dt className="text-xs text-muted-foreground">Gancho</dt>
              <dd>{o.gancho}</dd>
            </div>
          ) : null}
          {o.publico ? (
            <div className="min-w-0">
              <dt className="text-xs text-muted-foreground">Público</dt>
              <dd>{o.publico}</dd>
            </div>
          ) : null}
        </dl>
      ) : null}

      {o.cenas?.length ? (
        <section>
          <h3 className="text-sm font-semibold">Cenas</h3>
          <ol className="mt-2 grid gap-2">
            {o.cenas.map((c, i) => (
              <li key={i} className="grid gap-1 rounded-md bg-muted/50 px-3 py-2 text-sm">
                <p className="flex flex-wrap items-baseline gap-2">
                  <span className="font-semibold tabular-nums">Cena {i + 1}</span>
                  {c.tempo ? <span className="text-xs tabular-nums text-muted-foreground">{c.tempo}</span> : null}
                </p>
                {c.visual ? <p>{c.visual}</p> : null}
                {c.fala ? (
                  <p>
                    <span className="text-muted-foreground">Fala: </span>
                    {c.fala}
                  </p>
                ) : null}
                {c.texto_tela ? (
                  <p>
                    <span className="text-muted-foreground">Texto na tela: </span>
                    {c.texto_tela}
                  </p>
                ) : null}
              </li>
            ))}
          </ol>
        </section>
      ) : null}

      <Texto titulo="Título do anúncio" texto={o.titulo_anuncio} />
      <Texto titulo="Texto do anúncio" texto={o.texto_anuncio} />
      <Texto titulo="Chamada para ação (CTA)" texto={o.cta} />
      {o.aviso_saude ? (
        <section className="grid gap-1">
          <h3 className="text-sm font-semibold">Aviso de saúde</h3>
          <p className="flex items-start gap-2 rounded-md border border-info/30 bg-info-bg px-3 py-2 text-sm text-info">
            <ShieldCheck weight="duotone" className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <span>{o.aviso_saude}</span>
          </p>
        </section>
      ) : null}
      <Lista titulo="Cuidados ao produzir" itens={o.cuidados} />
    </div>
  )
}

/** Janela do roteiro em conformidade de um criativo. */
export function RoteiroConformeDialog({
  creativeId,
  open,
  onOpenChange,
  motivos,
}: {
  creativeId: number
  open: boolean
  onOpenChange: (v: boolean) => void
  /** Por que o original é "não modelar" (mostrado no topo). */
  motivos?: string[]
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Roteiro em conformidade</DialogTitle>
          <DialogDescription>
            Este anúncio não deve ser copiado. A IA escreve um anúncio novo para o mesmo público, sem promessa de
            cura, sem antes e depois e com o aviso de saúde.
          </DialogDescription>
        </DialogHeader>
        <ConteudoRoteiro creativeId={creativeId} motivos={motivos} />
      </DialogContent>
    </Dialog>
  )
}

function ConteudoRoteiro({ creativeId, motivos }: { creativeId: number; motivos?: string[] }) {
  const ai = useCompliantScript(creativeId, true)
  const run = useRunCompliantScript(creativeId)
  const situacao = situacaoDaTarefaIa<AiCompliantScriptOutput>(ai.data, 'compliant_script')

  return (
    <div className="grid gap-4">
      {motivos?.length ? (
        <div className="rounded-md border border-perigo/30 bg-perigo/10 px-3 py-2 text-sm">
          <p className="flex items-center gap-1.5 font-semibold text-perigo">
            <ProhibitInset weight="bold" className="size-4" aria-hidden="true" />
            Por que o original é "não modelar"
          </p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 marker:text-perigo">
            {motivos.map((m) => (
              <li key={m}>{m}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {ai.isPending ? (
        <SkeletonBlock variant="analise" label="Carregando o roteiro em conformidade…" />
      ) : ai.isError ? (
        <ErrorState compact error={ai.error} onRetry={() => void ai.refetch()} />
      ) : (
        <BlocoIa<AiCompliantScriptOutput>
          situacao={situacao}
          habilitada={ai.data?.enabled}
          onPedir={(force) => run.mutateAsync({ force })}
          pedindo={run.isPending}
          erroPedido={run.error}
          etapas={ETAPAS}
          rotuloPedir="Escrever roteiro em conformidade"
          rotuloRefazer="Escrever outro roteiro"
          tituloAndamento="IA escrevendo o roteiro"
          convite="Ainda não há roteiro. A IA usa o público e a dor do anúncio, nunca as frases dele."
        >
          {(o) => <Saida o={o} />}
        </BlocoIa>
      )}
    </div>
  )
}

/** Botão que abre o roteiro em conformidade (no lugar de "Modelar" em anúncio "não modelar"). */
export function BotaoRoteiroConforme({
  creativeId,
  motivos,
  rotulo = 'Roteiro em conformidade',
  variant = 'secondary',
  size = 'sm',
  className,
}: {
  creativeId: number
  motivos?: string[]
  rotulo?: string
  variant?: ButtonProps['variant']
  size?: ButtonProps['size']
  className?: string
}) {
  const [aberto, setAberto] = useState(false)
  // Só consulta o andamento depois que a janela foi aberta uma vez (evita pedido em toda lista).
  const [ja, setJa] = useState(false)
  const ai = useCompliantScript(creativeId, ja)
  const situacao = situacaoDaTarefaIa<AiCompliantScriptOutput>(ai.data, 'compliant_script')
  const andamento = situacao.estado === 'fila' || situacao.estado === 'rodando'
  // No botão principal (fundo da cor primária) o ícone fica na cor do texto.
  const corIcone = variant === 'default' ? undefined : 'text-primary'

  return (
    <>
      <Button
        variant={variant}
        size={size}
        className={className}
        aria-haspopup="dialog"
        onClick={() => {
          setJa(true)
          setAberto(true)
        }}
      >
        {andamento ? (
          <CircleNotch weight="bold" className={cn('size-4 animate-spin', corIcone)} aria-hidden="true" />
        ) : (
          <ShieldCheck weight="duotone" className={cn('size-4', corIcone)} aria-hidden="true" />
        )}
        <span className="min-w-0">{andamento ? 'Escrevendo o roteiro…' : rotulo}</span>
      </Button>
      <RoteiroConformeDialog creativeId={creativeId} open={aberto} onOpenChange={setAberto} motivos={motivos} />
    </>
  )
}

/**
 * Aviso de "não modelar" para tarefas que copiam o anúncio (tradução, brief): mostra os motivos e
 * oferece o roteiro em conformidade.
 */
export function AvisoNaoModelar({
  creativeId,
  motivos,
  detalhe,
  className,
}: {
  creativeId: number
  motivos: string[]
  detalhe?: string
  className?: string
}) {
  return (
    <div className={cn('grid gap-2 rounded-md border border-perigo/30 bg-perigo/10 px-3 py-3 text-sm', className)}>
      <p className="flex items-center gap-1.5 font-semibold text-perigo">
        <ProhibitInset weight="bold" className="size-4" aria-hidden="true" />
        Este anúncio é "não modelar"
      </p>
      <p>{detalhe || 'Ele não pode ser traduzido nem copiado. Dá para pedir um roteiro novo, dentro das regras.'}</p>
      {motivos.length ? (
        <ul className="list-disc space-y-0.5 pl-5 marker:text-perigo">
          {motivos.map((m) => (
            <li key={m}>{m}</li>
          ))}
        </ul>
      ) : null}
      <div>
        <BotaoRoteiroConforme creativeId={creativeId} motivos={motivos} />
      </div>
    </div>
  )
}
