import { Link } from 'react-router-dom'
import { useHealth } from '@/hooks/useHealth'
import { formatDateTime, formatRelative } from '@/lib/format'
import { interpretarSaude, type CorSaude } from '@/lib/health'
import { LivePing, SwapText } from '@/lib/motion'

const BOLINHA: Record<CorSaude, string> = {
  verde: 'bg-success',
  amarelo: 'bg-aviso',
  vermelho: 'bg-perigo',
  cinza: 'bg-muted-foreground',
}

export function HealthIndicator() {
  const { data, isError } = useHealth()
  const { cor, texto } = interpretarSaude(data, isError)
  // Ponto "ao vivo" só com tarefa na fila ou rodando (movimento-hyperframes: nada de loop decorativo).
  const trabalhando = [...Object.values(data?.pending_jobs ?? {}), ...Object.values(data?.running_jobs ?? {})].some(
    (n) => n > 0,
  )
  // Quando o texto do estado não traz a hora (ex.: "coleta com avisos"), a última coleta vai ao lado.
  const ultima = data?.last_collect_at
  const quando = ultima && !texto.includes('última') ? formatRelative(ultima) : null

  return (
    <Link
      to="/coleta"
      title={ultima ? `Última coleta: ${formatDateTime(ultima)}. Ver a situação da coleta` : 'Ver a situação da coleta'}
      className="flex items-center gap-2 rounded-md px-3 py-1.5 text-sm transition-colors hover:bg-accent"
    >
      <LivePing active={trabalhando} colorClassName={BOLINHA[cor]} className="size-2.5" />
      <SwapText value={texto} />
      {quando ? <span className="hidden text-muted-foreground 2xl:inline">· última {quando}</span> : null}
    </Link>
  )
}
