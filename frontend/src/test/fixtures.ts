import type { AnalyticsSummary, Room, SessionRow, Speaker, TimeSlot, ValidationReport } from '../types'

export const slots: TimeSlot[] = [
  { id: 1, date: '2025-03-10', start_time: '09:00', end_time: '10:30', label: '2025-03-10 09:00-10:30' },
  { id: 2, date: '2025-03-10', start_time: '11:00', end_time: '12:30', label: '2025-03-10 11:00-12:30' },
  { id: 3, date: '2025-03-11', start_time: '09:00', end_time: '10:30', label: '2025-03-11 09:00-10:30' },
]
export const rooms: Room[] = [
  { id: 1, name: 'Hall', capacity: 100, equipment: ['projector'], availability_slot_ids: [1, 2, 3] },
  { id: 2, name: 'Lab', capacity: 40, equipment: [], availability_slot_ids: [1, 2] },
]
export const speakers: Speaker[] = [
  { id: 1, name: 'Ada Lovelace', expertise: ['math'], max_sessions: 2, availability_slot_ids: [1, 2, 3], session_ids: [1, 3] },
  { id: 2, name: 'Alan Turing', expertise: ['cs'], max_sessions: 2, availability_slot_ids: [2, 3], session_ids: [2] },
]
const base = { description: '', prerequisite_ids: [] as number[], preferred_slot_ids: [] as number[], preferred_room_id: null }
export const sessions: SessionRow[] = [
  { ...base, id: 1, title: 'Intro to Graphs', speaker_id: 1, speaker_name: 'Ada Lovelace', estimated_attendance: 80, duration_minutes: 60, assigned_room_id: 1, assigned_slot_id: 1, is_scheduled: true },
  { ...base, id: 2, title: 'Advanced Graphs', speaker_id: 2, speaker_name: 'Alan Turing', estimated_attendance: 30, duration_minutes: 90, prerequisite_ids: [1], assigned_room_id: 2, assigned_slot_id: 2, is_scheduled: true },
  { ...base, id: 3, title: 'Workshop', speaker_id: 1, speaker_name: 'Ada Lovelace', estimated_attendance: 20, duration_minutes: 45, assigned_room_id: null, assigned_slot_id: null, is_scheduled: false },
]

export function report(valid: boolean): ValidationReport {
  const checks = ['VAL_MISSING_SESSION', 'VAL_ROOM_COLLISION', 'VAL_CAPACITY_EXCEEDED'].map((code) => ({
    code, name: code.replace('VAL_', ''), description: `${code} description`, passed: valid || code === 'VAL_ROOM_COLLISION', issue_count: valid || code === 'VAL_ROOM_COLLISION' ? 0 : 1,
  }))
  return {
    valid,
    summary: { total_checks: 3, passed: checks.filter((c) => c.passed).length, failed: checks.filter((c) => !c.passed).length, issue_count: valid ? 0 : 2, conflict_count: valid ? 0 : 1, missing_count: valid ? 0 : 1, sessions: 3, assignments: 2 },
    checks,
    issues: valid ? [] : [
      { code: 'VAL_MISSING_SESSION', severity: 'error', session_ids: [3], room_id: null, slot_id: null, message: "Session 'Workshop' (#3) is not scheduled." },
      { code: 'VAL_CAPACITY_EXCEEDED', severity: 'error', session_ids: [2], room_id: 2, slot_id: 2, message: "Session 'Advanced Graphs' (#2) expects 30 attendees but room 'Lab' holds 20." },
    ],
  }
}

export function summary(overrides: Partial<AnalyticsSummary> = {}): AnalyticsSummary {
  return {
    dataset: 'primary',
    totals: { sessions: 24, speakers: 12, rooms: 4, timeslots: 6, scheduled: 22, unscheduled: 2, total_capacity_cells: 24 },
    schedule_status: 'partial',
    optimization_score: { total: 277.6, normalized: 73.8, upper_bound: 376.1, components: { preferred_slot: 120, preferred_room: 40, capacity_fit: 117.6, high_attendance_overlap_penalty: 0, room_balance_penalty: 0 } },
    validation: { total_checks: 13, passed: 12, failed: 1, issue_count: 2, conflict_count: 0, missing_count: 2, sessions: 24, assignments: 22 },
    applied_run: null,
    latest_run: { id: 7, algorithm: 'greedy', dataset: 'primary', status: 'partial', score_total: 277.6, score_normalized: 73.8, runtime_ms: 1.9, scheduled_count: 22, unscheduled_count: 2, conflict_count: 0, applied: true, created_at: null, stats: {}, unscheduled: [], validation_summary: null },
    room_utilization: [{ room_id: 1, name: 'Seminar Room A', capacity: 40, sessions: 6, available_slots: 6, slot_utilization_pct: 100, avg_seat_fill_pct: 71.2 }],
    sessions_per_slot: [{ slot_id: 1, label: '2025-03-10 09:00-10:30', date: '2025-03-10', sessions: 4, attendance: 300 }],
    sessions_per_day: [{ date: '2025-03-10', sessions: 11 }, { date: '2025-03-11', sessions: 11 }],
    preference_satisfaction: { slot_satisfied: 12, slot_requested: 24, slot_pct: 50, room_satisfied: 8, room_requested: 12, room_pct: 66.7, avg_capacity_fit_pct: 63.4, high_attendance_overlap_pairs: 1 },
    algorithm_performance: [{ algorithm: 'greedy', runs: 1, complete_runs: 0, avg_runtime_ms: 1.9, avg_score_normalized: 73.8, best_score_normalized: 73.8 }],
    run_history: [],
    weights: {},
    ...overrides,
  }
}
