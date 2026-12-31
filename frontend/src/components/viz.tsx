import type { ReactNode } from 'react'

export function Ring({ pct, label, caption, color = '#0f9a8e', size = 120 }: { pct: number; label: ReactNode; caption: string; color?: string; size?: number }) {
  const r = 52
  const c = 2 * Math.PI * r
  const v = Math.max(0, Math.min(100, pct))
  return (
    <figure className="flex flex-col items-center gap-2">
      <div className="relative" style={{ width: size, height: size }}>
        <svg viewBox="0 0 120 120" className="-rotate-90" role="img" aria-label={`${caption}: ${Math.round(v)} percent`}>
          <circle cx="60" cy="60" r={r} fill="none" stroke="#e2e8f0" strokeWidth="10" />
          <circle cx="60" cy="60" r={r} fill="none" stroke={color} strokeWidth="10" strokeLinecap="round"
            strokeDasharray={c} strokeDashoffset={c * (1 - v / 100)} style={{ transition: 'stroke-dashoffset .8s ease' }} />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center text-xl font-semibold text-slate-900">{label}</div>
      </div>
      <figcaption className="text-xs text-slate-500">{caption}</figcaption>
    </figure>
  )
}
