import React, { useEffect, useRef, type ButtonHTMLAttributes, type ReactNode } from 'react'
import type { ApiRequestError } from '../api/client'
import type { RunStatus, TimeSlot } from '../types'

export function Card({ title, actions, children, className = '' }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-2xl border border-slate-200/80 bg-white shadow-[0_1px_2px_rgba(11,24,48,.05),0_8px_24px_-16px_rgba(11,24,48,.18)] ${className}`}>
      {(title || actions) && (
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-3">
          {title && <h2 className="text-sm font-semibold text-slate-800">{title}</h2>}
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className="p-5">{children}</div>
    </section>
  )
}

type Variant = 'primary' | 'secondary' | 'danger' | 'ghost'
export function Button({ variant = 'primary', loading = false, className = '', children, disabled, ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; loading?: boolean }) {
  const styles: Record<Variant, string> = {
    primary: 'bg-indigo-600 text-white hover:bg-indigo-700 disabled:bg-indigo-300',
    secondary: 'border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 disabled:text-slate-400',
    danger: 'bg-rose-600 text-white hover:bg-rose-700 disabled:bg-rose-300',
    ghost: 'shadow-none text-slate-600 hover:bg-slate-100 disabled:text-slate-300',
  }
  return (
    <button
      type="button"
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium shadow-xs transition active:scale-[.98] disabled:cursor-not-allowed disabled:active:scale-100 ${styles[variant]} ${className}`}
      disabled={disabled || loading}
      {...rest}
    >
      {loading && <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" aria-hidden />}
      {children}
    </button>
  )
}

export function Badge({ children, tone = 'slate' }: { children: ReactNode; tone?: 'slate' | 'green' | 'amber' | 'red' | 'indigo' | 'sky' }) {
  const tones = {
    slate: 'bg-slate-100 text-slate-700', green: 'bg-emerald-100 text-emerald-800', amber: 'bg-amber-100 text-amber-800',
    red: 'bg-rose-100 text-rose-800', indigo: 'bg-indigo-100 text-indigo-800', sky: 'bg-sky-100 text-sky-800',
  }
  return <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>{children}</span>
}

const STATUS_INFO: Record<RunStatus, { tone: 'green' | 'sky' | 'amber' | 'red'; label: string; help: string }> = {
  optimal: { tone: 'green', label: 'optimal', help: 'Complete schedule; search was exhaustive, so no strictly better schedule exists under the scoring function.' },
  feasible: { tone: 'sky', label: 'feasible', help: 'Complete schedule found. Optimality is not claimed (greedy, or search stopped at a limit).' },
  limit_reached: { tone: 'amber', label: 'limit reached', help: 'The time/node limit stopped the search before any complete schedule was found.' },
  infeasible: { tone: 'red', label: 'infeasible', help: 'Proven impossible: no schedule can place every session.' },
  partial: { tone: 'amber', label: 'partial', help: 'Greedy could not place every session. This does not prove the instance is impossible.' },
}

export function StatusBadge({ status }: { status: RunStatus | string }) {
  const info = STATUS_INFO[status as RunStatus]
  if (!info) return <Badge>{status}</Badge>
  return <span title={info.help}><Badge tone={info.tone}>{info.label}</Badge></span>
}
export const statusHelp = (s: RunStatus) => STATUS_INFO[s]?.help ?? ''

export function Spinner({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 py-10 text-sm text-slate-500" role="status">
      <span className="h-5 w-5 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" aria-hidden />
      {label}
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: ApiRequestError | Error; onRetry?: () => void }) {
  return (
    <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-sm text-rose-800">
      <div className="font-semibold">Something went wrong</div>
      <div className="mt-1">{error.message}</div>
      {onRetry && <Button variant="secondary" className="mt-3" onClick={onRetry}>Retry</Button>}
    </div>
  )
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
      <div className="text-base font-semibold text-slate-700">{title}</div>
      {children && <div className="mt-1 max-w-md text-sm text-slate-500">{children}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function StatCard({ label, value, hint, tone = 'indigo' }: { label: string; value: ReactNode; hint?: ReactNode; tone?: 'indigo' | 'green' | 'amber' | 'red' | 'slate' }) {
  const bar = { indigo: 'bg-indigo-500', green: 'bg-emerald-500', amber: 'bg-amber-500', red: 'bg-rose-500', slate: 'bg-slate-400' }[tone]
  return (
    <div className="relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
      <div className={`absolute inset-x-0 top-0 h-1 ${bar}`} />
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-2 text-2xl font-semibold text-slate-900">{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </div>
  )
}

export function Modal({ open, title, onClose, children, footer, wide = false }: { open: boolean; title: string; onClose: () => void; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  const panel = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const before = document.activeElement as HTMLElement | null
    panel.current?.focus()
    return () => before?.focus()
  }, [open])
  const trap = (e: React.KeyboardEvent) => {
    if (e.key !== 'Tab' || !panel.current) return
    const f = panel.current.querySelectorAll<HTMLElement>('button:not([disabled]),input,select,textarea,a[href]')
    if (!f.length) return
    const edge = e.shiftKey ? f[0] : f[f.length - 1]
    if (document.activeElement === edge || document.activeElement === panel.current) { e.preventDefault(); (e.shiftKey ? f[f.length - 1] : f[0]).focus() }
  }
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-navy-950/50 p-0 backdrop-blur-sm sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div ref={panel} tabIndex={-1} onKeyDown={trap} className={`flex max-h-[92vh] w-full animate-pop flex-col rounded-t-2xl bg-white shadow-xl sm:rounded-2xl ${wide ? 'sm:max-w-3xl' : 'sm:max-w-lg'}`}>
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
          <h3 className="font-semibold text-slate-900">{title}</h3>
          <button className="rounded p-1 text-slate-400 hover:text-slate-700" onClick={onClose} aria-label="Close">✕</button>
        </div>
        <div className="overflow-y-auto px-5 py-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-slate-100 px-5 py-3">{footer}</div>}
      </div>
    </div>
  )
}

