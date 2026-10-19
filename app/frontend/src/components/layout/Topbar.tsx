import { useState, type FormEvent } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { CaretRight, List, MagnifyingGlass, MoonStars, Sun } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { Sidebar } from './Sidebar'
import { HealthIndicator } from './HealthIndicator'
import { MarketSelect } from './MarketSelect'
import { useTheme } from '@/hooks/useTheme'

const titles: Record<string, string> = { criativos: 'Biblioteca de anúncios', produtos: 'Produtos quentes', recomendados: 'Recomendados', lojas: 'Lojas vencedoras', concorrentes: 'Concorrentes', paginas: 'Página do anunciante', modelar: 'Para modelar', colecoes: 'Coleções', esteira: 'Esteira de testes', coleta: 'Central de coleta', config: 'Configurações' }

export function Topbar() {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [busca, setBusca] = useState('')
  const [menuAberto, setMenuAberto] = useState(false)
  const { tema, alternar } = useTheme()
  function enviar(e: FormEvent) {
    e.preventDefault()
    const q = busca.trim()
    navigate(q ? `/criativos?q=${encodeURIComponent(q)}` : '/criativos')
  }
  return (
    <header className="app-topbar">
      <Sheet open={menuAberto} onOpenChange={setMenuAberto}>
        <SheetTrigger asChild><Button variant="ghost" size="icon" className="shrink-0 lg:hidden" aria-label="Abrir o menu"><List size={21} weight="duotone" /></Button></SheetTrigger>
        <SheetContent side="left" className="w-[min(290px,90vw)] p-0" aria-describedby={undefined}>
          <SheetTitle className="sr-only">Menu principal</SheetTitle>
          <Sidebar className="h-full w-full border-r-0" onNavigate={() => setMenuAberto(false)} topo={<div className="sidebar-market sm:hidden"><span>Mercado</span><MarketSelect /></div>} />
        </SheetContent>
      </Sheet>
      <div className="topbar-breadcrumb"><span>Workspace</span><CaretRight size={14} weight="bold" aria-hidden="true" /><strong>{titles[pathname.split('/')[1]] ?? 'Visão geral'}</strong></div>
      <form onSubmit={enviar} role="search" className="topbar-search">
        <MagnifyingGlass className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
        <Input data-busca-global value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Buscar anúncios…" aria-label="Busca global" className="pl-9 pr-8" />
        <kbd className="search-shortcut" aria-hidden="true">/</kbd>
      </form>
      <div className="topbar-market"><MarketSelect sincronizarUrl /></div>
      <div className="topbar-health"><HealthIndicator /></div>
      <Button variant="ghost" size="icon" className="shrink-0" onClick={alternar} aria-label={tema === 'escuro' ? 'Mudar para o tema claro' : 'Mudar para o tema escuro'} title="Alternar tema">{tema === 'escuro' ? <Sun weight="duotone" /> : <MoonStars weight="duotone" />}</Button>
    </header>
  )
}
