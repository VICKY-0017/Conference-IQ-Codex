import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import Analytics from '../pages/Analytics'
import ScheduleBuilder, { validateLimits } from '../pages/ScheduleBuilder'
import Validation from '../pages/Validation'
import { report, summary } from './fixtures'
import { mockApi } from './mockApi'

describe('Validation page', () => {
  afterEach(() => vi.restoreAllMocks())

  it('runs validation and explains failed checks with their error codes', async () => {
    const calls = mockApi({ 'GET /schedule/runs': () => [], 'POST /validation/run': () => ({ ...report(false), source: 'current' }) })
    render(<MemoryRouter><Validation /></MemoryRouter>)
    await userEvent.click(screen.getByRole('button', { name: 'Run validation' }))
    expect(await screen.findByText('✗ Schedule has issues')).toBeInTheDocument()
    const failed = screen.getByTestId('check-VAL_CAPACITY_EXCEEDED')
    expect(within(failed).getByText('VAL_CAPACITY_EXCEEDED')).toBeInTheDocument()
    await userEvent.click(within(failed).getByRole('button'))
    expect(within(failed).getByText(/expects 30 attendees/)).toBeInTheDocument()
    const passed = screen.getByTestId('check-VAL_ROOM_COLLISION')
    expect(within(passed).getByText('✓')).toBeInTheDocument()
    expect(calls.find((c) => c.method === 'POST')?.url).toBe('/validation/run')
  })
})

describe('Analytics page', () => {
  afterEach(() => vi.restoreAllMocks())

  it('renders charts from the analytics API', async () => {
    mockApi({ 'GET /analytics/summary': () => summary() })
    render(<MemoryRouter><Analytics /></MemoryRouter>)
    expect(await screen.findByTestId('chart-room-utilization')).toBeInTheDocument()
    expect(screen.getByTestId('chart-session-distribution')).toBeInTheDocument()
    expect(screen.getByTestId('chart-preferences')).toBeInTheDocument()
    expect(screen.getByText(/Slot 50% · Room 66.7%/)).toBeInTheDocument()
    expect(screen.getByText('greedy')).toBeInTheDocument()
  })

  it('shows empty states when nothing has been scheduled or run', async () => {
    mockApi({ 'GET /analytics/summary': () => summary({ totals: { sessions: 24, speakers: 12, rooms: 4, timeslots: 6, scheduled: 0, unscheduled: 24, total_capacity_cells: 24 }, algorithm_performance: [] }) })
    render(<MemoryRouter><Analytics /></MemoryRouter>)
    expect(await screen.findByText('No schedule applied')).toBeInTheDocument()
    expect(screen.getByText(/No runs recorded yet/)).toBeInTheDocument()
    expect(screen.queryByTestId('chart-room-utilization')).not.toBeInTheDocument()
  })
})

describe('Schedule Builder', () => {
  afterEach(() => vi.restoreAllMocks())

  it('validates limit inputs', () => {
    expect(validateLimits('', '')).toEqual({})
    expect(validateLimits('0', '')).toHaveProperty('time')
    expect(validateLimits('121', '')).toHaveProperty('time')
    expect(validateLimits('', '1.5')).toHaveProperty('nodes')
    expect(validateLimits('5', '1000')).toEqual({})
  })

  it('generates a schedule via the API and shows the real status returned', async () => {
    const run = { id: 3, algorithm: 'backtracking', dataset: 'primary', status: 'optimal', score_total: 304.48, score_normalized: 81, runtime_ms: 23.2, scheduled_count: 24, unscheduled_count: 0, conflict_count: 0, applied: true, created_at: null,
      stats: { nodes: 1575, backtracks: 10, pruned: 4, solutions: 2, exhausted: true, limit_hit: false, proofs: [] }, unscheduled: [], validation_summary: null,
      score: { total: 304.48, normalized: 81, upper_bound: 376, components: { preferred_slot: 1 } }, validation: report(true), assignments: [] }
    const calls = mockApi({
      'GET /dataset/list': () => [{ name: 'primary', description: 'Primary', expected: 'feasible', sessions: 24, speakers: 12, rooms: 4, timeslots: 6 }],
      'GET /dataset/active': () => ({ dataset: 'primary' }),
      'GET /schedule/runs': () => [],
      'POST /schedule/generate': () => run,
    })
    render(<MemoryRouter><ScheduleBuilder /></MemoryRouter>)
    await userEvent.click(await screen.findByRole('button', { name: 'Generate schedule' }))
    expect(await screen.findByText('Result · run #3 (backtracking)')).toBeInTheDocument()
    expect(screen.getAllByText('optimal').length).toBeGreaterThan(0)
    expect(screen.getByText('1575')).toBeInTheDocument()
    expect(calls.find((c) => c.method === 'POST')?.body).toMatchObject({ algorithm: 'backtracking', apply: true })
  })
})
