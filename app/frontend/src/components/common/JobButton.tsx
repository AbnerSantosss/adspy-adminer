import { useEffect, useRef, useState } from 'react'
import { CircleNotch } from '@phosphor-icons/react'
import { Button, type ButtonProps } from '@/components/ui/button'
import { rotuloDaTarefa, type FaseDaTarefa } from '@/lib/jobLabels'
import { CheckPop, Shimmer, SwapText } from '@/lib/motion'
import { cn } from '@/lib/utils'

/** Quanto tempo o check de "terminou" fica ao lado do rótulo. */
const CHECK_MS = 1600

interface JobButtonProps extends Omit<ButtonProps, 'onClick'> {
  /**
   * Chamado no clique. Se devolver uma promessa, o botão fica em "Na fila…" até ela terminar.
   * Versão inicial: a consulta periódica de tarefas (5 s) entra nas próximas etapas.
   */
  onRun: () => Promise<unknown> | void
  /** Texto enquanto ocupado. Se vier, vence o rótulo do `kind`. Padrão "Na fila…". */
  queuedLabel?: string
  /** Mantém o botão ocupado enquanto a tarefa é acompanhada por fora (consulta de 5 em 5 segundos). */
  busy?: boolean
  /**
   * Tipo da tarefa no backend (ex.: `transcribe`). Com ele, o texto ocupado vem de `lib/jobLabels`:
   * "Na fila…" enquanto o pedido é enviado e o rótulo de execução (ex.: "Transcrevendo o áudio…")
   * enquanto `busy`.
   */
  kind?: string
  /** Força a fase do rótulo do `kind` (ex.: `fila` quando o job ainda está `queued`). */
  phase?: Extract<FaseDaTarefa, 'fila' | 'rodando'>
  /**
   * A tarefa acompanhada por fora (`busy`) terminou com erro: não mostra o check de "terminou".
   * Erro no próprio `onRun` já é percebido sozinho.
   */
  failed?: boolean
}

/**
 * Botão que dispara uma tarefa. Ocupado: varredura de brilho (só enquanto há trabalho real) e o
 * rótulo de estado trocando; ao terminar sem erro, um check curto (movimento-hyperframes, lote 2).
 */
export function JobButton({ onRun, queuedLabel, busy, kind, phase, failed, children, disabled, className, ...props }: JobButtonProps) {
  const [queued, setQueued] = useState(false)
  const alive = useRef(true)
  // Erro no último `onRun` (estado, não ref: é lido no render para decidir o check).
  const [falhou, setFalhou] = useState(false)

  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
    }
  }, [])

  async function handle() {
    setFalhou(false)
    setQueued(true)
    try {
      await onRun()
    } catch (erro) {
      if (alive.current) setFalhou(true)
      throw erro
    } finally {
      if (alive.current) setQueued(false)
    }
  }

  const ocupado = queued || !!busy
  // Check ao sair de "ocupado": a troca de estado é ajustada no render (padrão do React para
  // "estado que depende da prop anterior"), e só o sumiço depois de 1,6 s fica no efeito.
  const [eraOcupado, setEraOcupado] = useState(ocupado)
  const [check, setCheck] = useState(false)
  if (eraOcupado !== ocupado) {
    setEraOcupado(ocupado)
    // Com `busy` acompanhado por fora, só mostra o check se quem chama informa a falha
    // (`failed === false`); sem essa informação, não dá para afirmar que terminou bem.
    setCheck(!ocupado && !falhou && (busy === undefined ? true : failed === false))
  }
  useEffect(() => {
    if (!check) return
    const id = window.setTimeout(() => setCheck(false), CHECK_MS)
    return () => window.clearTimeout(id)
  }, [check])

  const rotuloOcupado =
    queuedLabel ?? (kind ? rotuloDaTarefa(kind, phase ?? (busy && !queued ? 'rodando' : 'fila')) : 'Na fila…')
  return (
    <Button
      onClick={handle}
      disabled={disabled || ocupado}
      aria-busy={ocupado}
      className={cn('relative overflow-hidden', className)}
      {...props}
    >
      <Shimmer active={ocupado} />
      {ocupado ? <CircleNotch weight="bold" className="animate-spin" /> : null}
      {ocupado ? <SwapText value={rotuloOcupado} /> : children}
      <CheckPop show={check && !ocupado} label="Concluído" />
    </Button>
  )
}
