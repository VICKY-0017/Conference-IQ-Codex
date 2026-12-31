/** Records which backend engine components are working, based on real API requests. */
import { useSyncExternalStore } from 'react'

export type EngineId = 'greedy' | 'backtracking' | 'validator'
export interface ActivityState {
  running: EngineId[]
  last: { engines: EngineId[]; at: Date; ms: number; ok: boolean } | null
}

let state: ActivityState = { running: [], last: null }
const listeners = new Set<() => void>()
const emit = (next: ActivityState) => { state = next; listeners.forEach((l) => l()) }

export async function track<T>(engines: EngineId[], request: () => Promise<T>): Promise<T> {
  const t0 = performance.now()
  emit({ ...state, running: [...state.running, ...engines] })
  const finish = (ok: boolean) => {
    const running = [...state.running]
    for (const e of engines) running.splice(running.indexOf(e), 1)
    emit({ running, last: { engines, at: new Date(), ms: performance.now() - t0, ok } })
  }
  try {
    const result = await request()
    finish(true)
    return result
  } catch (e) {
    finish(false)
    throw e
  }
}

export const useActivity = () =>
  useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l) }, () => state)
