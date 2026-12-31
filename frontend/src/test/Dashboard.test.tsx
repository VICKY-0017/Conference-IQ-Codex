import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import Dashboard from '../pages/Dashboard'
import { summary } from './fixtures'
import { mockApi, networkDown } from './mockApi'

const renderPage = () => render(<MemoryRouter><Dashboard /></MemoryRouter>)

describe('Dashboard', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows a loading state, then metrics from the API (nothing hardcoded)', async () => {
    mockApi({ 'GET /analytics/summary': () => summary({ totals: { sessions: 17, speakers: 9, rooms: 3, timeslots: 5, scheduled: 15, unscheduled: 2, total_capacity_cells: 15 } }) })
    renderPage()
    expect(screen.getByRole('status')).toHaveTextContent(/loading/i)
    expect(await screen.findByText('17')).toBeInTheDocument()
    expect(screen.getByText('9')).toBeInTheDocument()
    expect(screen.getByText('raw 277.60 / bound 376.10')).toBeInTheDocument()
    expect(screen.getAllByText('73.8').length).toBe(2) // score card + latest run
    expect(screen.getByText('Partially scheduled')).toBeInTheDocument()
    expect(screen.getByText('Seminar Room A')).toBeInTheDocument()
  })

  it('shows an error state with retry when the API is unreachable', async () => {
    networkDown()
    renderPage()
    expect(await screen.findByRole('alert')).toHaveTextContent(/cannot reach the conferenceiq api/i)
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })

  it('shows an empty state when there are no sessions', async () => {
    mockApi({ 'GET /analytics/summary': () => summary({ dataset: 'empty', schedule_status: 'empty', totals: { sessions: 0, speakers: 0, rooms: 0, timeslots: 0, scheduled: 0, unscheduled: 0, total_capacity_cells: 0 } }) })
    renderPage()
    expect(await screen.findByText('No sessions yet')).toBeInTheDocument()
  })
})
