import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { Activity, BrainCircuit, FileText, LayoutDashboard, LogOut, Menu, Scale, ShieldCheck, X } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/documentos', label: 'Documentos', icon: FileText },
  { to: '/clasificacion', label: 'Clasificación', icon: BrainCircuit },
  { to: '/actividad', label: 'Actividad', icon: Activity },
]

function navClass({ isActive }: { isActive: boolean }): string {
  return `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
    isActive ? 'bg-blue-600 text-white' : 'text-slate-300 hover:bg-white/10 hover:text-white'
  }`
}

export default function Layout() {
  const { user, logout } = useAuth()
  const [menuOpen, setMenuOpen] = useState(false)
  const close = () => setMenuOpen(false)

  return (
    <div className="flex min-h-screen bg-slate-100">
      {menuOpen && <div className="fixed inset-0 z-30 bg-black/50 lg:hidden" onClick={close} />}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-60 shrink-0 flex-col bg-[#0b1c3f] text-white transition-transform duration-200 lg:static lg:translate-x-0 ${
          menuOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-5">
          <div className="flex items-center gap-2.5">
            <div className="rounded-lg bg-blue-600 p-1.5">
              <Scale className="h-5 w-5" />
            </div>
            <div className="leading-tight">
              <div className="text-lg font-bold">LexFlow AI</div>
              <div className="text-xs text-slate-400">Gestión documental</div>
            </div>
          </div>
          <button onClick={close} className="text-slate-300 hover:text-white lg:hidden" aria-label="Cerrar menú">
            <X className="h-5 w-5" />
          </button>
        </div>
        <nav className="flex flex-1 flex-col gap-1 p-3" aria-label="Navegación principal">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} className={navClass} onClick={close}>
              <Icon className="h-5 w-5" />
              {label}
            </NavLink>
          ))}
        </nav>
        <p className="px-5 py-4 text-xs text-slate-500">v0.1 · Prototipo de portafolio</p>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="border-b border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between px-4 py-3">
            <div className="flex items-center gap-3 lg:hidden">
              <button onClick={() => setMenuOpen(true)} aria-label="Abrir menú">
                <Menu className="h-6 w-6 text-slate-700" />
              </button>
              <span className="font-bold text-slate-800">LexFlow AI</span>
            </div>
            <div className="hidden text-sm font-semibold text-slate-700 lg:block">
              Sistema inteligente de gestión documental
            </div>
            <div className="flex items-center gap-3">
              <div className="hidden text-right sm:block">
                <div className="text-sm font-semibold text-slate-800">{user?.name}</div>
                <div className="flex items-center justify-end gap-1 text-xs text-slate-500">
                  {user?.role === 'admin' && <ShieldCheck className="h-3.5 w-3.5 text-blue-600" />}
                  {user?.role === 'admin' ? 'Administrador' : 'Usuario'}
                </div>
              </div>
              <button onClick={logout} className="btn-secondary px-3" title="Cerrar sesión">
                <LogOut className="h-4 w-4" />
                <span className="hidden sm:inline">Salir</span>
              </button>
            </div>
          </div>
        </header>
        <main className="min-w-0 flex-1">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
