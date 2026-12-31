import { useState } from 'react'
import { Link } from 'react-router-dom'
import { toApiError } from '../api/client'
import { Api } from '../api/endpoints'
import { useToast } from '../components/Toast'
import { Badge, Button, Card, EmptyState, ErrorState, inputCls, Modal, Spinner, StatCard, StatusBadge } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import type { Room, SessionRow, Speaker, TimeSlot, ValidationIssue } from '../types'
import { buildGrid, conflictsBySession, groupSlotsByDay } from './timetableModel'

/** One accent per room row, so a room can be followed across both days. */
const ACCENTS = ['#0f766e', '#2563eb', '#7c3aed', '#c2410c', '#be185d', '#4d7c0f']

export function useTimetableData() {
  return useAsync(() => Promise.all([Api.current(), Api.sessions(), Api.rooms(), Api.timeslots(), Api.speakers()]))
}

const dayName = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'short' })

export function TimetableGrid({ rooms, slots, sessions, speakers, assignments, issues, onSelect, compact = false, dim }: {
  rooms: Room[]; slots: TimeSlot[]; sessions: SessionRow[]; speakers: Speaker[]
  assignments: { session_id: number; room_id: number; slot_id: number }[]; issues: ValidationIssue[]
  onSelect?: (s: SessionRow) => void; compact?: boolean; dim?: (s: SessionRow) => boolean
}) {
  const grid = buildGrid(rooms, slots, sessions, assignments)
  const days = groupSlotsByDay(slots)
  const conflicts = conflictsBySession(issues)
  const spName = new Map(speakers.map((s) => [s.id, s.name]))
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200">
      <table className="min-w-full border-separate border-spacing-0 text-xs" aria-label="Timetable">
        <thead>
          <tr>
            <th rowSpan={2} className="sticky left-0 z-10 bg-navy-900 px-4 py-2 text-left text-white">Room</th>
            {days.map((d) => <th key={d.date} colSpan={d.slots.length} className="border-l border-white/15 bg-navy-900 px-3 py-2 text-center text-sm font-semibold text-white">{dayName(d.date)}</th>)}
          </tr>
          <tr>
            {days.flatMap((d) => d.slots.map((t) => <th key={t.id} className={`${compact ? '' : 'min-w-36'} border-l border-white/10 bg-navy-800 px-3 py-1.5 font-medium tabular-nums text-slate-200`}>{t.start_time}–{t.end_time}</th>))}
          </tr>
        </thead>
        <tbody>
          {rooms.map((r, row) => {
            const accent = ACCENTS[row % ACCENTS.length]
            return (
              <tr key={r.id} className="group">
                <th scope="row" className="sticky left-0 z-10 border-b border-r border-slate-200 bg-white px-4 py-3 text-left align-top group-last:border-b-0" style={{ boxShadow: `inset 4px 0 0 ${accent}` }}>
                  <div className="text-[13px] font-semibold text-slate-900">{r.name}</div>
                  <div className="mt-0.5 text-[11px] font-normal text-slate-500">{r.capacity} seats</div>
                </th>
                {days.flatMap((d) => d.slots.map((t) => {
                  const cell = grid.get(r.id, t.id)
                  const unavailable = !r.availability_slot_ids.includes(t.id)
                  return (
                    <td key={t.id} data-testid={`cell-${r.id}-${t.id}`} className={`h-px border-b border-r border-slate-100 p-1.5 align-top group-last:border-b-0 ${unavailable ? 'bg-[repeating-linear-gradient(45deg,transparent,transparent_6px,#f1f5f9_6px,#f1f5f9_12px)]' : 'bg-slate-50/60'}`}>
                      <div className="flex h-full flex-col gap-1">
                        {cell.sessions.map((s) => {
                          const iss = conflicts.get(s.id)
                          const fill = Math.round((100 * s.estimated_attendance) / r.capacity)
                          return (
                            <button key={s.id} type="button" onClick={() => onSelect?.(s)} data-conflict={iss ? 'true' : 'false'}
                              title={iss ? iss.map((i) => i.message).join('\n') : `${s.title} · ${spName.get(s.speaker_id) ?? ''}`}
                              className={`flex h-full w-full flex-col rounded-xl border text-left shadow-sm transition duration-200 hover:-translate-y-0.5 hover:shadow-lg ${compact ? 'p-1.5' : 'p-2'} ${dim?.(s) ? 'opacity-20 grayscale' : ''} ${iss ? 'border-rose-400 bg-rose-50' : 'border-slate-200 bg-white'}`}
                              style={iss ? undefined : { borderTop: `3px solid ${accent}` }}>
                              <span className={`${compact ? '' : 'text-xs'} font-semibold leading-snug text-slate-900`}>{s.title}</span>
                              <span className="mt-1 text-[11px] text-slate-500">{spName.get(s.speaker_id)}</span>
                              {compact ? <span className="text-[10px] text-slate-500">{s.estimated_attendance} att.</span> : (
                                <span className="mt-auto flex flex-col gap-1 pt-2">
                                  <span className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100" aria-hidden>
                                    <span className="block h-full rounded-full" style={{ width: `${Math.min(100, fill)}%`, background: iss ? '#e11d48' : accent }} />
                                  </span>
                                  <span className="text-[10px] tabular-nums text-slate-500">{s.estimated_attendance}/{r.capacity} · {s.duration_minutes}m</span>
                                </span>
                              )}
                              {iss && <span className="mt-1 text-[10px] font-medium text-rose-700">⚠ {[...new Set(iss.map((i) => i.code.replace('VAL_', '')))].join(', ')}</span>}
                            </button>
                          )
                        })}
                        {cell.sessions.length === 0 && <span className="px-1 text-slate-400">{unavailable ? 'unavailable' : '—'}</span>}
                      </div>
                    </td>
                  )
                }))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export default function Timetable() {
  const toast = useToast()
  const { data, error, loading, reload } = useTimetableData()
  const [selected, setSelected] = useState<SessionRow | null>(null)
  const [exporting, setExporting] = useState('')
  const [query, setQuery] = useState('')
  const [speakerFilter, setSpeakerFilter] = useState('')
  const [roomFilter, setRoomFilter] = useState('')
  const [dayFilter, setDayFilter] = useState('')

  if (error) return <ErrorState error={error} onRetry={reload} />
  if (loading && !data) return <Spinner label="Loading timetable…" />
  if (!data) return null
  const [current, sessions, rooms, slots, speakers] = data
  const issues = current.validation.issues
  const conflicts = conflictsBySession(issues)
  const grid = buildGrid(rooms, slots, sessions, current.assignments)
  const conflictCount = current.validation.summary.conflict_count

  const dim = (s: SessionRow) => (!!query && !s.title.toLowerCase().includes(query.toLowerCase())) || (!!speakerFilter && s.speaker_id !== Number(speakerFilter))
  const shownRooms = rooms.filter((r) => !roomFilter || r.id === Number(roomFilter))
  const shownSlots = slots.filter((t) => !dayFilter || t.date === dayFilter)
  const filtering = query || speakerFilter || roomFilter || dayFilter
  const cells = rooms.reduce((n, r) => n + r.availability_slot_ids.length, 0)
  const audience = current.assignments.reduce((n, a) => n + (sessions.find((s) => s.id === a.session_id)?.estimated_attendance ?? 0), 0)

  const doExport = async (kind: 'csv' | 'json') => {
    setExporting(kind)
    try {
      const name = kind === 'csv' ? await Api.exportCsv() : await Api.exportJson()
      toast.success(`Downloaded ${name}`)
    } catch (e) { toast.error(toApiError(e).message) } finally { setExporting('') }
  }

  if (!rooms.length || !slots.length) {
    return <EmptyState title="Nothing to show">Add rooms and time slots (or load a dataset in the Schedule Builder).</EmptyState>
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
          {current.run ? <>Showing run #{current.run.id} ({current.run.algorithm}) <StatusBadge status={current.run.status} /></> : current.assignments.length ? 'Current assignment' : 'No schedule applied'}
          <Badge tone={conflictCount ? 'red' : 'green'}>{conflictCount} conflict(s)</Badge>
          <Badge tone={grid.unscheduled.length ? 'amber' : 'green'}>{grid.unscheduled.length} unscheduled</Badge>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={reload} loading={loading}>Refresh</Button>
          <Button variant="secondary" onClick={() => doExport('csv')} loading={exporting === 'csv'} disabled={!current.assignments.length}>Export CSV</Button>
          <Button variant="secondary" onClick={() => doExport('json')} loading={exporting === 'json'} disabled={!current.assignments.length}>Export JSON</Button>
          <Link to="/timetable/print" target="_blank"><Button disabled={!current.assignments.length}>Printable view</Button></Link>
        </div>
      </div>

      {!current.assignments.length && (
        <EmptyState title="No schedule applied yet" action={<Link to="/builder"><Button>Open Schedule Builder</Button></Link>}>
          Generate a schedule to fill the grid. Rooms are rows and time slots are columns.
        </EmptyState>
      )}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Placed sessions" value={`${current.assignments.length} / ${sessions.length}`} tone="green" />
        <StatCard label="Room-slots in use" value={`${current.assignments.length} / ${cells}`} />
        <StatCard label="Expected audience" value={audience.toLocaleString('en-GB')} tone="slate" />
        <StatCard label="Checks passed" value={`${current.validation.summary.passed} / ${current.validation.summary.total_checks}`} tone={current.validation.summary.failed ? 'amber' : 'green'} />
      </div>

      <Card title="Rooms × time slots">
        <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-5" role="group" aria-label="Timetable filters">
          <input className={inputCls()} aria-label="Find session" placeholder="Find a session…" value={query} onChange={(e) => setQuery(e.target.value)} />
          <select className={inputCls()} aria-label="Filter by speaker" value={speakerFilter} onChange={(e) => setSpeakerFilter(e.target.value)}><option value="">All speakers</option>{speakers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
          <select className={inputCls()} aria-label="Filter by room" value={roomFilter} onChange={(e) => setRoomFilter(e.target.value)}><option value="">All rooms</option>{rooms.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select>
          <select className={inputCls()} aria-label="Filter by day" value={dayFilter} onChange={(e) => setDayFilter(e.target.value)}><option value="">All days</option>{[...new Set(slots.map((s) => s.date))].map((d) => <option key={d} value={d}>{dayName(d)}</option>)}</select>
          <Button variant="ghost" disabled={!filtering} onClick={() => { setQuery(''); setSpeakerFilter(''); setRoomFilter(''); setDayFilter('') }}>Clear filters</Button>
        </div>
        <TimetableGrid dim={dim} rooms={shownRooms} slots={shownSlots} sessions={sessions} speakers={speakers} assignments={current.assignments} issues={issues} onSelect={setSelected} />
        <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-500">
          <span>Bar = seats filled. Colour = room.</span>
          <span className="flex items-center gap-1"><span className="h-3 w-3 rounded border border-rose-400 bg-rose-50" /> conflict (from validator)</span>
          <span className="flex items-center gap-1"><span className="h-3 w-3 rounded bg-slate-200" /> room unavailable</span>
        </div>
      </Card>

      {grid.unscheduled.length > 0 && (
        <Card title={`Unscheduled sessions (${grid.unscheduled.length})`}>
          <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {grid.unscheduled.map((s) => {
              const reason = current.run?.unscheduled.find((u) => u.session_id === s.id)?.reason
              return (
                <li key={s.id} className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm">
                  <div className="font-medium">#{s.id} {s.title}</div>
                  <div className="text-xs text-slate-600">{s.speaker_name} · {s.estimated_attendance} attendees</div>
                  {reason && <div className="mt-1 text-xs text-amber-800">{reason}</div>}
                </li>
              )
            })}
          </ul>
        </Card>
      )}

      <Modal open={!!selected} title={selected ? `#${selected.id} ${selected.title}` : ''} onClose={() => setSelected(null)}>
        {selected && (
          <div className="flex flex-col gap-3 text-sm">
            <p className="text-slate-600">{selected.description}</p>
            <dl className="grid grid-cols-2 gap-y-1">
              <dt className="text-slate-500">Speaker</dt><dd>{selected.speaker_name}</dd>
              <dt className="text-slate-500">Room</dt><dd>{rooms.find((r) => r.id === selected.assigned_room_id)?.name ?? '—'}</dd>
              <dt className="text-slate-500">Slot</dt><dd>{slots.find((t) => t.id === selected.assigned_slot_id)?.label ?? '—'}</dd>
              <dt className="text-slate-500">Attendance</dt><dd>{selected.estimated_attendance}</dd>
              <dt className="text-slate-500">Duration</dt><dd>{selected.duration_minutes} min</dd>
              <dt className="text-slate-500">Prerequisites</dt><dd>{selected.prerequisite_ids.length ? selected.prerequisite_ids.map((p) => `#${p}`).join(', ') : 'none'}</dd>
              <dt className="text-slate-500">Preferred slots</dt><dd>{selected.preferred_slot_ids.map((p) => slots.find((t) => t.id === p)?.label).join(', ') || 'none'}</dd>
              <dt className="text-slate-500">Preferred room</dt><dd>{rooms.find((r) => r.id === selected.preferred_room_id)?.name ?? 'none'}</dd>
            </dl>
            {(conflicts.get(selected.id) ?? []).map((i, k) => (
              <div key={k} className="rounded-lg bg-rose-50 p-2 text-xs text-rose-800"><b>{i.code}</b>: {i.message}</div>
            ))}
          </div>
        )}
      </Modal>
    </div>
  )
}
