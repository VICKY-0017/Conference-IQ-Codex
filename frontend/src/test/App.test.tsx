import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App'
import { summary } from './fixtures'
import { mockApi } from './mockApi'

describe('App shell', () => {
  afterEach(() => vi.restoreAllMocks())

  it('renders navigation with all eight pages', async () => {
    mockApi({ 'GET /analytics/summary': () => summary() })
    render(<MemoryRouter><App /></MemoryRouter>)
    for (const label of ['Dashboard', 'Sessions', 'Speakers', 'Rooms', 'Schedule Builder', 'Timetable', 'Validation', 'Analytics']) {
      expect(screen.getAllByRole('link', { name: new RegExp(label) }).length).toBeGreaterThan(0)
    }
    expect(await screen.findByText('Total sessions')).toBeInTheDocument()
  })
})
