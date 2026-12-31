import { useEffect, useMemo, useState } from 'react'
import { toApiError } from '../api/client'
import { Api, type SessionFilters } from '../api/endpoints'
import { useToast } from '../components/Toast'
import {
  Badge, Button, Card, ConfirmDialog, EmptyState, ErrorState, Field, inputCls, Modal, PageIntro, SlotPicker, Spinner, StatCard,
} from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import type { Room, SessionInput, SessionRow, Speaker, TimeSlot } from '../types'
import { validateSession, type Errors } from './formRules'

const EMPTY: SessionInput = {
  title: '', description: '', speaker_id: 0, estimated_attendance: 50, duration_minutes: 60,
  prerequisite_ids: [], preferred_slot_ids: [], preferred_room_id: null,
}

function useDebounced<T>(v: T, ms = 300): T {
  const [d, setD] = useState(v)
  useEffect(() => {
    const t = setTimeout(() => setD(v), ms)
    return () => clearTimeout(t)
  }, [v, ms])
  return d
}

export default function Sessions() {
  const toast = useToast()
  const [q, setQ] = useState('')
  const [speakerId, setSpeakerId] = useState('')
  const [status, setStatus] = useState('')
  const [minAtt, setMinAtt] = useState('')
  const dq = useDebounced(q)
  const dMin = useDebounced(minAtt)

  const filters: SessionFilters = useMemo(() => ({
    q: dq || undefined,
    speaker_id: speakerId ? Number(speakerId) : undefined,
    status: (status || undefined) as SessionFilters['status'],
    min_attendance: dMin && Number(dMin) >= 0 ? Number(dMin) : undefined,
  }), [dq, speakerId, status, dMin])

  const list = useAsync(() => Api.sessions(filters), [filters])
  const refs = useAsync(() => Promise.all([Api.speakers(), Api.rooms(), Api.timeslots(), Api.sessions()]))
  const [editing, setEditing] = useState<SessionRow | 'new' | null>(null)
  const [deleting, setDeleting] = useState<SessionRow | null>(null)
  const [busy, setBusy] = useState(false)

  const [speakers, rooms, slots, allSessions] = refs.data ?? [[], [], [], []] as [Speaker[], Room[], TimeSlot[], SessionRow[]]
  const roomName = (id: number | null) => rooms.find((r) => r.id === id)?.name ?? '—'
  const slotLabel = (id: number | null) => slots.find((s) => s.id === id)?.label ?? '—'

  const refresh = async () => { await Promise.all([list.reload(), refs.reload()]) }

  const doDelete = async () => {
    if (!deleting) return
    setBusy(true)
    try {
      await Api.deleteSession(deleting.id)
      toast.success(`Deleted “${deleting.title}”`)
      setDeleting(null)
      await refresh()
    } catch (e) {
      toast.error(toApiError(e).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <PageIntro actions={<Button onClick={() => setEditing('new')} disabled={!speakers.length}>+ New session</Button>}>
        Create, edit and delete sessions. Changes are saved to the database immediately; an applied schedule is kept
        and re-checked by the validator, so edits that break it show up as conflicts.
      </PageIntro>

      {allSessions.length > 0 && (
        <div className="mb-4 grid grid-cols-2 gap-4 lg:grid-cols-4">
          <StatCard label="Sessions" value={allSessions.length} />
          <StatCard label="Placed" tone="green" value={allSessions.filter((s) => s.is_scheduled).length} />
          <StatCard label="With prerequisites" value={allSessions.filter((s) => s.prerequisite_ids.length).length} />
          <StatCard label="Expected attendance" tone="slate" value={allSessions.reduce((n, s) => n + s.estimated_attendance, 0).toLocaleString()} />
        </div>
      )}
      <Card>
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Search" htmlFor="s-q"><input id="s-q" className={inputCls()} placeholder="Title or description" value={q} onChange={(e) => setQ(e.target.value)} /></Field>
          <Field label="Speaker" htmlFor="s-sp">
            <select id="s-sp" className={inputCls()} value={speakerId} onChange={(e) => setSpeakerId(e.target.value)}>
              <option value="">All speakers</option>
              {speakers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </Field>
          <Field label="Status" htmlFor="s-st">
            <select id="s-st" className={inputCls()} value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">All</option><option value="scheduled">Scheduled</option><option value="unscheduled">Unscheduled</option>
            </select>
          </Field>
          <Field label="Min. attendance" htmlFor="s-min"><input id="s-min" type="number" min={0} className={inputCls()} value={minAtt} onChange={(e) => setMinAtt(e.target.value)} /></Field>
        </div>

        {list.error ? <ErrorState error={list.error} onRetry={list.reload} />
          : list.loading && !list.data ? <Spinner label="Loading sessions…" />
          : !list.data?.length ? <EmptyState title="No sessions match">Adjust the filters or create a new session.</EmptyState>
          : (
            <div className="-mx-5 overflow-x-auto">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-2">#</th><th className="px-3 py-2">Title</th><th className="px-3 py-2">Speaker</th>
                    <th className="px-3 py-2 text-right">Attend.</th><th className="px-3 py-2 text-right">Min</th>
                    <th className="px-3 py-2">Prereqs</th><th className="px-3 py-2">Assigned</th><th className="px-5 py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {list.data.map((s) => (
                    <tr key={s.id} className="hover:bg-slate-50">
                      <td className="px-5 py-2 text-slate-400">{s.id}</td>
                      <td className="px-3 py-2"><div className="font-medium text-slate-800">{s.title}</div>
                        {s.preferred_room_id && <div className="text-xs text-slate-400">prefers {roomName(s.preferred_room_id)}</div>}</td>
                      <td className="px-3 py-2">{s.speaker_name}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{s.estimated_attendance}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{s.duration_minutes}</td>
                      <td className="px-3 py-2">{s.prerequisite_ids.length ? s.prerequisite_ids.map((p) => <Badge key={p}>#{p}</Badge>) : <span className="text-slate-300">—</span>}</td>
                      <td className="px-3 py-2">{s.is_scheduled
                        ? <div><div>{roomName(s.assigned_room_id)}</div><div className="text-xs text-slate-500">{slotLabel(s.assigned_slot_id)}</div></div>
                        : <Badge tone="amber">unscheduled</Badge>}</td>
                      <td className="whitespace-nowrap px-5 py-2 text-right">
                        <Button variant="ghost" onClick={() => setEditing(s)}>Edit</Button>
                        <Button variant="ghost" className="text-rose-600" onClick={() => setDeleting(s)}>Delete</Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        {list.data && <div className="mt-3 text-xs text-slate-400">{list.data.length} session(s)</div>}
      </Card>

      {editing && (
        <SessionForm
          initial={editing === 'new' ? null : editing}
          speakers={speakers} rooms={rooms} slots={slots} sessions={allSessions}
          onClose={() => setEditing(null)}
          onSaved={async (msg) => { toast.success(msg); setEditing(null); await refresh() }}
        />
      )}
      <ConfirmDialog open={!!deleting} title="Delete session" busy={busy} onCancel={() => setDeleting(null)} onConfirm={doDelete}
        message={<>Delete <b>{deleting?.title}</b>? This cannot be undone.</>} />
    </div>
  )
}

export function SessionForm({ initial, speakers, rooms, slots, sessions, onClose, onSaved }: {
  initial: SessionRow | null; speakers: Speaker[]; rooms: Room[]; slots: TimeSlot[]; sessions: SessionRow[]
  onClose: () => void; onSaved: (msg: string) => void | Promise<void>
}) {
  const [v, setV] = useState<SessionInput>(() => initial ? {
    title: initial.title, description: initial.description, speaker_id: initial.speaker_id,
    estimated_attendance: initial.estimated_attendance, duration_minutes: initial.duration_minutes,
    prerequisite_ids: initial.prerequisite_ids, preferred_slot_ids: initial.preferred_slot_ids,
    preferred_room_id: initial.preferred_room_id,
  } : { ...EMPTY, speaker_id: speakers[0]?.id ?? 0 })
  const [errors, setErrors] = useState<Errors>({})
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)
  const set = <K extends keyof SessionInput>(k: K, val: SessionInput[K]) => setV((x) => ({ ...x, [k]: val }))

  const submit = async () => {
    const errs = validateSession(v, initial?.id)
    setErrors(errs)
    setFormError('')
    if (Object.keys(errs).length) return
    setSaving(true)
    try {
      const body = { ...v, title: v.title.trim() }
      if (initial) await Api.updateSession(initial.id, body)
      else await Api.createSession(body)
      await onSaved(initial ? `Saved “${body.title}”` : `Created “${body.title}”`)
    } catch (e) {
      const err = toApiError(e)
      setErrors(err.fieldErrors)
      setFormError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const others = sessions.filter((s) => s.id !== initial?.id)
  return (
    <Modal open wide title={initial ? `Edit session #${initial.id}` : 'New session'} onClose={onClose}
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button onClick={submit} loading={saving}>Save</Button></>}>
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); void submit() }} noValidate>
        {formError && <div role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700 sm:col-span-2">{formError}</div>}
        <div className="sm:col-span-2"><Field label="Title" htmlFor="f-title" error={errors.title}>
          <input id="f-title" className={inputCls(errors.title)} value={v.title} onChange={(e) => set('title', e.target.value)} maxLength={250} /></Field></div>
        <div className="sm:col-span-2"><Field label="Description" htmlFor="f-desc" error={errors.description}>
          <textarea id="f-desc" rows={2} className={inputCls(errors.description)} value={v.description} onChange={(e) => set('description', e.target.value)} /></Field></div>
        <Field label="Speaker" htmlFor="f-sp" error={errors.speaker_id}>
          <select id="f-sp" className={inputCls(errors.speaker_id)} value={v.speaker_id} onChange={(e) => set('speaker_id', Number(e.target.value))}>
            <option value={0}>Select…</option>
            {speakers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select></Field>
        <Field label="Preferred room (optional)" htmlFor="f-room" error={errors.preferred_room_id}>
          <select id="f-room" className={inputCls(errors.preferred_room_id)} value={v.preferred_room_id ?? ''} onChange={(e) => set('preferred_room_id', e.target.value ? Number(e.target.value) : null)}>
            <option value="">No preference</option>
            {rooms.map((r) => <option key={r.id} value={r.id}>{r.name} ({r.capacity})</option>)}
          </select></Field>
        <Field label="Estimated attendance" htmlFor="f-att" error={errors.estimated_attendance}>
          <input id="f-att" type="number" min={1} className={inputCls(errors.estimated_attendance)} value={Number.isNaN(v.estimated_attendance) ? '' : v.estimated_attendance} onChange={(e) => set('estimated_attendance', e.target.valueAsNumber)} /></Field>
        <Field label="Duration (minutes)" htmlFor="f-dur" error={errors.duration_minutes}>
          <input id="f-dur" type="number" min={1} max={1440} className={inputCls(errors.duration_minutes)} value={Number.isNaN(v.duration_minutes) ? '' : v.duration_minutes} onChange={(e) => set('duration_minutes', e.target.valueAsNumber)} /></Field>
        <div className="sm:col-span-2"><Field label="Preferred time slots" error={errors.preferred_slot_ids}>
          <SlotPicker label="Preferred time slots" slots={slots} value={v.preferred_slot_ids} onChange={(ids) => set('preferred_slot_ids', ids)} /></Field></div>
        <div className="sm:col-span-2"><Field label="Prerequisite sessions" error={errors.prerequisite_ids} hint="These must finish before this session starts.">
          <div className="grid max-h-40 gap-1 overflow-y-auto rounded-lg border border-slate-200 p-2 sm:grid-cols-2">
            {others.length === 0 && <span className="text-xs text-slate-400">No other sessions.</span>}
            {others.map((s) => (
              <label key={s.id} className="flex items-center gap-2 text-xs text-slate-700">
                <input type="checkbox" checked={v.prerequisite_ids.includes(s.id)}
                  onChange={(e) => set('prerequisite_ids', e.target.checked ? [...v.prerequisite_ids, s.id].sort((a, b) => a - b) : v.prerequisite_ids.filter((x) => x !== s.id))} />
                #{s.id} {s.title}
              </label>
            ))}
          </div></Field></div>
      </form>
    </Modal>
  )
}
