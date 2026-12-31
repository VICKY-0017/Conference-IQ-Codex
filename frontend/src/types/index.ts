export interface TimeSlot { id: number; date: string; start_time: string; end_time: string; label: string }
export interface Room { id: number; name: string; capacity: number; equipment: string[]; availability_slot_ids: number[] }
export interface Speaker {
  id: number; name: string; expertise: string[]; max_sessions: number
  availability_slot_ids: number[]; session_ids: number[]
}
export interface SessionRow {
  id: number; title: string; description: string; speaker_id: number; speaker_name: string | null
  estimated_attendance: number; duration_minutes: number; prerequisite_ids: number[]
  preferred_slot_ids: number[]; preferred_room_id: number | null
  assigned_room_id: number | null; assigned_slot_id: number | null; is_scheduled: boolean
}
export interface SessionInput {
  title: string; description: string; speaker_id: number; estimated_attendance: number; duration_minutes: number
  prerequisite_ids: number[]; preferred_slot_ids: number[]; preferred_room_id: number | null
}
export interface SpeakerInput { name: string; expertise: string[]; max_sessions: number; availability_slot_ids: number[] }
export interface RoomInput { name: string; capacity: number; equipment: string[]; availability_slot_ids: number[] }

export type Algorithm = 'greedy' | 'backtracking'
export type RunStatus = 'optimal' | 'feasible' | 'limit_reached' | 'infeasible' | 'partial'

export interface Assignment { session_id: number; room_id: number; slot_id: number }
export interface Unscheduled { session_id: number; reason: string }

export interface ValidationIssue {
  code: string; severity: string; session_ids: number[]; room_id: number | null; slot_id: number | null; message: string
}
export interface ValidationCheck { code: string; name: string; description: string; passed: boolean; issue_count: number }
export interface ValidationSummary {
  total_checks: number; passed: number; failed: number; issue_count: number; conflict_count: number
  missing_count: number; sessions: number; assignments: number
}
export interface ValidationReport {
  valid: boolean; summary: ValidationSummary; checks: ValidationCheck[]; issues: ValidationIssue[]; source?: string
}

export interface ScoreBreakdown {
  total: number; normalized: number; upper_bound: number
  components: Record<string, number>
  metrics?: Record<string, unknown>
}

export interface Run {
  id: number; algorithm: Algorithm; dataset: string; status: RunStatus
  score_total: number; score_normalized: number; runtime_ms: number
  scheduled_count: number; unscheduled_count: number; conflict_count: number; applied: boolean
  created_at: string | null; stats: Record<string, unknown>; unscheduled: Unscheduled[]
  validation_summary: ValidationSummary | null
}
export interface RunDetail extends Run { score: ScoreBreakdown; validation: ValidationReport; assignments: Assignment[] }

export interface CompareRow {
  algorithm: Algorithm; status: RunStatus; feasible: boolean; scheduled_count: number; unscheduled_count: number
  score_total: number; score_normalized: number; runtime_ms: number; conflict_count: number
  stats: Record<string, unknown>; run_id: number; validation_summary: ValidationSummary
}
export interface CompareResult { dataset: string; sessions: number; time_limit_s: number; node_limit: number; rows: CompareRow[] }

export interface CurrentSchedule { assignments: Assignment[]; run: Run | null; validation: ValidationReport }

export interface DatasetInfo {
  name: string; description: string; expected: string; sessions: number; speakers: number; rooms: number; timeslots: number
}

export interface AnalyticsSummary {
  dataset: string
  totals: { sessions: number; speakers: number; rooms: number; timeslots: number; scheduled: number; unscheduled: number; total_capacity_cells: number }
  schedule_status: 'empty' | 'not_scheduled' | 'conflicts' | 'partial' | 'complete'
  optimization_score: ScoreBreakdown
  validation: ValidationSummary
  applied_run: Run | null
  latest_run: Run | null
  room_utilization: { room_id: number; name: string; capacity: number; sessions: number; available_slots: number; slot_utilization_pct: number; avg_seat_fill_pct: number }[]
  sessions_per_slot: { slot_id: number; label: string; date: string; sessions: number; attendance: number }[]
  sessions_per_day: { date: string; sessions: number }[]
  preference_satisfaction: {
    slot_satisfied: number; slot_requested: number; slot_pct: number
    room_satisfied: number; room_requested: number; room_pct: number
    avg_capacity_fit_pct: number; high_attendance_overlap_pairs: number
  }
  algorithm_performance: { algorithm: Algorithm; runs: number; complete_runs: number; avg_runtime_ms: number; avg_score_normalized: number; best_score_normalized: number }[]
  run_history: Run[]
  weights: Record<string, number>
}
