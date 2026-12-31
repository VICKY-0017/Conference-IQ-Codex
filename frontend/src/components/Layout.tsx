import { useEffect, useState, type ReactNode } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { EngineChip } from './EngineActivity'
import Icon, { type IconName } from './Icon'

export const NAV: { to: string; label: string; icon: IconName; group: string; blurb: string }[] = [
  { to: '/', label: 'Dashboard', icon: 'dashboard', group: 'Overview', blurb: 'Live status of your conference schedule' },
  { to: '/sessions', label: 'Sessions', icon: 'sessions', group: 'Manage', blurb: 'Talks, workshops and their dependencies' },
  { to: '/speakers', label: 'Speakers', icon: 'speakers', group: 'Manage', blurb: 'Availability, limits and assignments' },
  { to: '/rooms', label: 'Rooms', icon: 'rooms', group: 'Manage', blurb: 'Capacity, equipment and utilisation' },
  { to: '/builder', label: 'Schedule Builder', icon: 'builder', group: 'Schedule', blurb: 'Generate and compare schedules' },
  { to: '/timetable', label: 'Timetable', icon: 'timetable', group: 'Schedule', blurb: 'Every room and time slot at a glance' },
  { to: '/validation', label: 'Validation', icon: 'validation', group: 'Assure', blurb: 'Independent check of every hard rule' },
  { to: '/analytics', label: 'Analytics', icon: 'analytics', group: 'Assure', blurb: 'Utilisation, preferences and algorithm performance' },
]

function NavItems({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav className="flex flex-col gap-1" aria-label="Main">
      {NAV.map((n, i) => (
        <div key={n.to}>
          {NAV[i - 1]?.group !== n.group && <div className="px-3 pb-1 pt-4 text-[10px] font-semibold uppercase tracking-widest text-slate-500" aria-hidden>{n.group}</div>}
          <NavLink to={n.to} end={n.to === '/'} onClick={onNavigate}
            className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${isActive
              ? 'bg-white/10 text-white shadow-[inset_3px_0_0_var(--color-indigo-400)]'
              : 'text-slate-300 hover:translate-x-0.5 hover:bg-white/5 hover:text-white'}`}>
            <Icon name={n.icon} className="h-[18px] w-[18px]" />
            {n.label}
          </NavLink>
        </div>
      ))}
    </nav>
  )
}

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <>
      <div className="mb-2 flex items-center gap-3 px-2">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-300 to-indigo-600 text-sm font-bold text-navy-950">IQ</div>
        <div>
          <div className="text-base font-semibold text-white">ConferenceIQ</div>
          <div className="text-xs text-slate-400">Intelligent scheduling</div>
        </div>
      </div>
      <NavItems onNavigate={onNavigate} />
    </>
  )
}

export default function Layout({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false)
  const loc = useLocation()
  const current = NAV.find((n) => (n.to === '/' ? loc.pathname === '/' : loc.pathname.startsWith(n.to)))

  useEffect(() => { document.title = current ? `${current.label} · ConferenceIQ` : 'ConferenceIQ' }, [current])
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  return (
    <div className="flex min-h-full">
      <a href="#main" className="skip-link">Skip to content</a>
      <aside className="no-print sticky top-0 hidden h-screen w-64 shrink-0 overflow-y-auto bg-gradient-to-b from-navy-900 to-navy-950 p-4 lg:block">
        <Sidebar />
      </aside>

      {open && (
        <div className="no-print fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <div className="absolute inset-0 bg-navy-950/60" onClick={() => setOpen(false)} />
          <aside className="absolute left-0 top-0 h-full w-64 animate-pop overflow-y-auto bg-navy-900 p-4 shadow-xl">
            <Sidebar onNavigate={() => setOpen(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print sticky top-0 z-30 flex items-center gap-3 border-b border-slate-200 bg-white/85 px-4 py-3 backdrop-blur lg:px-8">
          <button className="rounded-lg border border-slate-200 p-1.5 text-slate-600 lg:hidden" aria-label="Open navigation" aria-expanded={open} onClick={() => setOpen(true)}>
            <Icon name="menu" />
          </button>
          <div className="min-w-0">
            <h1 className="truncate text-lg font-semibold text-slate-900">{current?.label ?? 'ConferenceIQ'}</h1>
            {current && <p className="hidden truncate text-xs text-slate-500 sm:block">{current.blurb}</p>}
          </div>
          <div className="ml-auto"><EngineChip /></div>
        </header>
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-[1500px] flex-1 p-4 outline-none lg:p-8">
          <div key={loc.pathname} className="animate-rise">{children}</div>
        </main>
      </div>
    </div>
  )
}
