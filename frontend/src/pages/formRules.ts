/** Client-side validation mirroring backend Pydantic rules (backend remains the source of truth). */
import type { RoomInput, SessionInput, SpeakerInput } from '../types'

export type Errors = Record<string, string>

const intIn = (v: number, lo: number, hi: number) => Number.isInteger(v) && v >= lo && v <= hi

export function validateSession(s: SessionInput, selfId?: number): Errors {
  const e: Errors = {}
  if (!s.title.trim()) e.title = 'Title is required'
  else if (s.title.trim().length > 200) e.title = 'Title must be at most 200 characters'
  if (s.description.length > 2000) e.description = 'Description must be at most 2000 characters'
  if (!s.speaker_id) e.speaker_id = 'Choose a speaker'
  if (!intIn(s.estimated_attendance, 1, 100_000)) e.estimated_attendance = 'Attendance must be a whole number from 1 to 100000'
  if (!intIn(s.duration_minutes, 1, 1440)) e.duration_minutes = 'Duration must be 1–1440 minutes'
  if (selfId !== undefined && s.prerequisite_ids.includes(selfId)) e.prerequisite_ids = 'A session cannot be its own prerequisite'
  return e
}

export function validateSpeaker(s: SpeakerInput): Errors {
  const e: Errors = {}
  if (!s.name.trim()) e.name = 'Name is required'
  else if (s.name.trim().length > 100) e.name = 'Name must be at most 100 characters'
  if (!intIn(s.max_sessions, 1, 50)) e.max_sessions = 'Max sessions must be 1–50'
  if (s.expertise.some((x) => x.length > 50)) e.expertise = 'Each expertise item must be at most 50 characters'
  return e
}

export function validateRoom(r: RoomInput): Errors {
  const e: Errors = {}
  if (!r.name.trim()) e.name = 'Name is required'
  else if (r.name.trim().length > 100) e.name = 'Name must be at most 100 characters'
  if (!intIn(r.capacity, 1, 100_000)) e.capacity = 'Capacity must be a whole number from 1 to 100000'
  if (r.equipment.some((x) => x.length > 50)) e.equipment = 'Each equipment item must be at most 50 characters'
  return e
}

export const splitList = (s: string) => s.split(',').map((x) => x.trim()).filter(Boolean)
