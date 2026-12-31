import { useState } from 'react'
import { toApiError } from '../api/client'
import { Api } from '../api/endpoints'
import { useToast } from '../components/Toast'
import { Badge, Button, Card, ConfirmDialog, EmptyState, ErrorState, Field, inputCls, Modal, PageIntro, SlotPicker, Spinner, StatCard } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import type { SessionRow, Speaker, SpeakerInput, TimeSlot } from '../types'
import { splitList, validateSpeaker, type Errors } from './formRules'

export default function Speakers() {
  const toast = useToast()
  const data = useAsync(() => Promise.all([Api.speakers(), Api.timeslots(), Api.sessions(), Api.rooms()]))
  const [search, setSearch] = useState('')
  const [editing, setEditing] = useState<Speaker | 'new' | null>(null)
  const [deleting, setDeleting] = useState<Speaker | null>(null)
  const [busy, setBusy] = useState(false)

  if (data.error) return <ErrorState error={data.error} onRetry={data.reload} />
  if (!data.data) return <Spinner label="Loading speakers…" />
  const [speakers, slots, sessions, rooms] = data.data
  const byId = new Map(sessions.map((s) => [s.id, s]))
  const slotById = new Map(slots.map((s) => [s.id, s]))
  const roomById = new Map(rooms.map((r) => [r.id, r]))
  const needle = search.trim().toLowerCase()
  const shown = speakers.filter((s) => !needle || s.name.toLowerCase().includes(needle) || s.expertise.some((e) => e.toLowerCase().includes(needle)))

  const doDelete = async () => {
    if (!deleting) return
    setBusy(true)
    try {
      await Api.deleteSpeaker(deleting.id)
      toast.success(`Deleted ${deleting.name}`)
      setDeleting(null)
      await data.reload()
    } catch (e) {
      toast.error(toApiError(e).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <PageIntro actions={<Button onClick={() => setEditing('new')}>+ New speaker</Button>}>
        Manage speakers and their availability. Each card lists the speaker's sessions and where the applied schedule
        placed them. Sessions in a slot the speaker is not available for are flagged.
      </PageIntro>
      <div className="mb-4 grid grid-cols-2 gap-4 lg:grid-cols-3">
        <StatCard label="Speakers" value={speakers.length} />
        <StatCard label="Sessions assigned" tone="green" value={sessions.length} />
        <StatCard label="Over session limit" tone="amber" value={speakers.filter((s) => s.session_ids.length > s.max_sessions).length} />
      </div>
      <div className="mb-4 max-w-sm"><Field label="Search" htmlFor="sp-q"><input id="sp-q" className={inputCls()} placeholder="Name or expertise" value={search} onChange={(e) => setSearch(e.target.value)} /></Field></div>
      {shown.length === 0 ? <EmptyState title="No speakers found">Create a speaker or change the search.</EmptyState> : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {shown.map((sp) => {
            const own = sp.session_ids.map((id) => byId.get(id)).filter(Boolean) as SessionRow[]
            const scheduled = own.filter((s) => s.is_scheduled).length
            return (
              <Card key={sp.id} title={<span>{sp.name} <span className="text-xs font-normal text-slate-400">#{sp.id}</span></span>}
                actions={<><Button variant="ghost" onClick={() => setEditing(sp)}>Edit</Button><Button variant="ghost" className="text-rose-600" onClick={() => setDeleting(sp)}>Delete</Button></>}>
                <div className="flex flex-col gap-3 text-sm">
                  <div className="flex flex-wrap gap-1">{sp.expertise.map((e) => <Badge key={e} tone="indigo">{e}</Badge>)}</div>
                  <div className="text-xs text-slate-500">Max sessions: <b>{sp.max_sessions}</b> · assigned {own.length} · scheduled {scheduled}
                    {own.length > sp.max_sessions && <Badge tone="red">over limit</Badge>}</div>
                  <div>
                    <div className="mb-1 text-xs font-medium text-slate-500">Availability</div>
                    <div className="flex flex-wrap gap-1">
                      {slots.map((t) => <span key={t.id} title={t.label}
                        className={`rounded px-1.5 py-0.5 text-[11px] ${sp.availability_slot_ids.includes(t.id) ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-400 line-through'}`}>
                        {t.date.slice(5)} {t.start_time}</span>)}
                    </div>
                  </div>
                  <div>
                    <div className="mb-1 text-xs font-medium text-slate-500">Assigned sessions</div>
                    {own.length === 0 ? <div className="text-xs text-slate-400">None</div> : (
                      <ul className="flex flex-col gap-1">
                        {own.map((s) => {
                          const slot = s.assigned_slot_id ? slotById.get(s.assigned_slot_id) : undefined
                          const unavailable = slot && !sp.availability_slot_ids.includes(slot.id)
                          return (
                            <li key={s.id} className="flex flex-wrap items-center justify-between gap-1 rounded-md bg-slate-50 px-2 py-1 text-xs">
                              <span className="font-medium text-slate-700">#{s.id} {s.title}</span>
                              {slot ? <span className={unavailable ? 'text-rose-600' : 'text-slate-500'}>
                                {slot.label} · {roomById.get(s.assigned_room_id!)?.name}{unavailable && ' (unavailable!)'}</span>
                                : <Badge tone="amber">unscheduled</Badge>}
                            </li>
                          )
                        })}
                      </ul>
                    )}
                  </div>
                </div>
              </Card>
            )
          })}
        </div>
      )}
      {editing && <SpeakerForm initial={editing === 'new' ? null : editing} slots={slots} onClose={() => setEditing(null)}
        onSaved={async (msg) => { toast.success(msg); setEditing(null); await data.reload() }} />}
      <ConfirmDialog open={!!deleting} title="Delete speaker" busy={busy} onCancel={() => setDeleting(null)} onConfirm={doDelete}
        message={<>Delete <b>{deleting?.name}</b>? Speakers who still present sessions cannot be deleted.</>} />
    </div>
  )
}

export function SpeakerForm({ initial, slots, onClose, onSaved }: { initial: Speaker | null; slots: TimeSlot[]; onClose: () => void; onSaved: (m: string) => void | Promise<void> }) {
  const [name, setName] = useState(initial?.name ?? '')
  const [expertise, setExpertise] = useState((initial?.expertise ?? []).join(', '))
  const [maxSessions, setMax] = useState<number>(initial?.max_sessions ?? 2)
  const [avail, setAvail] = useState<number[]>(initial?.availability_slot_ids ?? slots.map((s) => s.id))
  const [errors, setErrors] = useState<Errors>({})
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const submit = async () => {
    const body: SpeakerInput = { name: name.trim(), expertise: splitList(expertise), max_sessions: maxSessions, availability_slot_ids: avail }
    const errs = validateSpeaker(body)
    setErrors(errs)
    setFormError('')
    if (Object.keys(errs).length) return
    setSaving(true)
    try {
      if (initial) await Api.updateSpeaker(initial.id, body)
      else await Api.createSpeaker(body)
      await onSaved(initial ? `Saved ${body.name}` : `Created ${body.name}`)
    } catch (e) {
      const err = toApiError(e)
      setErrors(err.fieldErrors)
      setFormError(err.message)
    } finally {
      setSaving(false)
    }
  }
  return (
    <Modal open title={initial ? `Edit ${initial.name}` : 'New speaker'} onClose={onClose}
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button onClick={submit} loading={saving}>Save</Button></>}>
      <form className="flex flex-col gap-4" onSubmit={(e) => { e.preventDefault(); void submit() }} noValidate>
        {formError && <div role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{formError}</div>}
        <Field label="Name" htmlFor="sp-name" error={errors.name}><input id="sp-name" className={inputCls(errors.name)} value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Expertise (comma separated)" htmlFor="sp-exp" error={errors.expertise}><input id="sp-exp" className={inputCls(errors.expertise)} value={expertise} onChange={(e) => setExpertise(e.target.value)} /></Field>
        <Field label="Maximum sessions" htmlFor="sp-max" error={errors.max_sessions}><input id="sp-max" type="number" min={1} max={50} className={inputCls(errors.max_sessions)} value={Number.isNaN(maxSessions) ? '' : maxSessions} onChange={(e) => setMax(e.target.valueAsNumber)} /></Field>
        <Field label="Availability" error={errors.availability_slot_ids}><SlotPicker label="Availability" slots={slots} value={avail} onChange={setAvail} /></Field>
      </form>
    </Modal>
  )
}
