import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Moon, Search, Sun } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { HealthIndicator } from './HealthIndicator'
import { MarketSelect } from './MarketSelect'
import { useTheme } from '@/hooks/useTheme'

export function Topbar() {
  const navigate = useNavigate()
  const [busca, setBusca] = useState('')
  const { tema, alternar } = useTheme()

  function enviar(e: FormEvent) {
    e.preventDefault()
    const q = busca.trim()
    navigate(q ? `/criativos?q=${encodeURIComponent(q)}` : '/criativos')
  }

  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b bg-background px-6">
      <form onSubmit={enviar} role="search" className="relative w-full max-w-md">
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          data-busca-global
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
          placeholder="Buscar anúncios, produtos e páginas…  ( / )"
          aria-label="Busca global"
          className="pl-9"
        />
      </form>
      <div className="ml-auto flex items-center gap-2">
        <MarketSelect sincronizarUrl />
        <HealthIndicator />
        <Button
          variant="ghost"
          size="icon"
          onClick={alternar}
          aria-label={tema === 'escuro' ? 'Mudar para o tema claro' : 'Mudar para o tema escuro'}
          title={tema === 'escuro' ? 'Tema claro' : 'Tema escuro'}
        >
          {tema === 'escuro' ? <Sun /> : <Moon />}
        </Button>
      </div>
    </header>
  )
}
