import { ErrorState, Spinner } from '../components/ui'
import { TimetableGrid, useTimetableData } from './Timetable'

/** Printable timetable (rendered without the app chrome). Uses the same live API data. */
export default function TimetablePrint() {
  const { data, error, reload } = useTimetableData()
  if (error) return <div className="p-6"><ErrorState error={error} onRetry={reload} /></div>
  if (!data) return <div className="p-6"><Spinner /></div>
  const [current, sessions, rooms, slots, speakers] = data
  const placed = new Set(current.assignments.map((a) => a.session_id))
  const unscheduled = sessions.filter((s) => !placed.has(s.id))
  return (
    <div className="print-page mx-auto max-w-[1400px] bg-white p-6">
      <div className="no-print mb-4 flex gap-2">
        <button className="rounded-lg bg-indigo-600 px-4 py-2 text-sm text-white" onClick={() => window.print()}>Print</button>
        <a href="/timetable" className="rounded-lg border px-4 py-2 text-sm">Back</a>
      </div>
      <h1 className="text-xl font-bold">ConferenceIQ – Timetable</h1>
      <p className="mb-4 text-xs text-slate-500">
        {current.run ? `Run #${current.run.id} · ${current.run.algorithm} · ${current.run.status}` : 'Current assignment'} ·
        {' '}{current.assignments.length} scheduled · {unscheduled.length} unscheduled · {current.validation.summary.conflict_count} validator conflict(s) ·
        printed {new Date().toLocaleString()}
      </p>
      <TimetableGrid compact rooms={rooms} slots={slots} sessions={sessions} speakers={speakers} assignments={current.assignments} issues={current.validation.issues} />
      {unscheduled.length > 0 && (
        <div className="mt-4 text-xs"><b>Unscheduled:</b> {unscheduled.map((s) => `#${s.id} ${s.title}`).join('; ')}</div>
      )}
    </div>
  )
}
