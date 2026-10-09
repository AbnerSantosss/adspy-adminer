import { NavLink } from 'react-router-dom'
import {
  Clapperboard,
  Eye,
  FlaskConical,
  Flame,
  FolderOpen,
  Radio,
  Settings,
  Store,
  Sun,
  Wand2,
  type LucideIcon,
} from 'lucide-react'
import { cn } from '@/lib/utils'

interface Item {
  to: string
  label: string
  icon: LucideIcon
  end?: boolean
}

const PRINCIPAIS: Item[] = [
  { to: '/', label: 'Hoje', icon: Sun, end: true },
  { to: '/criativos', label: 'Criativos', icon: Clapperboard },
  { to: '/modelar', label: 'Para modelar', icon: Wand2 },
  { to: '/produtos', label: 'Quentes', icon: Flame },
  { to: '/lojas', label: 'Lojas vencedoras', icon: Store },
  { to: '/concorrentes', label: 'Concorrentes', icon: Eye },
  { to: '/colecoes', label: 'Coleções', icon: FolderOpen },
  { to: '/esteira', label: 'Esteira', icon: FlaskConical },
]

const SISTEMA: Item[] = [
  { to: '/coleta', label: 'Coleta', icon: Radio },
  { to: '/config', label: 'Configurações', icon: Settings },
]

function Link({ item }: { item: Item }) {
  return (
    <NavLink
      to={item.to}
      end={item.end}
      className={({ isActive }) =>
        cn(
          'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
          isActive
            ? 'bg-accent text-accent-foreground'
            : 'text-muted-foreground hover:bg-accent/60 hover:text-foreground',
        )
      }
    >
      <item.icon className="size-4 shrink-0" />
      {item.label}
    </NavLink>
  )
}

export function Sidebar() {
  return (
    <aside className="flex w-56 shrink-0 flex-col border-r bg-card/50">
      <div className="flex h-14 items-center gap-2 px-5">
        <div className="flex size-7 items-center justify-center rounded-md bg-primary text-sm font-bold text-primary-foreground">
          A
        </div>
        <span className="text-lg font-semibold tracking-tight">AdSpy</span>
      </div>
      <nav className="flex flex-1 flex-col gap-1 px-3 py-2" aria-label="Menu principal">
        {PRINCIPAIS.map((item) => (
          <Link key={item.to} item={item} />
        ))}
        <div role="separator" className="my-2 h-px bg-border" />
        {SISTEMA.map((item) => (
          <Link key={item.to} item={item} />
        ))}
      </nav>
    </aside>
  )
}
