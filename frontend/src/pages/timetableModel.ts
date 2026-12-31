import type { Assignment, Room, SessionRow, TimeSlot, ValidationIssue } from '../types'

export interface Cell { roomId: number; slotId: number; sessions: SessionRow[] }

/** cells[roomId][slotId] -> sessions placed there (more than one means a room collision). */
export function buildGrid(rooms: Room[], slots: TimeSlot[], sessions: SessionRow[], assignments: Assignment[]) {
  const byId = new Map(sessions.map((s) => [s.id, s]))
  const cells = new Map<string, Cell>()
  for (const r of rooms) for (const t of slots) cells.set(`${r.id}:${t.id}`, { roomId: r.id, slotId: t.id, sessions: [] })
  const placed = new Set<number>()
  for (const a of assignments) {
    const cell = cells.get(`${a.room_id}:${a.slot_id}`)
    const s = byId.get(a.session_id)
    if (cell && s) { cell.sessions.push(s); placed.add(s.id) }
  }
  const unscheduled = sessions.filter((s) => !placed.has(s.id))
  return { get: (roomId: number, slotId: number) => cells.get(`${roomId}:${slotId}`)!, unscheduled }
}

export function groupSlotsByDay(slots: TimeSlot[]): { date: string; slots: TimeSlot[] }[] {
  const days = new Map<string, TimeSlot[]>()
  for (const s of [...slots].sort((a, b) => (a.date + a.start_time).localeCompare(b.date + b.start_time))) {
    if (!days.has(s.date)) days.set(s.date, [])
    days.get(s.date)!.push(s)
  }
  return [...days.entries()].map(([date, ss]) => ({ date, slots: ss }))
}

/** session id -> validator issues (missing-session issues excluded; they are shown in the unscheduled list). */
export function conflictsBySession(issues: ValidationIssue[]): Map<number, ValidationIssue[]> {
  const m = new Map<number, ValidationIssue[]>()
  for (const i of issues) {
    if (i.code === 'VAL_MISSING_SESSION') continue
    for (const sid of i.session_ids) {
      if (!m.has(sid)) m.set(sid, [])
      m.get(sid)!.push(i)
    }
  }
  return m
}