export function ConfirmDialog({ open, title, message, confirmLabel = 'Delete', busy, onConfirm, onCancel }:
  { open: boolean; title: string; message: ReactNode; confirmLabel?: string; busy?: boolean; onConfirm: () => void; onCancel: () => void }) {
  return (
    <Modal open={open} title={title} onClose={onCancel}
      footer={<><Button variant="secondary" onClick={onCancel}>Cancel</Button><Button variant="danger" loading={busy} onClick={onConfirm}>{confirmLabel}</Button></>}>
      <p className="text-sm text-slate-600">{message}</p>
    </Modal>
  )
}

export function Field({ label, error, hint, children, htmlFor }: { label: string; error?: string; hint?: string; children: ReactNode; htmlFor?: string }) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={htmlFor} className="text-xs font-medium text-slate-600">{label}</label>
      {children}
      {error ? <span className="text-xs text-rose-600" role="alert">{error}</span> : hint ? <span className="text-xs text-slate-400">{hint}</span> : null}
    </div>
  )
}

export const inputCls = (err?: string) =>
  `w-full rounded-lg border px-3 py-2 text-sm outline-none transition focus:ring-2 ${err ? 'border-rose-400 focus:ring-rose-200' : 'border-slate-300 focus:border-indigo-500 focus:ring-indigo-100'}`

/** Toggle chips for picking time slots (grouped by day). */
export function SlotPicker({ slots, value, onChange, label }: { slots: TimeSlot[]; value: number[]; onChange: (ids: number[]) => void; label: string }) {
  const days = [...new Set(slots.map((s) => s.date))]
  const toggle = (id: number) => onChange(value.includes(id) ? value.filter((x) => x !== id) : [...value, id].sort((a, b) => a - b))
  return (
    <div className="flex flex-col gap-2" role="group" aria-label={label}>
      {days.map((d) => (
        <div key={d} className="flex flex-wrap items-center gap-1.5">
          <span className="w-24 text-xs text-slate-500">{d}</span>
          {slots.filter((s) => s.date === d).map((s) => {
            const on = value.includes(s.id)
            return (
              <button type="button" key={s.id} aria-pressed={on} onClick={() => toggle(s.id)}
                className={`rounded-md border px-2 py-1 text-xs transition ${on ? 'border-indigo-500 bg-indigo-50 text-indigo-700' : 'border-slate-300 text-slate-600 hover:bg-slate-50'}`}>
                {s.start_time}–{s.end_time}
              </button>
            )
          })}
        </div>
      ))}
      {slots.length > 0 && (
        <div className="flex gap-2 text-xs">
          <button type="button" className="text-indigo-600 hover:underline" onClick={() => onChange(slots.map((s) => s.id))}>All</button>
          <button type="button" className="text-slate-500 hover:underline" onClick={() => onChange([])}>None</button>
        </div>
      )}
      {slots.length === 0 && <span className="text-xs text-slate-400">No time slots defined.</span>}
    </div>
  )
}

export function PageIntro({ children, actions }: { children: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <p className="max-w-3xl text-sm text-slate-500">{children}</p>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}

export function ProgressBar({ pct, tone = 'indigo' }: { pct: number; tone?: 'indigo' | 'green' | 'amber' }) {
  const c = { indigo: 'bg-indigo-500', green: 'bg-emerald-500', amber: 'bg-amber-500' }[tone]
  return (
    <div className="h-2 w-full rounded-full bg-slate-100" role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
      <div className={`h-2 rounded-full ${c}`} style={{ width: `${Math.max(0, Math.min(100, pct))}%` }} />
    </div>
  )
}
