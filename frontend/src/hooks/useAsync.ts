import { useCallback, useEffect, useRef, useState } from 'react'
import { toApiError, type ApiRequestError } from '../api/client'

export interface AsyncState<T> {
  data: T | undefined
  error: ApiRequestError | null
  loading: boolean
  reload: () => Promise<void>
}

/** Runs `fn` on mount and whenever `deps` change; ignores responses from stale calls. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = []): AsyncState<T> {
  const [data, setData] = useState<T>()
  const [error, setError] = useState<ApiRequestError | null>(null)
  const [loading, setLoading] = useState(true)
  const callId = useRef(0)
  const fnRef = useRef(fn)
  fnRef.current = fn

  const reload = useCallback(async () => {
    const id = ++callId.current
    setLoading(true)
    setError(null)
    try {
      const d = await fnRef.current()
      if (id === callId.current) setData(d)
    } catch (e) {
      if (id === callId.current) setError(toApiError(e))
    } finally {
      if (id === callId.current) setLoading(false)
    }
  }, [])

  useEffect(() => {
    void reload()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  return { data, error, loading, reload }
}
