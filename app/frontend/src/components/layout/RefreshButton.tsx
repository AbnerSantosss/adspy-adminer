import { useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { ArrowsClockwise } from '@phosphor-icons/react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { useHealth } from '@/hooks/useHealth'
import { useCollectNow } from '@/hooks/useOps'
import { plural } from '@/lib/crescimento'
import { formatDateTime } from '@/lib/format'
import type { HealthStatus } from '@/lib/types'
import { cn } from '@/lib/utils'

/** De quanto em quanto tempo a fila é consultada enquanto a coleta pedida aqui está andando. */
const CONSULTA_MS = 8000
/** Tempo para a fila aparecer ocupada depois do pedido; passado isso, fila vazia quer dizer "acabou". */
const ESPERA_INICIAL_MS = 20_000
/** Depois deste tempo o botão para de acompanhar (a coleta segue no servidor). */
const LIMITE_MS = 30 * 60_000

type Fase = 'parado' | 'pedindo' | 'coletando'

function temTrabalho(saude: HealthStatus | undefined) {
  const filas = [...Object.values(saude?.pending_jobs ?? {}), ...Object.values(saude?.running_jobs ?? {})]
  return filas.some((n) => n > 0)
}

/**
 * "Atualizar" do topo: pede uma coleta nova (palavras-chave ativas e páginas acompanhadas),
 * recarrega na hora os dados que já estão no app e recarrega de novo quando a coleta termina.
 */
export function RefreshButton({ className }: { className?: string }) {
  const qc = useQueryClient()
  const { data: saude } = useHealth()
  const coletar = useCollectNow()
  const [fase, setFase] = useState<Fase>('parado')
  const inicio = useRef(0)
  const viuTrabalho = useRef(false)

  // Enquanto acompanha, consulta a fila mais vezes do que os 30 s normais do indicador.
  useEffect(() => {
    if (fase !== 'coletando') return
    const id = window.setInterval(() => qc.invalidateQueries({ queryKey: ['health'] }), CONSULTA_MS)
    return () => window.clearInterval(id)
  }, [fase, qc])

  useEffect(() => {
    if (fase !== 'coletando' || !saude) return
    const passou = Date.now() - inicio.current
    if (temTrabalho(saude)) {
      viuTrabalho.current = true
      if (passou < LIMITE_MS) return
      setFase('parado')
      qc.invalidateQueries()
      toast.info('A coleta ainda está andando. Recarreguei a tela com o que já chegou.')
      return
    }
    if (!viuTrabalho.current && passou < ESPERA_INICIAL_MS) return
    setFase('parado')
    qc.invalidateQueries()
    toast.success('Coleta terminada. A tela já mostra os dados novos.')
  }, [fase, saude, qc])

  async function atualizar() {
    if (fase === 'coletando') {
      // Já há coleta pedida: o clique só recarrega a tela, sem pedir outra.
      await qc.invalidateQueries()
      toast.info('Tela recarregada. A coleta continua andando.')
      return
    }
    setFase('pedindo')
    try {
      const r = await coletar.mutateAsync()
      if (r.skipped) {
        setFase('parado')
        toast.warning('A coleta não começou agora. Recarreguei a tela com o que já estava no app.', {
          description: `Motivo: ${r.skipped}.`,
        })
        return
      }
      if (r.keywords + r.pages === 0) {
        setFase('parado')
        toast.info('Nada novo para buscar agora. Tela recarregada.')
        return
      }
      inicio.current = Date.now()
      viuTrabalho.current = false
      setFase('coletando')
      const partes = [
        r.keywords ? plural(r.keywords, 'palavra-chave', 'palavras-chave') : '',
        r.pages ? plural(r.pages, 'página', 'páginas') : '',
      ].filter(Boolean)
      toast.success(`Buscando anúncios novos: ${partes.join(' e ')} na fila.`, {
        description: 'A tela se atualiza sozinha quando a coleta terminar.',
      })
    } catch {
      setFase('parado')
      toast.error('Não consegui pedir a coleta. Recarreguei a tela com o que já estava no app.')
    }
  }

  const ocupado = fase !== 'parado'
  const ultima = saude?.last_collect_at
  const dica =
    fase === 'coletando'
      ? 'A coleta está andando. Clique para recarregar a tela com o que já chegou.'
      : `Busca anúncios novos e recarrega a tela.${ultima ? ` Última coleta: ${formatDateTime(ultima)}.` : ''}`

  // rótulo do mesmo tamanho nos dois estados: o topo não se mexe quando a coleta começa
  const rotulo = fase === 'coletando' ? 'Atualizando' : 'Atualizar'

  return (
    <Button
      variant="outline"
      size="sm"
      onClick={atualizar}
      disabled={fase === 'pedindo'}
      aria-busy={ocupado}
      aria-label={rotulo}
      title={dica}
      className={cn('shrink-0', className)}
    >
      <ArrowsClockwise weight="bold" className={cn(ocupado && 'animate-spin')} aria-hidden="true" />
      {/* Abaixo de 1280px fica só o ícone, para não tirar espaço da busca; o nome segue no `aria-label`. */}
      <span className="hidden xl:inline">{rotulo}</span>
    </Button>
  )
}
