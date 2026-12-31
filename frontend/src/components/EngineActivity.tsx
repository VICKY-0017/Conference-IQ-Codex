import type { Run } from '../types'
import { useActivity, type EngineId } from './activity'

export const ENGINE_NAMES: Record<EngineId, string> = {
  greedy: 'Greedy scheduler', backtracking: 'Backtracking solver', validator: 'Independent validator',
}
const ROLES: Record<EngineId, string> = {
  greedy: 'Places sessions one at a time',
  backtracking: 'Searches, undoes and proves',
  validator: 'Re-checks every hard rule',
}

/** Small header chip: visible only while an engine is working, or after one has run. */
export function EngineChip() {
  const { running, last } = useActivity()
  if (running.length) {
    return (
      <span role="status" className="flex items-center gap-2 rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-800 ring-1 ring-indigo-200">
        <span className="h-2 w-2 animate-pulse rounded-full bg-indigo-500" />
        {[...new Set(running)].map((e) => ENGINE_NAMES[e]).join(' + ')} working…
      </span>
    )
  }
  if (!last) return null
  return (
    <span className="hidden items-center gap-2 rounded-full bg-white px-3 py-1 text-xs text-slate-600 ring-1 ring-slate-200 md:flex">
      <span className={`h-2 w-2 rounded-full ${last.ok ? 'bg-emerald-500' : 'bg-rose-500'}`} />
      {last.engines.map((e) => ENGINE_NAMES[e]).join(' + ')} {last.ok ? 'finished' : 'failed'} at {last.at.toLocaleTimeString()}
    </span>
  )
}

/** Where each engine was used, from stored run records returned by the API. */
export function EnginePipeline({ greedy, backtracking, checks }: {
  greedy?: Run | null; backtracking?: Run | null; checks?: { passed: number; total: number } | null
}) {
  const { running } = useActivity()
  const evidence: Record<EngineId, string> = {
    greedy: greedy ? `Run #${greedy.id} · ${greedy.runtime_ms.toFixed(1)} ms · ${greedy.scheduled_count} of ${greedy.scheduled_count + greedy.unscheduled_count} placed` : 'Not run yet',
    backtracking: backtracking ? `Run #${backtracking.id} · ${backtracking.runtime_ms.toFixed(1)} ms · ${backtracking.scheduled_count} of ${backtracking.scheduled_count + backtracking.unscheduled_count} placed` : 'Not run yet',
    validator: checks ? `Current timetable: ${checks.passed} of ${checks.total} checks pass` : 'Runs after every schedule',
  }
  return (
    <section aria-label="Engine activity" className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-sm font-semibold">Engine activity</h2>
        <p className="text-xs text-slate-500">Deterministic algorithms running on the server. No AI model is used at runtime.</p>
      </div>
      <ol className="grid gap-3 md:grid-cols-3">
        {(Object.keys(ENGINE_NAMES) as EngineId[]).map((id) => {
          const busy = running.includes(id)
          return (
            <li key={id} className={`rounded-lg border p-3 transition ${busy ? 'border-indigo-400 bg-indigo-50 shadow-md' : 'border-slate-200 bg-slate-50'}`}>
              <div className="flex items-center gap-2 text-sm font-medium">
                <span className={`h-2.5 w-2.5 rounded-full ${busy ? 'animate-pulse bg-indigo-500' : 'bg-slate-300'}`} />
                {ENGINE_NAMES[id]}
                {busy && <span className="ml-auto text-xs text-indigo-700">working…</span>}
              </div>
              <div className="mt-1 text-xs text-slate-500">{ROLES[id]}</div>
              <div className="mt-2 text-xs font-medium text-slate-700">{evidence[id]}</div>
            </li>
          )
        })}
      </ol>
    </section>
  )
}
