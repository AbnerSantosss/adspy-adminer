import { useEffect, useRef, useState } from 'react'
import { CircleNotch } from '@phosphor-icons/react'
import { Button, type ButtonProps } from '@/components/ui/button'

interface JobButtonProps extends Omit<ButtonProps, 'onClick'> {
  /**
   * Chamado no clique. Se devolver uma promessa, o botão fica em "Na fila…" até ela terminar.
   * Versão inicial: a consulta periódica de tarefas (5 s) entra nas próximas etapas.
   */
  onRun: () => Promise<unknown> | void
  /** Texto enquanto a tarefa está na fila. */
  queuedLabel?: string
  /** Mantém o botão em "Na fila…" enquanto a tarefa é acompanhada por fora (consulta de 5 em 5 segundos). */
  busy?: boolean
}

export function JobButton({ onRun, queuedLabel = 'Na fila…', busy, children, disabled, ...props }: JobButtonProps) {
  const [queued, setQueued] = useState(false)
  const alive = useRef(true)

  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
    }
  }, [])

  async function handle() {
    setQueued(true)
    try {
      await onRun()
    } finally {
      if (alive.current) setQueued(false)
    }
  }

  const ocupado = queued || !!busy
  return (
    <Button onClick={handle} disabled={disabled || ocupado} aria-busy={ocupado} {...props}>
      {ocupado ? <CircleNotch weight="bold" className="animate-spin" /> : null}
      {ocupado ? queuedLabel : children}
    </Button>
  )
}
