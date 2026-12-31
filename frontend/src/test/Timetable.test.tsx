import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import Timetable from '../pages/Timetable'
import { buildGrid, conflictsBySession, groupSlotsByDay } from '../pages/timetableModel'
import { report, rooms, sessions, slots, speakers } from './fixtures'
import { mockApi } from './mockApi'

const assignments = [{ session_id: 1, room_id: 1, slot_id: 1 }, { session_id: 2, room_id: 2, slot_id: 2 }]

describe('timetable model', () => {
  it('places sessions in the correct room/slot cells and lists the rest as unscheduled', () => {
    const g = buildGrid(rooms, slots, sessions, assignments)
    expect(g.get(1, 1).sessions.map((s) => s.id)).toEqual([1])
    expect(g.get(2, 2).sessions.map((s) => s.id)).toEqual([2])
    expect(g.get(1, 2).sessions).toEqual([])
    expect(g.unscheduled.map((s) => s.id)).toEqual([3])
    expect(groupSlotsByDay(slots).map((d) => [d.date, d.slots.length])).toEqual([['2025-03-10', 2], ['2025-03-11', 1]])
    expect([...conflictsBySession(report(false).issues).keys()]).toEqual([2])
  })
})

describe('Timetable page', () => {
  afterEach(() => vi.restoreAllMocks())

  it('renders rooms as rows, slots as columns and highlights validator conflicts', async () => {
    mockApi({
      'GET /schedule/current': () => ({ assignments, run: null, validation: report(false) }),
      'GET /sessions': () => sessions,
      'GET /rooms': () => rooms,
      'GET /timeslots': () => slots,
      'GET /speakers': () => speakers,
    })
    render(<MemoryRouter><Timetable /></MemoryRouter>)
    const cell11 = await screen.findByTestId('cell-1-1')
    expect(within(cell11).getByText('Intro to Graphs')).toBeInTheDocument()
    expect(within(cell11).getByRole('button')).toHaveAttribute('data-conflict', 'false')
    const cell22 = screen.getByTestId('cell-2-2')
    expect(within(cell22).getByRole('button')).toHaveAttribute('data-conflict', 'true')
    expect(within(cell22).getByText(/CAPACITY_EXCEEDED/)).toBeInTheDocument()
    expect(within(screen.getByTestId('cell-2-3')).getByText('unavailable')).toBeInTheDocument()
    expect(screen.getByText('Unscheduled sessions (1)')).toBeInTheDocument()
    expect(screen.getByText('1 conflict(s)')).toBeInTheDocument()
  })
})
