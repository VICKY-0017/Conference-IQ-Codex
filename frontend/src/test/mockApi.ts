/** Network-layer mock: intercepts the shared axios instance only. Everything above it (envelope
 * unwrapping, endpoints, hooks, components) runs for real. */
import { vi } from 'vitest'
import { http } from '../api/client'

type Handler = (args: { body?: unknown; params?: Record<string, unknown> }) => unknown
export type Routes = Record<string, Handler>

export class HttpFail {
  constructor(public status: number, public code: string, public message: string, public details?: unknown) {}
}

export function mockApi(routes: Routes) {
  const calls: { method: string; url: string; body?: unknown; params?: Record<string, unknown> }[] = []
  const respond = async (method: string, url: string, body?: unknown, params?: Record<string, unknown>) => {
    calls.push({ method, url, body, params })
    const h = routes[`${method} ${url}`]
    if (!h) throw Object.assign(new Error(`no mock for ${method} ${url}`), { isAxiosError: true, response: { status: 404, data: { success: false, data: null, error: { code: 'NOT_FOUND', message: `no mock for ${method} ${url}` } } } })
    try {
      const data = await h({ body, params })
      return { data: { success: true, data, error: null }, headers: {} }
    } catch (e) {
      if (e instanceof HttpFail) {
        throw Object.assign(new Error(e.message), { isAxiosError: true, response: { status: e.status, data: { success: false, data: null, error: { code: e.code, message: e.message, details: e.details } } } })
      }
      throw e
    }
  }
  vi.spyOn(http, 'get').mockImplementation(((url: string, cfg?: { params?: Record<string, unknown> }) => respond('GET', url, undefined, cfg?.params)) as never)
  vi.spyOn(http, 'post').mockImplementation(((url: string, body?: unknown) => respond('POST', url, body)) as never)
  vi.spyOn(http, 'put').mockImplementation(((url: string, body?: unknown) => respond('PUT', url, body)) as never)
  vi.spyOn(http, 'delete').mockImplementation(((url: string) => respond('DELETE', url)) as never)
  return calls
}

export function networkDown() {
  const err = Object.assign(new Error('Network Error'), { isAxiosError: true, response: undefined })
  vi.spyOn(http, 'get').mockRejectedValue(err)
  vi.spyOn(http, 'post').mockRejectedValue(err)
}
