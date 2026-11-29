import { useEffect, useRef } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { Fire, MagicWand, SquaresFour, Stack } from '@phosphor-icons/react'
import { AdvertiserSheetProvider } from '@/components/creative/AdvertiserSheet'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'
import { RouteTransition } from '@/lib/motion'

function emCampoDeTexto(alvo: EventTarget | null): boolean {
  if (!(alvo instanceof HTMLElement)) return false
  const tag = alvo.tagName
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || alvo.isContentEditable
}

export function AppLayout() {
  const { pathname } = useLocation()
  const mainRef = useRef<HTMLElement>(null)
  useEffect(() => { mainRef.current?.scrollTo({ top: 0, left: 0 }) }, [pathname])
  // Tecla "/" foca a busca da grade (se existir na tela) ou a busca global.
  useEffect(() => {
    function aoTeclar(e: KeyboardEvent) {
      if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return
      if (emCampoDeTexto(e.target)) return
      const campo =
        document.querySelector<HTMLInputElement>('[data-busca-grade]') ??
        document.querySelector<HTMLInputElement>('[data-busca-global]')
      if (campo) {
        e.preventDefault()
        campo.focus()
        campo.select()
      }
    }
    window.addEventListener('keydown', aoTeclar)
    return () => window.removeEventListener('keydown', aoTeclar)
  }, [])

  return (
    <AdvertiserSheetProvider>
    <div className="app-shell flex overflow-hidden">
      <a href="#main-content" className="skip-link">Ir para o conteúdo</a>
      <Sidebar className="hidden lg:flex" />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar />
        <main ref={mainRef} id="main-content" tabIndex={-1} className="app-main min-w-0 flex-1 overflow-y-auto">
          {/* Chave = rota (nunca a busca): trocar filtro ou página não reanima a tela inteira. */}
          <RouteTransition key={pathname}><Outlet /></RouteTransition>
        </main>
        <nav className="mobile-navigation lg:hidden" aria-label="Atalhos principais">
          {[{ to: '/', label: 'Início', icon: SquaresFour }, { to: '/criativos', label: 'Anúncios', icon: Stack }, { to: '/produtos', label: 'Quentes', icon: Fire }, { to: '/modelar', label: 'Modelar', icon: MagicWand }].map((item) => <NavLink key={item.to} to={item.to} end={item.to === '/'} className={({ isActive }) => isActive ? 'is-active' : ''}>{({ isActive }) => <><item.icon size={21} weight={isActive ? 'bold' : 'regular'} aria-hidden="true" /><span>{item.label}</span></>}</NavLink>)}
        </nav>
      </div>
    </div>
    </AdvertiserSheetProvider>
  )
}
