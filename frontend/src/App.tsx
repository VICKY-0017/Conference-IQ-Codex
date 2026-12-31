import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { EmptyState, Spinner } from './components/ui'
import Dashboard from './pages/Dashboard'
import Rooms from './pages/Rooms'
import Sessions from './pages/Sessions'
import Speakers from './pages/Speakers'
import Timetable from './pages/Timetable'
import TimetablePrint from './pages/TimetablePrint'
import Validation from './pages/Validation'

// The two chart-heavy pages load on demand, which keeps the charting library out of the first load.
const Analytics = lazy(() => import('./pages/Analytics'))
const ScheduleBuilder = lazy(() => import('./pages/ScheduleBuilder'))

export default function App() {
  return (
    <Routes>
      <Route path="/timetable/print" element={<TimetablePrint />} />
      <Route
        path="*"
        element={
          <Layout>
            <Suspense fallback={<Spinner />}>
              <Routes>
                <Route path="/" element={<Dashboard />} />
                <Route path="/sessions" element={<Sessions />} />
                <Route path="/speakers" element={<Speakers />} />
                <Route path="/rooms" element={<Rooms />} />
                <Route path="/builder" element={<ScheduleBuilder />} />
                <Route path="/timetable" element={<Timetable />} />
                <Route path="/validation" element={<Validation />} />
                <Route path="/analytics" element={<Analytics />} />
                <Route path="*" element={<EmptyState title="Page not found">Use the navigation to continue.</EmptyState>} />
              </Routes>
            </Suspense>
          </Layout>
        }
      />
    </Routes>
  )
}
