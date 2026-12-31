import { track } from '../components/activity'
import { api, download } from './client'
import type {
  AnalyticsSummary, Algorithm, Assignment, CompareResult, CurrentSchedule, DatasetInfo, Room, RoomInput, Run,
  RunDetail, SessionInput, SessionRow, Speaker, SpeakerInput, TimeSlot, ValidationReport,
} from '../types'

export interface SessionFilters {
  q?: string; speaker_id?: number; room_id?: number; slot_id?: number
  status?: 'scheduled' | 'unscheduled'; min_attendance?: number
}

export const Api = {
  health: () => api.get<{ status: string }>('/health'),

  sessions: (f: SessionFilters = {}) => api.get<SessionRow[]>('/sessions', f),
  createSession: (b: SessionInput) => api.post<SessionRow>('/sessions', b),
  updateSession: (id: number, b: SessionInput) => api.put<SessionRow>(`/sessions/${id}`, b),
  deleteSession: (id: number) => api.del<{ deleted: number }>(`/sessions/${id}`),

  speakers: () => api.get<Speaker[]>('/speakers'),
  createSpeaker: (b: SpeakerInput) => api.post<Speaker>('/speakers', b),
  updateSpeaker: (id: number, b: SpeakerInput) => api.put<Speaker>(`/speakers/${id}`, b),
  deleteSpeaker: (id: number) => api.del<{ deleted: number }>(`/speakers/${id}`),

  rooms: () => api.get<Room[]>('/rooms'),
  createRoom: (b: RoomInput) => api.post<Room>('/rooms', b),
  updateRoom: (id: number, b: RoomInput) => api.put<Room>(`/rooms/${id}`, b),
  deleteRoom: (id: number) => api.del<{ deleted: number }>(`/rooms/${id}`),

  timeslots: () => api.get<TimeSlot[]>('/timeslots'),

  generate: (b: { algorithm: Algorithm; apply: boolean; time_limit_s?: number; node_limit?: number }) =>
    track([b.algorithm, 'validator'], () => api.post<RunDetail>('/schedule/generate', b)),
  compare: (b: { time_limit_s?: number; node_limit?: number }) => track(['greedy', 'backtracking', 'validator'], () => api.post<CompareResult>('/schedule/compare', b)),
  runs: () => api.get<Run[]>('/schedule/runs'),
  run: (id: number) => api.get<RunDetail>(`/schedule/runs/${id}`),
  applyRun: (id: number) => api.post<RunDetail>(`/schedule/runs/${id}/apply`),
  current: () => api.get<CurrentSchedule>('/schedule/current'),
  clearSchedule: () => api.post<{ cleared: boolean }>('/schedule/clear'),

  validate: (b: { assignments?: Assignment[]; run_id?: number } = {}) => track(['validator'], () => api.post<ValidationReport>('/validation/run', b)),

  analytics: () => api.get<AnalyticsSummary>('/analytics/summary'),

  datasets: () => api.get<DatasetInfo[]>('/dataset/list'),
  activeDataset: () => api.get<{ dataset: string }>('/dataset/active'),
  resetDataset: (dataset: string) => api.post<DatasetInfo & { dataset: string }>('/dataset/reset', { dataset }),

  exportCsv: () => download('/export/csv', 'conferenceiq-schedule.csv'),
  exportJson: () => download('/export/json', 'conferenceiq-schedule.json'),
}
