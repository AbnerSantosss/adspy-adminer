import { Link } from 'react-router-dom'
import { useHealth } from '@/hooks/useHealth'
import { interpretarSaude, type CorSaude } from '@/lib/health'
import { cn } from '@/lib/utils'

const BOLINHA: Record<CorSaude, string> = {
  verde: 'bg-emerald-500',
  amarelo: 'bg-amber-400',
  vermelho: 'bg-red-500',
  cinza: 'bg-zinc-500',
}

export function HealthIndicator() {
  const { data, isError } = useHealth()
  const { cor, texto } = interpretarSaude(data, isError)

  return (
    <Link
      to="/coleta"
      title="Ver a situação da coleta"
      className="flex items-center gap-2 rounded-md px-3 py-1.5 text-sm transition-colors hover:bg-accent"
    >
      <span className={cn('size-2.5 rounded-full', BOLINHA[cor])} aria-hidden="true" />
      <span>{texto}</span>
    </Link>
  )
}
