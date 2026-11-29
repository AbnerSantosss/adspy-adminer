import type { ReactNode } from 'react'
import { ArrowsClockwise, Sparkle, WarningCircle } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { ErrorState, motivoDoErroIa } from '@/components/common/ErrorState'
import { JobButton } from '@/components/common/JobButton'
import { AnaliseEmAndamento, type EtapaDaAnalise } from '@/components/feedback/AnaliseEmAndamento'
import { motivoIaDoErro } from '@/hooks/useAiTasks'
import { formatRelative } from '@/lib/format'
import { FadeIn } from '@/lib/motion'
import type { SituacaoTarefaIa } from '@/lib/aiTaskState'
import type { AiResult, AiRunOut } from '@/lib/types'
import { cn } from '@/lib/utils'

interface BlocoIaProps<T> {
  situacao: SituacaoTarefaIa<T>
  /** IA ligada e com chave (`AiResultsOut.enabled`). `undefined` enquanto carrega. */
  habilitada: boolean | undefined
  /** Pede a tarefa. `force` refaz mesmo com resultado atual. */
  onPedir: (force: boolean) => Promise<AiRunOut>
  pedindo: boolean
  /** Erro do próprio pedido (a mutação). */
  erroPedido: unknown
  etapas: EtapaDaAnalise[]
  rotuloPedir: string
  rotuloRefazer?: string
  /** Título do bloco de progresso. */
  tituloAndamento: string
  /** Texto curto quando ainda não há análise. */
  convite?: string
  /** Frase curta ao lado do botão (ex.: o custo de cada pedido). */
  notaDoBotao?: string
  /** Desenha o resultado. */
  children: (saida: T, resultado: AiResult<T>) => ReactNode
  className?: string
}

const ESTADO_DA_ANALISE = { fila: 'fila', rodando: 'rodando' } as const

/**
 * Bloco genérico de tarefa de IA sob demanda: botão de pedir/refazer, progresso (fila → rodando),
 * erro com o motivo e o atalho para Configurações, aviso "dados mudaram" e o resultado.
 * A chave da IA nunca passa por aqui: só o estado e a resposta já pronta.
 */
export function BlocoIa<T>({
  situacao,
  habilitada,
  onPedir,
  pedindo,
  erroPedido,
  etapas,
  rotuloPedir,
  rotuloRefazer = 'Refazer com a IA',
  tituloAndamento,
  convite,
  notaDoBotao,
  children,
  className,
}: BlocoIaProps<T>) {
  const { estado, resultado, erro, desatualizado } = situacao
  const andamento = estado === 'fila' || estado === 'rodando'

  async function pedir(force: boolean) {
    try {
      const out = await onPedir(force)
      if (out.status === 'pronto') toast.success('Já havia uma análise feita com os dados de agora.')
      else if (out.status === 'ja_na_fila') toast.message('Esse pedido já estava na fila.')
      else toast.success('Pedido enviado. A análise aparece aqui quando ficar pronta.')
    } catch {
      // O erro aparece no bloco (ErrorState), sem toast duplicado.
    }
  }

  const desligada = habilitada === false && !resultado && !andamento
  const motivoPedido = erroPedido ? motivoIaDoErro(erroPedido) : undefined

  return (
    <div className={cn('grid gap-3', className)}>
      {andamento ? (
        <AnaliseEmAndamento
          steps={etapas}
          current={estado === 'rodando' ? etapas[Math.min(1, etapas.length - 1)]?.key : etapas[0]?.key}
          state={ESTADO_DA_ANALISE[estado]}
          title={tituloAndamento}
          className="border-dashed bg-transparent"
        />
      ) : null}

      {erroPedido && !andamento ? (
        <ErrorState
          compact
          kind={motivoPedido ? 'ia' : undefined}
          iaReason={motivoPedido}
          error={erroPedido}
          onRetry={() => void pedir(false)}
        />
      ) : estado === 'falhou' ? (
        <ErrorState
          compact
          kind="ia"
          iaReason={motivoDoErroIa(erro ?? undefined)}
          detail={erro ?? undefined}
          onRetry={() => void pedir(true)}
        />
      ) : desligada ? (
        <ErrorState compact kind="ia" iaReason="desligada" />
      ) : null}

      {resultado?.output ? (
        // O resultado entra com fade curto quando o teatro termina; refazer (outro `id`) entra de novo.
        <FadeIn key={resultado.id} duracao="estado" y={6} className="grid gap-3">
          {desatualizado ? (
            <p className="flex items-start gap-2 rounded-md border border-warning/30 bg-warning-bg px-3 py-2 text-sm text-warning">
              <WarningCircle weight="duotone" className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              <span>Os dados do produto mudaram desde esta análise. Vale refazer para ter a leitura de agora.</span>
            </p>
          ) : null}
          {children(resultado.output, resultado)}
          <p className="text-xs text-muted-foreground">
            Feita {formatRelative(resultado.created_at)}
            {resultado.model ? ` · ${resultado.model}` : ''}
          </p>
        </FadeIn>
      ) : !andamento && estado !== 'falhou' && !desligada && convite ? (
        <p className="text-sm text-muted-foreground">{convite}</p>
      ) : null}

      {!andamento && !desligada ? (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <JobButton
            variant={resultado ? 'outline' : 'secondary'}
            size="sm"
            kind="ai_task"
            busy={pedindo}
            onRun={() => pedir(!!resultado)}
          >
            {resultado ? <ArrowsClockwise weight="bold" /> : <Sparkle weight="duotone" />}
            {resultado ? rotuloRefazer : rotuloPedir}
          </JobButton>
          {notaDoBotao ? <span className="text-xs text-muted-foreground">{notaDoBotao}</span> : null}
        </div>
      ) : null}
    </div>
  )
}
