import type { ReactElement } from 'react'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { Api } from '../api/endpoints'
import { Button, Card, EmptyState, ErrorState, Spinner, StatCard } from '../components/ui'
import { useAsync } from '../hooks/useAsync'

const TEAL = '#0f766e'
const MINT = '#2dd4bf'
const BLUE = '#2563eb'
const AMBER = '#f59e0b'
const ROSE = '#fb7185'

const COMPONENT_NAMES: Record<string, string> = {
  preferred_slot: 'Preferred slot', preferred_room: 'Preferred room', capacity_fit: 'Capacity fit',
  high_attendance_overlap_penalty: 'Popular overlap', room_balance_penalty: 'Room balance',
}

function Chart({ testId, height = 'h-72', children }: { testId?: string; height?: string; children: ReactElement }) {
  return <div className={height} data-testid={testId}><ResponsiveContainer>{children}</ResponsiveContainer></div>
}

export default function Analytics() {
  const { data, error, loading, reload } = useAsync(Api.analytics)
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (loading && !data) return <Spinner label="Loading analytics…" />
  if (!data) return null

  const hasSchedule = data.totals.scheduled > 0
  const ps = data.preference_satisfaction
  const prefData = [
    { name: 'Time slot', satisfied: ps.slot_satisfied, missed: ps.slot_requested - ps.slot_satisfied },
    { name: 'Room', satisfied: ps.room_satisfied, missed: ps.room_requested - ps.room_satisfied },
  ]
  const dayData = data.sessions_per_day.filter((d) => d.sessions > 0)
  const history = data.run_history.map((r) => ({ run: `#${r.id}`, score: r.score_normalized }))
  const comp = Object.entries(data.optimization_score.components).map(([k, v]) => ({ name: COMPONENT_NAMES[k] ?? k, value: Number(v.toFixed(2)) }))

  const rooms = data.room_utilization
  const used = new Set(rooms.map((r) => r.slot_utilization_pct))
  const busiest = [...rooms].sort((a, b) => b.slot_utilization_pct - a.slot_utilization_pct)[0]
  const emptiest = [...rooms].filter((r) => r.sessions).sort((a, b) => a.avg_seat_fill_pct - b.avg_seat_fill_pct)[0]
  const perf = Object.fromEntries(data.algorithm_performance.map((p) => [p.algorithm, p]))
  const n = data.totals.unscheduled
  const insights = [
    hasSchedule && busiest && (used.size === 1 && rooms.length > 1
      ? `All ${rooms.length} rooms use ${busiest.slot_utilization_pct}% of their available slots.`
      : `${busiest.name} is the most used room at ${busiest.slot_utilization_pct}% of its available slots.`),
    hasSchedule && emptiest && `${emptiest.name} has the lowest seat fill: ${emptiest.avg_seat_fill_pct}% on average.`,
    hasSchedule && (n === 0 ? 'Every session is placed in the current timetable.' : `${n} ${n === 1 ? 'session is' : 'sessions are'} unscheduled in the current timetable.`),
    perf.greedy && perf.backtracking && `Across stored runs, greedy averages ${perf.greedy.avg_runtime_ms.toFixed(1)} ms and backtracking ${perf.backtracking.avg_runtime_ms.toFixed(1)} ms. Runs may use different datasets.`,
  ].filter(Boolean) as string[]

  return (
    <div className="flex flex-col gap-6">
      <div className="flex justify-end"><Button variant="secondary" onClick={reload} loading={loading}>Refresh</Button></div>
      {!hasSchedule && (
        <EmptyState title="No schedule applied">Schedule-based charts appear after you generate and apply a schedule. Algorithm history is shown below if runs exist.</EmptyState>
      )}

      {hasSchedule && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <StatCard label="Time-slot preference" value={`${ps.slot_pct}%`} hint={`${ps.slot_satisfied} of ${ps.slot_requested} requests`} tone="green" />
          <StatCard label="Room preference" value={`${ps.room_pct}%`} hint={`${ps.room_satisfied} of ${ps.room_requested} requests`} />
          <StatCard label="Average seat fill" value={`${ps.avg_capacity_fit_pct}%`} tone="slate" />
          <StatCard label="Popular-session overlaps" value={ps.high_attendance_overlap_pairs} tone={ps.high_attendance_overlap_pairs ? 'amber' : 'green'} />
        </div>
      )}

      {insights.length > 0 && (
        <Card title="Insights"><ul className="grid gap-3 text-sm text-slate-700 sm:grid-cols-2">{insights.map((t) => <li key={t} className="rounded-xl border-l-4 border-indigo-500 bg-indigo-50 px-4 py-3">{t}</li>)}</ul></Card>
      )}

      {hasSchedule && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Room utilization">
            <Chart testId="chart-room-utilization">
              <BarChart data={rooms}><CartesianGrid vertical={false} /><XAxis dataKey="name" interval={0} tickFormatter={(v: string) => v.split(' ').slice(-2).join(' ')} /><YAxis unit="%" domain={[0, 100]} width={44} /><Tooltip /><Legend />
                <Bar dataKey="slot_utilization_pct" name="Slots used %" fill={TEAL} radius={[6, 6, 0, 0]} /><Bar dataKey="avg_seat_fill_pct" name="Avg seat fill %" fill={MINT} radius={[6, 6, 0, 0]} /></BarChart>
            </Chart>
          </Card>
          <Card title="Session distribution by time slot">
            <Chart testId="chart-session-distribution">
              <BarChart data={data.sessions_per_slot}><CartesianGrid vertical={false} /><XAxis dataKey="label" interval={0} angle={-35} textAnchor="end" height={64} tickFormatter={(v: string) => v.slice(5, 16)} /><YAxis allowDecimals={false} width={30} /><Tooltip />
                <Bar dataKey="sessions" name="Sessions" fill={BLUE} radius={[6, 6, 0, 0]} /></BarChart>
            </Chart>
          </Card>
          <Card title="Preference satisfaction">
            <Chart testId="chart-preferences" height="h-64">
              <BarChart data={prefData} layout="vertical"><CartesianGrid horizontal={false} /><XAxis type="number" allowDecimals={false} /><YAxis type="category" dataKey="name" width={80} /><Tooltip /><Legend />
                <Bar dataKey="satisfied" stackId="a" fill={TEAL} name="Satisfied" /><Bar dataKey="missed" stackId="a" fill={ROSE} name="Not satisfied" radius={[0, 6, 6, 0]} /></BarChart>
            </Chart>
            <p className="mt-2 text-xs text-slate-500">Slot {ps.slot_pct}% · Room {ps.room_pct}% · Avg seat fill {ps.avg_capacity_fit_pct}% · High-attendance overlaps {ps.high_attendance_overlap_pairs}</p>
          </Card>
          <Card title="Score components">
            <Chart height="h-64">
              <BarChart data={comp} layout="vertical"><CartesianGrid horizontal={false} /><XAxis type="number" /><YAxis type="category" dataKey="name" width={110} /><Tooltip />
                <Bar dataKey="value" name="Points" radius={[0, 6, 6, 0]}>{comp.map((c) => <Cell key={c.name} fill={c.value < 0 ? ROSE : TEAL} />)}</Bar></BarChart>
            </Chart>
          </Card>
          <Card title="Sessions per day" className="lg:col-span-2">
            <Chart height="h-64">
              <PieChart margin={{ top: 16, bottom: 8 }}><Pie data={dayData} dataKey="sessions" nameKey="date" innerRadius={45} outerRadius={68} paddingAngle={3} startAngle={180} endAngle={-180} label>
                {dayData.map((d, i) => <Cell key={d.date} fill={[TEAL, MINT, BLUE, AMBER][i % 4]} />)}</Pie><Tooltip /><Legend /></PieChart>
            </Chart>
          </Card>
        </div>
      )}

      <Card title="Algorithm performance comparison">
        {data.algorithm_performance.length === 0 ? <p className="text-sm text-slate-500">No runs recorded yet. Use the Schedule Builder to generate or compare.</p> : (
          <div className="flex flex-col gap-4">
            <div className="-mx-5 overflow-x-auto"><table className="min-w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500"><tr><th className="px-5 py-2">Algorithm</th><th className="px-3 py-2 text-right">Runs</th><th className="px-3 py-2 text-right">Complete runs</th><th className="px-3 py-2 text-right">Avg runtime (ms)</th><th className="px-3 py-2 text-right">Avg score</th><th className="px-5 py-2 text-right">Best score</th></tr></thead>
              <tbody className="divide-y divide-slate-100">{data.algorithm_performance.map((p) => (
                <tr key={p.algorithm}><td className="px-5 py-2 font-medium">{p.algorithm}</td><td className="px-3 py-2 text-right">{p.runs}</td><td className="px-3 py-2 text-right">{p.complete_runs}</td>
                  <td className="px-3 py-2 text-right">{p.avg_runtime_ms.toFixed(2)}</td><td className="px-3 py-2 text-right">{p.avg_score_normalized.toFixed(1)}</td><td className="px-5 py-2 text-right">{p.best_score_normalized.toFixed(1)}</td></tr>))}</tbody>
            </table></div>
            <div className="grid gap-4 md:grid-cols-2">
              <Chart height="h-64" testId="chart-run-history">
                <AreaChart data={history}><CartesianGrid vertical={false} /><XAxis dataKey="run" /><YAxis domain={[0, 100]} width={30} /><Tooltip /><Legend />
                  <Area type="monotone" dataKey="score" name="Score per run (0-100)" stroke={TEAL} strokeWidth={2.5} fill={MINT} fillOpacity={0.2} /></AreaChart>
              </Chart>
              <Chart height="h-64">
                <BarChart data={data.algorithm_performance}><CartesianGrid vertical={false} /><XAxis dataKey="algorithm" /><YAxis width={30} /><Tooltip /><Legend />
                  <Bar dataKey="avg_runtime_ms" name="Avg runtime (ms)" fill={AMBER} radius={[6, 6, 0, 0]} /><Bar dataKey="avg_score_normalized" name="Avg score" fill={TEAL} radius={[6, 6, 0, 0]} /></BarChart>
              </Chart>
            </div>
          </div>
        )}
      </Card>
    </div>
  )
}
