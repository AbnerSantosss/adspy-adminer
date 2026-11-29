import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { ArrowRight, BookOpenText, Broadcast, Fire, Flask, FolderSimple, GearSix, Lightning, MagicWand, ShieldCheck, SquaresFour, Stack, Storefront, Target, UsersThree, type Icon } from '@phosphor-icons/react'
import { useHealth } from '@/hooks/useHealth'
import { formatDateTime } from '@/lib/format'
import { cn } from '@/lib/utils'

const grupos: { label: string; items: { to: string; label: string; icon: Icon; end?: boolean }[] }[] = [
  { label: 'Descobrir', items: [
    { to: '/', label: 'Visão geral', icon: SquaresFour, end: true },
    { to: '/criativos', label: 'Biblioteca de anúncios', icon: Stack },
    { to: '/produtos', label: 'Produtos quentes', icon: Fire },
    { to: '/recomendados', label: 'Recomendados', icon: Target },
    { to: '/sensiveis', label: 'Nichos sensíveis', icon: ShieldCheck },
    { to: '/digitais', label: 'Produtos digitais', icon: BookOpenText },
    { to: '/lojas', label: 'Lojas vencedoras', icon: Storefront },
  ] },
  { label: 'Analisar e criar', items: [
    { to: '/concorrentes', label: 'Concorrentes', icon: UsersThree },
    { to: '/modelar', label: 'Para modelar', icon: MagicWand },
    { to: '/colecoes', label: 'Coleções', icon: FolderSimple },
    { to: '/esteira', label: 'Esteira de testes', icon: Flask },
  ] },
  { label: 'Gerenciar', items: [
    { to: '/coleta', label: 'Central de coleta', icon: Broadcast },
    { to: '/config', label: 'Configurações', icon: GearSix },
  ] },
]

/** Versão do programa (vem do servidor) e quando a interface em uso foi compilada. */
function VersaoDoApp() {
  const { data } = useHealth()
  const versao = data?.version ? `Versão ${data.version}` : 'Versão'
  return (
    <p className="mt-3 text-2xs tabular-nums text-muted-foreground" title="Versão do programa e data em que esta interface foi compilada">
      {versao} · interface de {formatDateTime(__COMPILADO_EM__)}
    </p>
  )
}

/** topo: bloco extra logo abaixo da marca (a gaveta do menu usa para o seletor de Mercado). */
export function Sidebar({ className, onNavigate, topo }: { className?: string; onNavigate?: () => void; topo?: ReactNode }) {
  return (
    <aside className={cn('app-sidebar flex w-[232px] shrink-0 flex-col', className)}>
      <NavLink to="/" onClick={onNavigate} className="brand-lockup" aria-label="Minerus Ads — início">
        <span className="brand-symbol"><img src="/images/brand/minerus-logo.svg" alt="" width="46" height="36" /></span>
        <span><strong>Minerus <span>Ads</span></strong><small>Descubra os anúncios que estão escalando.</small></span>
      </NavLink>
      {topo}
      <nav className="sidebar-navigation" aria-label="Menu principal">
        {grupos.map((grupo) => <div className="nav-group" key={grupo.label}>
          <p className="nav-group-label">{grupo.label}</p>
          {grupo.items.map((item) => <NavLink key={item.to} to={item.to} end={item.end} onClick={onNavigate}
            className={({ isActive }) => cn('nav-item', isActive && 'is-active')}>
            {({ isActive }) => <><item.icon size={22} weight={isActive ? 'bold' : 'regular'} aria-hidden="true" /><span>{item.label}</span></>}
          </NavLink>)}
        </div>)}
      </nav>
      <div className="sidebar-footer">
        <NavLink to="/modelar" onClick={onNavigate} className="sidebar-tip">
          <Lightning size={20} weight="fill" aria-hidden="true" /><strong>Sua próxima ideia</strong><ArrowRight size={18} weight="bold" aria-hidden="true" />
          <span>Encontre um criativo e transforme em um novo roteiro.</span>
        </NavLink>
        <div className="workspace-profile"><span className="profile-avatar">AB</span><span><strong>Abner</strong><small>Workspace pessoal</small></span><span className="local-dot" title="Aplicativo local" /></div>
        <VersaoDoApp />
      </div>
    </aside>
  )
}
