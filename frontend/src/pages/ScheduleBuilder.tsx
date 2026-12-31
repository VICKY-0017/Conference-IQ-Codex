import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { toApiError } from '../api/client'
import { Api } from '../api/endpoints'
import { Link } from 'react-router-dom'
import { EnginePipeline } from '../components/EngineActivity'
import { useToast } from '../components/Toast'
import { Badge, Button, Card, ConfirmDialog, ErrorState, Field, inputCls, PageIntro, Spinner, StatusBadge, statusHelp } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import type { Algorithm, CompareResult, RunDetail } from '../types'

function useElapsed(running: boolean) {
  const [ms, setMs] = useState(0)
  const start = useRef(0)
  useEffect(() => {
    if (!running) return
    start.current = performance.now()
    setMs(0)
    const t = setInterval(() => setMs(performance.now() - start.current), 100)
    return () => clearInterval(t)
  }, [running])
  return ms
}

export function validateLimits(timeLimit: string, nodeLimit: string): Record<string, string> {
  const e: Record<string, string> = {}
  if (timeLimit !== '') {
    const v = Number(timeLimit)
    if (!(v > 0 && v <= 120)) e.time = 'Time limit must be > 0 and ≤ 120 seconds'
  }
  if (nodeLimit !== '') {
    const v = Number(nodeLimit)
    if (!(Number.isInteger(v) && v >= 1 && v <= 5_000_000)) e.nodes = 'Node limit must be an integer 1–5,000,000'
  }
  return e
}

