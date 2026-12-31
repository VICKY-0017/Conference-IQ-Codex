import { Link } from 'react-router-dom'
import { Api } from '../api/endpoints'
import { EnginePipeline } from '../components/EngineActivity'
import { Badge, Button, Card, EmptyState, ErrorState, ProgressBar, Spinner, StatCard, StatusBadge } from '../components/ui'
import { Ring } from '../components/viz'
import { useAsync } from '../hooks/useAsync'
import type { AnalyticsSummary } from '../types'

const STATUS_TEXT: Record<AnalyticsSummary['schedule_status'], { label: string; tone: 'green' | 'amber' | 'red' | 'slate' }> = {
  complete: { label: 'Complete & valid', tone: 'green' },
  partial: { label: 'Partially scheduled', tone: 'amber' },
  conflicts: { label: 'Conflicts detected', tone: 'red' },
  not_scheduled: { label: 'Not scheduled', tone: 'slate' },
  empty: { label: 'No data', tone: 'slate' },
}

export default function Dashboard() {
  const { data, error, loading, reload } = useAsync(Api.analytics)
  if (loading && !data) return <Spinner label="Loading dashboard…" />
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (!data) return null
  const t = data.totals
  const st = STATUS_TEXT[data.schedule_status]
  const run = data.applied_run
  const newestFirst = [...data.run_history].reverse()

  if (t.sessions === 0) {
    return (
      <EmptyState title="No sessions yet" action={<Link to="/builder"><Button>Load a dataset</Button></Link>}>
        The active dataset ({data.dataset}) has no sessions. Load the primary dataset from the Schedule Builder or add sessions.
      </EmptyState>
    )
  }

  return (
    <div className="flex flex-col gap-6">
      <section className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-navy-900 via-navy-800 to-indigo-800 p-6 text-white shadow-lg lg:p-8">
        <div className="absolute -right-16 -top-24 h-64 w-64 rounded-full bg-indigo-400/20 blur-3xl" aria-hidden />
        <div className="relative flex flex-wrap items-center justify-between gap-6">
          <div className="max-w-xl">
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-300">Active dataset: <Badge tone="indigo">{data.dataset}</Badge></div>
            <h2 className="mt-3 text-2xl font-semibold">Conflict-free conference schedules, independently verified</h2>
            <p className="mt-2 text-sm text-slate-300">Two scheduling algorithms build the timetable. A separate validator checks every hard rule.</p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Link to="/builder"><Button>{t.scheduled ? 'Re-generate schedule' : 'Generate schedule'}</Button></Link>
              <Link to="/timetable"><Button variant="secondary">Open timetable</Button></Link>
              <Link to="/validation"><Button variant="secondary">Validate</Button></Link>
              <Button variant="secondary" onClick={reload} loading={loading}>Refresh</Button>
            </div>
          </div>
          <div className="flex gap-6 rounded-2xl bg-white p-5">
            <Ring pct={(100 * t.scheduled) / t.sessions} label={`${Math.round((100 * t.scheduled) / t.sessions)}%`} caption="Scheduling completion" />
            <Ring pct={data.validation.total_checks ? (100 * data.validation.passed) / data.validation.total_checks : 0}
              label={`${data.validation.passed}/${data.validation.total_checks}`} caption="Validation checks passed"
              color={data.validation.conflict_count ? '#e11d48' : '#10b981'} />
          </div>
        </div>
      </section>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
        <StatCard label="Total sessions" value={t.sessions} />
        <StatCard label="Speakers" value={t.speakers} />
        <StatCard label="Rooms" value={t.rooms} hint={`${t.timeslots} time slots · ${t.total_capacity_cells} room-slot cells`} />
        <StatCard label="Scheduled" value={t.scheduled} tone="green" />
        <StatCard label="Unscheduled" value={t.unscheduled} tone={t.unscheduled ? 'amber' : 'green'} />
        <StatCard label="Optimization score" value={t.scheduled ? `${data.optimization_score.normalized.toFixed(1)}` : '—'}
          hint={t.scheduled ? `raw ${data.optimization_score.total.toFixed(2)} / bound ${data.optimization_score.upper_bound.toFixed(2)}` : 'no schedule applied'} />
      </div>

      <EnginePipeline greedy={newestFirst.find((r) => r.algorithm === 'greedy')} backtracking={newestFirst.find((r) => r.algorithm === 'backtracking')}
        checks={{ passed: data.validation.passed, total: data.validation.total_checks }} />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Scheduling status" className="lg:col-span-2">
          <div className="flex flex-col gap-4">
            <div className="flex flex-wrap items-center gap-3">
              <Badge tone={st.tone}>{st.label}</Badge>
              {run && <>Applied run #{run.id} · {run.algorithm} <StatusBadge status={run.status} /></>}
            </div>
            <div>
              <div className="mb-1 flex justify-between text-xs text-slate-500"><span>Sessions scheduled</span><span>{t.scheduled}/{t.sessions}</span></div>
              <ProgressBar pct={(100 * t.scheduled) / t.sessions} tone={t.unscheduled ? 'amber' : 'green'} />
            </div>
            <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              <div><div className="text-xs text-slate-500">Hard-constraint conflicts</div><div className={`font-semibold ${data.validation.conflict_count ? 'text-rose-600' : ''}`}>{data.validation.conflict_count}</div></div>
              <div><div className="text-xs text-slate-500">Preferred slot met</div><div className="font-semibold">{data.preference_satisfaction.slot_satisfied}/{data.preference_satisfaction.slot_requested}</div></div>
              <div><div className="text-xs text-slate-500">Preferred room met</div><div className="font-semibold">{data.preference_satisfaction.room_satisfied}/{data.preference_satisfaction.room_requested}</div></div>
              <div><div className="text-xs text-slate-500">Avg. seat fill</div><div className="font-semibold">{data.preference_satisfaction.avg_capacity_fit_pct}%</div></div>
            </div>
          </div>
        </Card>

        <Card title="Latest run">
          {data.latest_run ? (
            <dl className="grid grid-cols-2 gap-y-2 text-sm">
              <dt className="text-slate-500">Run</dt><dd>#{data.latest_run.id} ({data.latest_run.algorithm})</dd>
              <dt className="text-slate-500">Status</dt><dd><StatusBadge status={data.latest_run.status} /></dd>
              <dt className="text-slate-500">Scheduled</dt><dd>{data.latest_run.scheduled_count}/{data.latest_run.scheduled_count + data.latest_run.unscheduled_count}</dd>
              <dt className="text-slate-500">Score</dt><dd>{data.latest_run.score_normalized.toFixed(1)}</dd>
              <dt className="text-slate-500">Runtime</dt><dd>{data.latest_run.runtime_ms.toFixed(1)} ms</dd>
              <dt className="text-slate-500">Conflicts</dt><dd>{data.latest_run.conflict_count}</dd>
            </dl>
          ) : (
            <p className="text-sm text-slate-500">No runs yet.</p>
          )}
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Room utilization" className="lg:col-span-2">
          <div className="flex flex-col gap-3">
            {data.room_utilization.map((r) => (
              <div key={r.room_id}>
                <div className="mb-1 flex flex-wrap justify-between gap-2 text-sm">
                  <span className="font-medium text-slate-700">{r.name} <span className="text-xs text-slate-400">({r.capacity} seats)</span></span>
                  <span className="text-xs text-slate-500">{r.sessions}/{r.available_slots} slots · {r.avg_seat_fill_pct}% seat fill</span>
                </div>
                <ProgressBar pct={r.slot_utilization_pct} />
              </div>
            ))}
          </div>
        </Card>
        <Card title="Algorithm performance">
          {data.algorithm_performance.length === 0 ? <p className="text-sm text-slate-500">No runs yet. Compare both in the Schedule Builder.</p> : (
            <ul className="flex flex-col gap-4 text-sm">
              {data.algorithm_performance.map((p) => (
                <li key={p.algorithm}>
                  <div className="flex justify-between font-medium"><span>{`${p.algorithm === 'greedy' ? 'Greedy' : 'Backtracking'} runs: ${p.runs}`}</span><span>{`${p.complete_runs} complete`}</span></div>
                  <ProgressBar pct={p.avg_score_normalized} />
                  <div className="mt-1 text-xs text-slate-500">{`avg score ${p.avg_score_normalized.toFixed(1)} · avg ${p.avg_runtime_ms.toFixed(1)} ms`}</div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  )
}
