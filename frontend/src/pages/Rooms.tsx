import { useState } from 'react'
import { toApiError } from '../api/client'
import { Api } from '../api/endpoints'
import { useToast } from '../components/Toast'
import { Badge, Button, Card, ConfirmDialog, EmptyState, ErrorState, Field, inputCls, Modal, PageIntro, ProgressBar, SlotPicker, Spinner, StatCard } from '../components/ui'
import { useAsync } from '../hooks/useAsync'
import type { Room, RoomInput, TimeSlot } from '../types'
import { splitList, validateRoom, type Errors } from './formRules'

export default function Rooms() {
  const toast = useToast()
  const data = useAsync(() => Promise.all([Api.rooms(), Api.timeslots(), Api.analytics()]))
  const [editing, setEditing] = useState<Room | 'new' | null>(null)
  const [deleting, setDeleting] = useState<Room | null>(null)
  const [busy, setBusy] = useState(false)

  if (data.error) return <ErrorState error={data.error} onRetry={data.reload} />
  if (!data.data) return <Spinner label="Loading rooms…" />
  const [rooms, slots, summary] = data.data
  const util = new Map(summary.room_utilization.map((u) => [u.room_id, u]))
  const maxCap = Math.max(1, ...rooms.map((r) => r.capacity))

  const doDelete = async () => {
    if (!deleting) return
    setBusy(true)
    try {
      await Api.deleteRoom(deleting.id)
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
      <PageIntro actions={<Button onClick={() => setEditing('new')}>+ New room</Button>}>
        Rooms, their capacity, equipment and availability. Utilization comes from the currently applied schedule.
      </PageIntro>
      <div className="mb-4 grid grid-cols-2 gap-4 lg:grid-cols-3">
        <StatCard label="Rooms" value={rooms.length} />
        <StatCard label="Total seats" tone="slate" value={rooms.reduce((n, r) => n + r.capacity, 0)} />
        <StatCard label="Available room-slots" tone="green" value={summary.totals.total_capacity_cells} />
      </div>
      {rooms.length === 0 ? <EmptyState title="No rooms">Create a room to start scheduling.</EmptyState> : (
        <Card>
          <div className="-mx-5 overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
                <tr><th className="px-5 py-2">Room</th><th className="px-3 py-2">Capacity</th><th className="px-3 py-2">Equipment</th>
                  <th className="px-3 py-2">Available slots</th><th className="px-3 py-2 min-w-40">Slot utilization</th><th className="px-3 py-2">Seat fill</th><th className="px-5 py-2 text-right">Actions</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rooms.map((r) => {
                  const u = util.get(r.id)
                  return (
                    <tr key={r.id} className="hover:bg-slate-50">
                      <td className="px-5 py-3 font-medium text-slate-800">{r.name}</td>
                      <td className="px-3 py-3"><div className="flex items-center gap-2"><span className="w-10 tabular-nums">{r.capacity}</span>
                        <div className="h-2 w-24 rounded bg-slate-100"><div className="h-2 rounded bg-sky-500" style={{ width: `${(100 * r.capacity) / maxCap}%` }} /></div></div></td>
                      <td className="px-3 py-3"><div className="flex flex-wrap gap-1">{r.equipment.map((e) => <Badge key={e}>{e}</Badge>)}</div></td>
                      <td className="px-3 py-3 tabular-nums">{r.availability_slot_ids.length}/{slots.length}</td>
                      <td className="px-3 py-3">{u ? <div><ProgressBar pct={u.slot_utilization_pct} /><div className="mt-1 text-xs text-slate-500">{u.sessions} sessions · {u.slot_utilization_pct}%</div></div> : '—'}</td>
                      <td className="px-3 py-3 tabular-nums">{u && u.sessions ? `${u.avg_seat_fill_pct}%` : '—'}</td>
                      <td className="whitespace-nowrap px-5 py-3 text-right">
                        <Button variant="ghost" onClick={() => setEditing(r)}>Edit</Button>
                        <Button variant="ghost" className="text-rose-600" onClick={() => setDeleting(r)}>Delete</Button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      {editing && <RoomForm initial={editing === 'new' ? null : editing} slots={slots} onClose={() => setEditing(null)}
        onSaved={async (msg) => { toast.success(msg); setEditing(null); await data.reload() }} />}
      <ConfirmDialog open={!!deleting} title="Delete room" busy={busy} onCancel={() => setDeleting(null)} onConfirm={doDelete}
        message={<>Delete <b>{deleting?.name}</b>? Rooms that are assigned to or preferred by sessions cannot be deleted.</>} />
    </div>
  )
}

function RoomForm({ initial, slots, onClose, onSaved }: { initial: Room | null; slots: TimeSlot[]; onClose: () => void; onSaved: (m: string) => void | Promise<void> }) {
  const [name, setName] = useState(initial?.name ?? '')
  const [capacity, setCapacity] = useState<number>(initial?.capacity ?? 50)
  const [equipment, setEquipment] = useState((initial?.equipment ?? []).join(', '))
  const [avail, setAvail] = useState<number[]>(initial?.availability_slot_ids ?? slots.map((s) => s.id))
  const [errors, setErrors] = useState<Errors>({})
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const submit = async () => {
    const body: RoomInput = { name: name.trim(), capacity, equipment: splitList(equipment), availability_slot_ids: avail }
    const errs = validateRoom(body)
    setErrors(errs)
    setFormError('')
    if (Object.keys(errs).length) return
    setSaving(true)
    try {
      if (initial) await Api.updateRoom(initial.id, body)
      else await Api.createRoom(body)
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
    <Modal open title={initial ? `Edit ${initial.name}` : 'New room'} onClose={onClose}
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button onClick={submit} loading={saving}>Save</Button></>}>
      <form className="flex flex-col gap-4" onSubmit={(e) => { e.preventDefault(); void submit() }} noValidate>
        {formError && <div role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{formError}</div>}
        <Field label="Name" htmlFor="r-name" error={errors.name}><input id="r-name" className={inputCls(errors.name)} value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Capacity" htmlFor="r-cap" error={errors.capacity}><input id="r-cap" type="number" min={1} className={inputCls(errors.capacity)} value={Number.isNaN(capacity) ? '' : capacity} onChange={(e) => setCapacity(e.target.valueAsNumber)} /></Field>
        <Field label="Equipment (comma separated)" htmlFor="r-eq" error={errors.equipment}><input id="r-eq" className={inputCls(errors.equipment)} value={equipment} onChange={(e) => setEquipment(e.target.value)} /></Field>
        <Field label="Availability" error={errors.availability_slot_ids}><SlotPicker label="Availability" slots={slots} value={avail} onChange={setAvail} /></Field>
      </form>
    </Modal>
  )
}
