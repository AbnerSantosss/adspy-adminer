import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { ArrowUpRight, Broadcast, Eye, Fire, FilmSlate, Flask, FolderOpen, GearSix, MagicWand, SquaresFour, Storefront, Target, type Icon } from '@phosphor-icons/react'
import { cn } from '@/lib/utils'

const grupos: { label: string; items: { to: string; label: string; icon: Icon; end?: boolean }[] }[] = [
  { label: 'Descobrir', items: [
    { to: '/', label: 'Visão geral', icon: SquaresFour, end: true },
    { to: '/criativos', label: 'Biblioteca de anúncios', icon: FilmSlate },
    { to: '/produtos', label: 'Produtos quentes', icon: Fire },
    { to: '/recomendados', label: 'Recomendados', icon: Target },
    { to: '/lojas', label: 'Lojas vencedoras', icon: Storefront },
  ] },
  { label: 'Analisar e criar', items: [
    { to: '/concorrentes', label: 'Concorrentes', icon: Eye },
    { to: '/modelar', label: 'Para modelar', icon: MagicWand },
    { to: '/colecoes', label: 'Coleções', icon: FolderOpen },
    { to: '/esteira', label: 'Esteira de testes', icon: Flask },
  ] },
  { label: 'Gerenciar', items: [
    { to: '/coleta', label: 'Central de coleta', icon: Broadcast },
    { to: '/config', label: 'Configurações', icon: GearSix },
  ] },
]

/** topo: bloco extra logo abaixo da marca (a gaveta do menu usa para o seletor de Mercado). */
export function Sidebar({ className, onNavigate, topo }: { className?: string; onNavigate?: () => void; topo?: ReactNode }) {
  return (
    <aside className={cn('app-sidebar flex w-[232px] shrink-0 flex-col', className)}>
      <NavLink to="/" onClick={onNavigate} className="brand-lockup" aria-label="AdSpy — início">
        <span className="brand-symbol"><img src="/images/icons/radar-emblem.svg" alt="" width="25" height="25" /></span>
        <span><strong>AdSpy<span className="text-primary">.</span></strong><small>Inteligência de anúncios</small></span>
      </NavLink>
      {topo}
      <nav className="sidebar-navigation" aria-label="Menu principal">
        {grupos.map((grupo) => <div className="nav-group" key={grupo.label}>
          <p className="nav-group-label">{grupo.label}</p>
          {grupo.items.map((item) => <NavLink key={item.to} to={item.to} end={item.end} onClick={onNavigate}
            className={({ isActive }) => cn('nav-item', isActive && 'is-active')}>
            <item.icon size={20} weight="duotone" aria-hidden="true" /><span>{item.label}</span>
          </NavLink>)}
        </div>)}
      </nav>
      <div className="sidebar-footer">
        <NavLink to="/modelar" onClick={onNavigate} className="sidebar-tip">
          <MagicWand size={19} weight="duotone" aria-hidden="true" /><strong>Sua próxima ideia</strong><ArrowUpRight size={16} weight="duotone" aria-hidden="true" />
          <span>Encontre um criativo e transforme em um novo roteiro.</span>
        </NavLink>
        <div className="workspace-profile"><span className="profile-avatar">AB</span><span><strong>Abner</strong><small>Workspace pessoal</small></span><span className="local-dot" title="Aplicativo local" /></div>
      </div>
    </aside>
  )
}