export default function ScheduleBuilder() {
  const toast = useToast()
  const datasets = useAsync(() => Promise.all([Api.datasets(), Api.activeDataset(), Api.runs()]))
  const [algorithm, setAlgorithm] = useState<Algorithm>('backtracking')
  const [apply, setApply] = useState(true)
  const [timeLimit, setTimeLimit] = useState('')
  const [nodeLimit, setNodeLimit] = useState('')
  const [dataset, setDataset] = useState('primary')
  const [confirmReset, setConfirmReset] = useState(false)
  const [busy, setBusy] = useState<'' | 'generate' | 'compare' | 'reset'>('')
  const [result, setResult] = useState<RunDetail | null>(null)
  const [comparison, setComparison] = useState<CompareResult | null>(null)
  const [runError, setRunError] = useState<Error | null>(null)
  const elapsed = useElapsed(busy === 'generate' || busy === 'compare')
  const limitErrors = validateLimits(timeLimit, nodeLimit)
  const limits = () => ({ time_limit_s: timeLimit ? Number(timeLimit) : undefined, node_limit: nodeLimit ? Number(nodeLimit) : undefined })

  const generate = async () => {
    if (Object.keys(limitErrors).length) return
    setBusy('generate'); setRunError(null)
    try {
      const r = await Api.generate({ algorithm, apply, ...limits() })
      setResult(r)
      toast.success(`Run #${r.id}: ${r.algorithm} → ${r.status} (${r.scheduled_count} scheduled${apply ? ', applied' : ''})`)
      await datasets.reload()
    } catch (e) {
      setRunError(toApiError(e)); toast.error(toApiError(e).message)
    } finally { setBusy('') }
  }

  const compare = async () => {
    if (Object.keys(limitErrors).length) return
    setBusy('compare'); setRunError(null)
    try {
      const c = await Api.compare(limits())
      setComparison(c)
      toast.success('Comparison finished; both runs were saved (not applied).')
      await datasets.reload()
    } catch (e) {
      setRunError(toApiError(e)); toast.error(toApiError(e).message)
    } finally { setBusy('') }
  }

  const applyRun = async (id: number) => {
    try {
      const r = await Api.applyRun(id)
      setResult(r)
      toast.success(`Applied run #${id} to the timetable`)
      await datasets.reload()
    } catch (e) { toast.error(toApiError(e).message) }
  }

  const reset = async () => {
    setBusy('reset')
    try {
      const info = await Api.resetDataset(dataset)
      setResult(null); setComparison(null); setConfirmReset(false)
      toast.success(`Loaded dataset “${info.dataset}” (${info.sessions} sessions)`)
      await datasets.reload()
    } catch (e) { toast.error(toApiError(e).message) } finally { setBusy('') }
  }

  if (datasets.error) return <ErrorState error={datasets.error} onRetry={datasets.reload} />
  if (!datasets.data) return <Spinner />
  const [dsList, active, runs] = datasets.data
  const chosen = dsList.find((d) => d.name === dataset)

  return (
    <div className="flex flex-col gap-6">
      <PageIntro>
        Choose an algorithm and run it on the data currently in the database. Every result is checked by the
        independent validator; conflict counts below come from the validator, not from the algorithm.
      </PageIntro>

      <EnginePipeline greedy={runs.find((r) => r.algorithm === 'greedy')} backtracking={runs.find((r) => r.algorithm === 'backtracking')} />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Guided demo">
          <ol className="flex list-decimal flex-col gap-2 pl-5 text-sm text-slate-600">
            <li>Load the <b>primary</b> dataset below.</li>
            <li>Press <b>Compare both algorithms</b>, then apply the backtracking run.</li>
            <li>Inspect the <Link className="text-indigo-700 underline" to="/timetable">timetable</Link>.</li>
            <li>Run the <Link className="text-indigo-700 underline" to="/validation">independent validation</Link>.</li>
          </ol>
        </Card>
        <Card title="Hard benchmark: where greedy gets stuck">
          <p className="text-sm text-slate-600">A small, deliberately constructed case. Greedy gives the first talk its preferred last slot, leaving no later slot for the talk that depends on it. Backtracking undoes that choice and places all four.</p>
          <Button variant="secondary" className="mt-3" disabled={!!busy} onClick={() => { setDataset('greedy_trap'); setConfirmReset(true) }}>Load greedy trap</Button>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Dataset">
          <div className="flex flex-col gap-3">
            <div className="text-sm">Active: <Badge tone="indigo">{active.dataset}</Badge></div>
            <Field label="Load dataset" htmlFor="ds">
              <select id="ds" className={inputCls()} value={dataset} onChange={(e) => setDataset(e.target.value)}>
                {dsList.map((d) => <option key={d.name} value={d.name}>{d.name} ({d.sessions} sessions)</option>)}
              </select>
            </Field>
            {chosen && <p className="text-xs text-slate-500">{chosen.description} <Badge tone={chosen.expected === 'feasible' ? 'green' : chosen.expected === 'empty' ? 'slate' : 'red'}>{chosen.expected}</Badge></p>}
            <Button variant="secondary" onClick={() => setConfirmReset(true)} loading={busy === 'reset'} disabled={!!busy}>Load dataset</Button>
          </div>
        </Card>

        <Card title="Generate" className="lg:col-span-2">
          <div className="grid gap-4 sm:grid-cols-2">
            <fieldset className="flex flex-col gap-2 sm:col-span-2">
              <legend className="mb-1 text-xs font-medium text-slate-600">Algorithm</legend>
              {([
                ['greedy', 'A · Greedy constraint-aware', 'Fast single pass in prerequisite order; never revises a placement.'],
                ['backtracking', 'B · Backtracking + propagation', 'MRV ordering, forward checking and branch-and-bound; can prove optimality or infeasibility.'],
              ] as const).map(([v, label, help]) => (
                <label key={v} className={`flex cursor-pointer gap-3 rounded-lg border p-3 ${algorithm === v ? 'border-indigo-500 bg-indigo-50' : 'border-slate-200'}`}>
                  <input type="radio" name="algo" value={v} checked={algorithm === v} onChange={() => setAlgorithm(v)} />
                  <span><span className="block text-sm font-medium">{label}</span><span className="text-xs text-slate-500">{help}</span></span>
                </label>
              ))}
            </fieldset>
            <Field label="Time limit (s, backtracking)" htmlFor="tl" error={limitErrors.time} hint="Blank = server default">
              <input id="tl" type="number" step="0.5" min={0} className={inputCls(limitErrors.time)} value={timeLimit} onChange={(e) => setTimeLimit(e.target.value)} />
            </Field>
            <Field label="Node limit (backtracking)" htmlFor="nl" error={limitErrors.nodes} hint="Blank = server default">
              <input id="nl" type="number" min={1} className={inputCls(limitErrors.nodes)} value={nodeLimit} onChange={(e) => setNodeLimit(e.target.value)} />
            </Field>
            <label className="flex items-center gap-2 text-sm sm:col-span-2">
              <input type="checkbox" checked={apply} onChange={(e) => setApply(e.target.checked)} />
              Apply the result to the timetable (replaces the current assignment)
            </label>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <Button onClick={generate} loading={busy === 'generate'} disabled={!!busy || !!Object.keys(limitErrors).length}>Generate schedule</Button>
            <Button variant="secondary" onClick={compare} loading={busy === 'compare'} disabled={!!busy || !!Object.keys(limitErrors).length}>Compare both algorithms</Button>
            {(busy === 'generate' || busy === 'compare') && (
              <span className="text-sm text-slate-500" role="status">Running on the server… {(elapsed / 1000).toFixed(1)} s elapsed</span>
            )}
          </div>
          {runError && <div className="mt-3"><ErrorState error={runError} /></div>}
        </Card>
      </div>

      {result && <RunResult run={result} onApply={applyRun} />}
      {comparison && <Comparison data={comparison} onApply={applyRun} />}

      <Card title="Recent runs">
        {runs.length === 0 ? <p className="text-sm text-slate-500">No runs yet.</p> : (
          <div className="-mx-5 overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500"><tr>
                <th className="px-5 py-2">Run</th><th className="px-3 py-2">Algorithm</th><th className="px-3 py-2">Dataset</th><th className="px-3 py-2">Status</th>
                <th className="px-3 py-2 text-right">Scheduled</th><th className="px-3 py-2 text-right">Score</th><th className="px-3 py-2 text-right">ms</th>
                <th className="px-3 py-2 text-right">Conflicts</th><th className="px-5 py-2" /></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {runs.slice(0, 15).map((r) => (
                  <tr key={r.id}>
                    <td className="px-5 py-2">#{r.id} {r.applied && <Badge tone="green">applied</Badge>}</td>
                    <td className="px-3 py-2">{r.algorithm}</td><td className="px-3 py-2 text-xs text-slate-500">{r.dataset}</td>
                    <td className="px-3 py-2"><StatusBadge status={r.status} /></td>
                    <td className="px-3 py-2 text-right tabular-nums">{r.scheduled_count}/{r.scheduled_count + r.unscheduled_count}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{r.score_normalized.toFixed(1)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{r.runtime_ms.toFixed(1)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{r.conflict_count}</td>
                    <td className="px-5 py-2 text-right">{!r.applied && <Button variant="ghost" onClick={() => applyRun(r.id)}>Apply</Button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <ConfirmDialog open={confirmReset} title="Load dataset" confirmLabel="Replace data" busy={busy === 'reset'}
        onCancel={() => setConfirmReset(false)} onConfirm={reset}
        message={<>This replaces <b>all</b> sessions, speakers, rooms, time slots and run history with the <b>{dataset}</b> dataset.</>} />
    </div>
  )
}

function RunResult({ run, onApply }: { run: RunDetail; onApply: (id: number) => void }) {
  const s = run.stats as Record<string, unknown>
  const proofs = (s.proofs as string[] | undefined) ?? []
  return (
    <Card title={<span>Result · run #{run.id} ({run.algorithm})</span>} actions={!run.applied && <Button variant="secondary" onClick={() => onApply(run.id)}>Apply to timetable</Button>}>
      <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2"><StatusBadge status={run.status} /><span className="text-sm text-slate-600">{statusHelp(run.status)}</span></div>
        <div className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-3 lg:grid-cols-6">
          <Metric label="Scheduled" value={`${run.scheduled_count}/${run.scheduled_count + run.unscheduled_count}`} />
          <Metric label="Unscheduled" value={run.unscheduled_count} />
          <Metric label="Score (0-100)" value={run.score_normalized.toFixed(1)} />
          <Metric label="Raw score" value={run.score_total.toFixed(2)} />
          <Metric label="Runtime" value={`${run.runtime_ms.toFixed(1)} ms`} />
          <Metric label="Validator conflicts" value={run.conflict_count} />
        </div>
        {run.algorithm === 'backtracking' && (
          <div className="grid grid-cols-2 gap-4 text-xs text-slate-600 sm:grid-cols-3 lg:grid-cols-6">
            <Metric label="Nodes" value={String(s.nodes)} small /><Metric label="Backtracks" value={String(s.backtracks)} small />
            <Metric label="Pruned (B&B)" value={String(s.pruned)} small /><Metric label="Solutions improved" value={String(s.solutions)} small />
            <Metric label="Exhausted" value={String(s.exhausted)} small /><Metric label="Limit hit" value={String(s.limit_hit)} small />
          </div>
        )}
        {proofs.length > 0 && <div className="rounded-lg bg-rose-50 p-3 text-xs text-rose-800"><b>Infeasibility proof:</b> {proofs.join('; ')}</div>}
        <div className="text-xs text-slate-500">Score components: {Object.entries(run.score.components).map(([k, v]) => `${k.replaceAll('_', ' ')} ${v.toFixed(2)}`).join(' · ')}</div>
        {run.unscheduled.length > 0 && (
          <div>
            <div className="mb-1 text-xs font-medium text-slate-600">Unscheduled sessions</div>
            <ul className="flex flex-col gap-1 text-sm">{run.unscheduled.map((u) => <li key={u.session_id} className="rounded bg-amber-50 px-2 py-1"><b>#{u.session_id}</b> {u.reason}</li>)}</ul>
          </div>
        )}
      </div>
    </Card>
  )
}

function Metric({ label, value, small }: { label: string; value: ReactNode; small?: boolean }) {
  return <div><div className="text-xs text-slate-500">{label}</div><div className={small ? 'font-medium' : 'text-lg font-semibold'}>{value}</div></div>
}

function Comparison({ data, onApply }: { data: CompareResult; onApply: (id: number) => void }) {
  const chart = data.rows.map((r) => ({ name: r.algorithm, 'Score (0-100)': r.score_normalized, Scheduled: r.scheduled_count, 'Runtime (ms)': Number(r.runtime_ms.toFixed(2)) }))
  return (
    <Card title={`Algorithm comparison · ${data.dataset} · ${data.sessions} sessions`}>
      <div className="-mx-5 overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500"><tr>
            <th className="px-5 py-2">Algorithm</th><th className="px-3 py-2">Status</th><th className="px-3 py-2">Complete?</th>
            <th className="px-3 py-2 text-right">Scheduled</th><th className="px-3 py-2 text-right">Unscheduled</th><th className="px-3 py-2 text-right">Score</th>
            <th className="px-3 py-2 text-right">Runtime (ms)</th><th className="px-3 py-2 text-right">Conflicts</th><th className="px-5 py-2" /></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {data.rows.map((r) => (
              <tr key={r.algorithm}>
                <td className="px-5 py-2 font-medium">{r.algorithm}</td><td className="px-3 py-2"><StatusBadge status={r.status} /></td>
                <td className="px-3 py-2">{r.feasible ? <Badge tone="green">yes</Badge> : <Badge tone="amber">no</Badge>}</td>
                <td className="px-3 py-2 text-right tabular-nums">{r.scheduled_count}</td><td className="px-3 py-2 text-right tabular-nums">{r.unscheduled_count}</td>
                <td className="px-3 py-2 text-right tabular-nums">{r.score_normalized.toFixed(1)} <span className="text-xs text-slate-400">({r.score_total.toFixed(2)})</span></td>
                <td className="px-3 py-2 text-right tabular-nums">{r.runtime_ms.toFixed(2)}</td><td className="px-3 py-2 text-right tabular-nums">{r.conflict_count}</td>
                <td className="px-5 py-2 text-right"><Button variant="ghost" onClick={() => onApply(r.run_id)}>Apply #{r.run_id}</Button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div className="h-64"><ResponsiveContainer><BarChart data={chart}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="name" /><YAxis /><Tooltip /><Legend />
          <Bar dataKey="Score (0-100)" fill="#0f766e" /><Bar dataKey="Scheduled" fill="#10b981" /></BarChart></ResponsiveContainer></div>
        <div className="h-64"><ResponsiveContainer><BarChart data={chart}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="name" /><YAxis /><Tooltip /><Legend />
          <Bar dataKey="Runtime (ms)" fill="#f59e0b" /></BarChart></ResponsiveContainer></div>
      </div>
      <p className="mt-2 text-xs text-slate-500">{data.rows.some((r) => r.unscheduled_count > 0) && <b className="block text-amber-700">An incomplete schedule is not a valid result, even if its score looks higher: the normalized score does not compare fairly across different sets of placed sessions.</b>}Limits: {data.time_limit_s}s / {data.node_limit.toLocaleString('en-US')} nodes. Runtimes are measured on the server for this request.</p>
    </Card>
  )
}
