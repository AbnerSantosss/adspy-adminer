import { useEffect, useState } from 'react'
import { CircleNotch, Clock, X } from '@phosphor-icons/react'
import { CheckPop, EASE_SAIDA, m, Shimmer, SwapText, useDuracoes } from '@/lib/motion'
import { cn } from '@/lib/utils'

export interface EtapaDaAnalise {
  key: string
  /** Nome curto da etapa (ex.: "Transcrever o áudio"). */
  label: string
  /**
   * Frases que se alternam enquanto esta etapa roda (ex.: ["Ouvindo o vídeo…", "Separando as falas…"]).
   * Sem elas, usa o próprio `label` com reticências.
   */
  frases?: string[]
}

export type EstadoDaAnalise = 'fila' | 'rodando' | 'ok' | 'erro'

interface AnaliseEmAndamentoProps {
  steps: EtapaDaAnalise[]
  /** `key` da etapa atual. As anteriores aparecem como concluídas. Sem ela, a primeira. */
  current?: string
  state: EstadoDaAnalise
  /** Título do bloco (padrão "Análise em andamento"). */
  title?: string
  /** Frase quando termina bem (padrão "Análise pronta."). */
  doneText?: string
  /** Frase do erro (padrão "A análise parou nesta etapa."). */
  errorText?: string
  /** Frase enquanto espera na fila (padrão "Na fila, começa em instantes…"). */
  queuedText?: string
  className?: string
}

const TROCA_DE_FRASE_MS = 3200

/**
 * Mostra o progresso de uma análise longa (padrão "agent progress theater"): uma frase de status que
 * muda, as etapas virando check e uma barra fina. Os pulsos param quando termina (ok ou erro).
 * Genérico: serve para anatomia, transcrição, roteiro, oportunidade...
 */
export function AnaliseEmAndamento({
  steps,
  current,
  state,
  title = 'Análise em andamento',
  doneText = 'Análise pronta.',
  errorText = 'A análise parou nesta etapa.',
  queuedText = 'Na fila, começa em instantes…',
  className,
}: AnaliseEmAndamentoProps) {
  const dur = useDuracoes()
  const total = Math.max(1, steps.length)
  const achado = current ? steps.findIndex((s) => s.key === current) : 0
  const indiceAtual = state === 'ok' ? total : Math.max(0, achado)
  const etapa = steps[Math.min(indiceAtual, total - 1)]

  // Frase que alterna enquanto a etapa roda.
  const frasesDaEtapa = etapa?.frases && etapa.frases.length > 0 ? etapa.frases : [`${etapa?.label ?? 'Processando'}…`]
  // O giro guarda a etapa a que pertence: mudou a etapa, a contagem volta a 0 sem setState no efeito.
  const chaveDaEtapa = etapa?.key
  const [giroSalvo, setGiro] = useState<{ chave: string | undefined; n: number }>({ chave: chaveDaEtapa, n: 0 })
  const giro = giroSalvo.chave === chaveDaEtapa ? giroSalvo.n : 0
  useEffect(() => {
    if (state !== 'rodando' || frasesDaEtapa.length < 2) return
    const id = window.setInterval(
      () => setGiro((g) => ({ chave: chaveDaEtapa, n: (g.chave === chaveDaEtapa ? g.n : 0) + 1 })),
      TROCA_DE_FRASE_MS,
    )
    return () => window.clearInterval(id)
  }, [state, frasesDaEtapa.length, chaveDaEtapa])

  const frase =
    state === 'ok'
      ? doneText
      : state === 'erro'
        ? errorText
        : state === 'fila'
          ? queuedText
          : frasesDaEtapa[giro % frasesDaEtapa.length]

  // Barra: cada etapa concluída enche uma fatia; a atual conta meia fatia.
  const progresso = state === 'ok' ? 1 : state === 'fila' ? 0.04 : Math.min(0.97, (indiceAtual + 0.5) / total)
  const ativo = state === 'rodando' || state === 'fila'

  return (
    <section
      aria-label={title}
      aria-busy={ativo}
      className={cn('flex flex-col gap-3 rounded-lg border bg-card p-4', className)}
    >
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold">{title}</h3>
        <span className="text-corpo tabular-nums text-muted-foreground">
          {state === 'ok' ? `${total} de ${total}` : `${Math.min(indiceAtual + (state === 'erro' ? 0 : 1), total)} de ${total}`}
        </span>
      </div>

      {/* Frase de status: troca com fade curto; leitor de tela ouve só a mudança. */}
      <p
        aria-live="polite"
        className={cn(
          'min-h-5 text-sm',
          state === 'erro' ? 'text-danger' : state === 'ok' ? 'text-success' : 'text-foreground',
        )}
      >
        {/* Ponto que pulsa só enquanto há trabalho; o texto fica sempre com contraste cheio. */}
        {ativo ? (
          <span className="pulso-suave mr-2 inline-block size-1.5 rounded-full bg-primary align-middle" aria-hidden="true" />
        ) : null}
        <SwapText value={`${state}-${etapa?.key}-${giro}`}>{frase}</SwapText>
      </p>

      {/* Barra fina de progresso; a varredura corre por cima só enquanto há trabalho (some com movimento reduzido). */}
      <div
        role="progressbar"
        aria-label={title}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(progresso * 100)}
        className="relative h-1 w-full overflow-hidden rounded-full bg-muted"
      >
        <m.div
          className={cn(
            'h-full w-full origin-left rounded-full',
            state === 'erro' ? 'bg-danger' : state === 'ok' ? 'bg-success' : 'bg-primary',
          )}
          initial={false}
          animate={{ scaleX: progresso }}
          transition={{ duration: dur.layout, ease: EASE_SAIDA }}
        />
        {/* Depois da barra: a barra tem transform e pintaria por cima. */}
        <Shimmer active={ativo} />
      </div>

      <ol className="flex flex-col gap-2">
        {steps.map((s, i) => {
          const feito = state === 'ok' || i < indiceAtual
          const atual = !feito && i === indiceAtual
          const falhou = atual && state === 'erro'
          const rodando = atual && state === 'rodando'
          return (
            <li
              key={s.key}
              className={cn(
                'flex items-center gap-2.5 text-sm transition-colors duration-estado',
                feito ? 'text-foreground' : atual ? 'font-medium text-foreground' : 'text-muted-foreground',
              )}
            >
              <span
                className={cn(
                  'flex size-5 shrink-0 items-center justify-center rounded-full border transition-colors duration-estado',
                  feito && 'border-success bg-success text-white dark:text-background',
                  falhou && 'border-danger bg-danger-bg text-danger',
                  rodando && 'border-primary text-primary',
                  !feito && !falhou && !rodando && 'border-border text-muted-foreground',
                )}
                aria-hidden="true"
              >
                {feito ? (
                  <CheckPop show size={12} className="text-current" />
                ) : falhou ? (
                  <X weight="bold" className="size-3" />
                ) : rodando ? (
                  <CircleNotch weight="bold" className="size-3 animate-spin" />
                ) : atual && state === 'fila' ? (
                  <Clock weight="bold" className="size-3" />
                ) : (
                  <span className="text-2xs font-semibold tabular-nums">{i + 1}</span>
                )}
              </span>
              <span>{s.label}</span>
              <span className="sr-only">
                {feito ? '(concluída)' : falhou ? '(com erro)' : rodando ? '(em andamento)' : '(a fazer)'}
              </span>
            </li>
          )
        })}
      </ol>
    </section>
  )
}
