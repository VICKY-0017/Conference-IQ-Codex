import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import Sessions from '../pages/Sessions'
import { validateSession } from '../pages/formRules'
import type { SessionInput, SessionRow } from '../types'
import { rooms, sessions, slots, speakers } from './fixtures'
import { HttpFail, mockApi } from './mockApi'

function setup(extra = {}) {
  let rows: SessionRow[] = [...sessions]
  const calls = mockApi({
    'GET /sessions': ({ params }) => {
      const q = String(params?.q ?? '').toLowerCase()
      const sp = params?.speaker_id
      return rows.filter((s) => (!q || s.title.toLowerCase().includes(q)) && (!sp || s.speaker_id === sp))
    },
    'GET /speakers': () => speakers,
    'GET /rooms': () => rooms,
    'GET /timeslots': () => slots,
    'POST /sessions': ({ body }) => {
      const b = body as SessionInput
      const row: SessionRow = { ...b, id: 99, speaker_name: 'Ada Lovelace', assigned_room_id: null, assigned_slot_id: null, is_scheduled: false }
      rows = [...rows, row]
      return row
    },
    ...extra,
  })
  render(<MemoryRouter><Sessions /></MemoryRouter>)
  return calls
}

describe('Sessions page', () => {
  afterEach(() => vi.restoreAllMocks())

  it('lists sessions and filters by search text through the API', async () => {
    const calls = setup()
    expect(await screen.findByText('Intro to Graphs')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Search'), 'workshop')
    await waitFor(() => expect(screen.queryByText('Intro to Graphs')).not.toBeInTheDocument())
    expect(screen.getByText('Workshop')).toBeInTheDocument()
    expect(calls.some((c) => c.url === '/sessions' && c.params?.q === 'workshop')).toBe(true)
  })

  it('filters by speaker', async () => {
    setup()
    await screen.findByText('Intro to Graphs')
    await userEvent.selectOptions(screen.getByLabelText('Speaker'), '2')
    await waitFor(() => expect(screen.queryByText('Workshop')).not.toBeInTheDocument())
    expect(screen.getByText('Advanced Graphs')).toBeInTheDocument()
  })

  it('validates the form client-side and does not call the API with invalid input', async () => {
    const calls = setup()
    await screen.findByText('Intro to Graphs')
    await userEvent.click(screen.getByRole('button', { name: '+ New session' }))
    const dialog = screen.getByRole('dialog')
    await userEvent.clear(within(dialog).getByLabelText('Duration (minutes)'))
    await userEvent.type(within(dialog).getByLabelText('Duration (minutes)'), '2000')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save' }))
    expect(within(dialog).getByText('Title is required')).toBeInTheDocument()
    expect(within(dialog).getByText('Duration must be 1–1440 minutes')).toBeInTheDocument()
    expect(calls.some((c) => c.method === 'POST')).toBe(false)
  })

  it('creates a session and refreshes the list', async () => {
    const calls = setup()
    await screen.findByText('Intro to Graphs')
    await userEvent.click(screen.getByRole('button', { name: '+ New session' }))
    const dialog = screen.getByRole('dialog')
    await userEvent.type(within(dialog).getByLabelText('Title'), 'Brand New Talk')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save' }))
    expect(await screen.findByText('Brand New Talk')).toBeInTheDocument()
    const post = calls.find((c) => c.method === 'POST')!
    expect(post.body).toMatchObject({ title: 'Brand New Talk', speaker_id: 1, duration_minutes: 60 })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('shows server-side field errors on the form', async () => {
    setup({ 'POST /sessions': () => { throw new HttpFail(422, 'VALIDATION_ERROR', 'Unknown prerequisite session id(s): [7]', [{ field: 'prerequisite_ids', message: 'unknown prerequisite' }]) } })
    await screen.findByText('Intro to Graphs')
    await userEvent.click(screen.getByRole('button', { name: '+ New session' }))
    const dialog = screen.getByRole('dialog')
    await userEvent.type(within(dialog).getByLabelText('Title'), 'X')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save' }))
    expect(await within(dialog).findByText('unknown prerequisite')).toBeInTheDocument()
    expect(within(dialog).getByText(/Unknown prerequisite session id/)).toBeInTheDocument()
  })

  it('validateSession mirrors server bounds', () => {
    const ok: SessionInput = { title: 'T', description: '', speaker_id: 1, estimated_attendance: 1, duration_minutes: 1440, prerequisite_ids: [], preferred_slot_ids: [], preferred_room_id: null }
    expect(validateSession(ok)).toEqual({})
    expect(validateSession({ ...ok, estimated_attendance: 0 })).toHaveProperty('estimated_attendance')
    expect(validateSession({ ...ok, duration_minutes: 1441 })).toHaveProperty('duration_minutes')
    expect(validateSession({ ...ok, prerequisite_ids: [5] }, 5)).toHaveProperty('prerequisite_ids')
  })
})
