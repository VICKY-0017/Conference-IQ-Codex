import { useState } from 'react'
import { toApiError } from '../api/client'
import { Api } from '../api/endpoints'
import { useToast } from '../components/Toast'
import { Badge, Button, Card, EmptyState, ErrorState, Field, inputCls, PageIntro, Spinner } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import type { ValidationReport } from '../types'

export function ValidationResults({ report, titles }: { report: ValidationReport; titles?: Map<number, string> }) {
  const [open, setOpen] = useState<Record<string, boolean>>({})
  const s = report.summary
  return (
    <div className="flex flex-col gap-4">
      <div className={`flex flex-wrap items-center gap-3 rounded-xl p-4 ${report.valid ? 'bg-emerald-50 text-emerald-900' : 'bg-rose-50 text-rose-900'}`}>
        <span className="text-lg font-semibold">{report.valid ? '✓ Schedule is valid' : '✗ Schedule has issues'}</span>
        <span className="text-sm">{s.passed}/{s.total_checks} checks passed · {s.conflict_count} conflict(s) · {s.missing_count} missing · {s.assignments} assignment(s) checked{report.source ? ` · source: ${report.source}` : ''}</span>
      </div>
      <ul className="flex flex-col divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
        {report.checks.map((c) => {
          const issues = report.issues.filter((i) => i.code === c.code)
          return (
            <li key={c.code} className="px-4 py-3" data-testid={`check-${c.code}`}>
              <button type="button" className="flex w-full flex-wrap items-center gap-3 text-left" onClick={() => setOpen((o) => ({ ...o, [c.code]: !o[c.code] }))}
                aria-expanded={!!open[c.code]} disabled={!issues.length}>
                <span className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold ${c.passed ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'}`}>{c.passed ? '✓' : '✗'}</span>
                <span className="font-medium text-slate-800">{c.name}</span>
                <code className="text-xs text-slate-400">{c.code}</code>
                <span className="text-xs text-slate-500">{c.description}</span>
                {!c.passed && <Badge tone="red">{c.issue_count} issue(s){open[c.code] ? ' ▲' : ' ▼'}</Badge>}
              </button>
              {open[c.code] && issues.length > 0 && (
                <ul className="mt-2 flex flex-col gap-1 pl-9">
                  {issues.map((i, k) => (
                    <li key={k} className="rounded-md bg-rose-50 px-3 py-2 text-sm text-rose-900">
                      {i.message}
                      <div className="mt-0.5 text-[11px] text-rose-700">Affected: {i.session_ids.map((x) => titles?.get(x) ? `#${x} ${titles.get(x)}` : `#${x}`).join(', ') || '—'}{i.room_id ? ` · room #${i.room_id}` : ''}{i.slot_id ? ` · slot #${i.slot_id}` : ''}</div>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export default function Validation() {
  const toast = useToast()
  const runs = useAsync(Api.runs)
  const sessions = useAsync(() => Api.sessions())
  const titles = new Map((sessions.data ?? []).map((s) => [s.id, s.title]))
  const [source, setSource] = useState('current')
  const [report, setReport] = useState<ValidationReport | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<Error | null>(null)

  const run = async () => {
    setBusy(true); setErr(null)
    try {
      const r = await Api.validate(source === 'current' ? {} : { run_id: Number(source) })
      setReport(r)
      if (r.valid) toast.success('All validation checks passed')
      else toast.info(`${r.summary.failed} check(s) failed`)
    } catch (e) { setErr(toApiError(e)); toast.error(toApiError(e).message) } finally { setBusy(false) }
  }

  return (
    <div className="flex flex-col gap-6">
      <PageIntro>
        The validator is a separate module that does not import or trust the scheduling engine. It re-reads the
        data from the database, recomputes time overlaps from dates and times, and checks every hard constraint.
      </PageIntro>
      <Card>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="sm:w-96"><Field label="Schedule to validate" htmlFor="v-src">
            <select id="v-src" className={inputCls()} value={source} onChange={(e) => setSource(e.target.value)}>
              <option value="current">Current timetable (applied assignment)</option>
              {(runs.data ?? []).map((r) => <option key={r.id} value={r.id}>Run #{r.id} · {r.algorithm} · {r.status}{r.applied ? ' (applied)' : ''}</option>)}
            </select></Field></div>
          <Button onClick={run} loading={busy}>Run validation</Button>
        </div>
        {runs.error && <p className="mt-2 text-xs text-rose-600">Could not load runs: {runs.error.message}</p>}
      </Card>
      {err && <ErrorState error={err} onRetry={run} />}
      {busy && !report && <Spinner label="Validating…" />}
      {report ? <ValidationResults report={report} titles={titles} /> : !busy && <EmptyState title="No validation run yet">Choose a schedule and click “Run validation”.</EmptyState>}
    </div>
  )
}
