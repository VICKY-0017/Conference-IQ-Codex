import axios, { AxiosError } from 'axios'

export const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1'

export const http = axios.create({ baseURL: API_BASE, timeout: 180_000 })

export interface FieldError { field: string; message: string; type?: string }

export class ApiRequestError extends Error {
  status: number
  code: string
  details: unknown
  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
  /** Map server-side field errors (422) to { field: message } */
  get fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {}
    if (Array.isArray(this.details)) {
      for (const d of this.details as FieldError[]) {
        if (d && typeof d.field === 'string') out[d.field.split('.')[0] || '_'] = d.message
      }
    }
    return out
  }
}

interface Envelope<T> { success: boolean; data: T; error: { code: string; message: string; details?: unknown } | null }

export function toApiError(e: unknown): ApiRequestError {
  if (e instanceof ApiRequestError) return e
  const ax = e as AxiosError<Envelope<unknown>>
  if (ax?.isAxiosError) {
    const env = ax.response?.data
    if (env && typeof env === 'object' && env.error) {
      return new ApiRequestError(ax.response!.status, env.error.code, env.error.message, env.error.details)
    }
    if (!ax.response) return new ApiRequestError(0, 'NETWORK_ERROR', 'Cannot reach the ConferenceIQ API. Is the backend running?')
    return new ApiRequestError(ax.response.status, 'HTTP_ERROR', `Request failed with status ${ax.response.status}`)
  }
  return new ApiRequestError(0, 'UNKNOWN', e instanceof Error ? e.message : 'Unknown error')
}

async function unwrap<T>(p: Promise<{ data: Envelope<T> }>): Promise<T> {
  try {
    const res = await p
    if (!res.data || res.data.success !== true) {
      const err = res.data?.error
      throw new ApiRequestError(200, err?.code ?? 'BAD_RESPONSE', err?.message ?? 'Unexpected response from server')
    }
    return res.data.data
  } catch (e) {
    throw toApiError(e)
  }
}

export const api = {
  get: <T>(url: string, params?: object) => unwrap<T>(http.get(url, { params })),
  post: <T>(url: string, body?: unknown) => unwrap<T>(http.post(url, body ?? {})),
  put: <T>(url: string, body: unknown) => unwrap<T>(http.put(url, body)),
  del: <T>(url: string) => unwrap<T>(http.delete(url)),
}

/** Download a file endpoint; surfaces API error envelopes (e.g. NO_SCHEDULE) as ApiRequestError. */
export async function download(url: string, fallbackName: string): Promise<string> {
  try {
    const res = await http.get(url, { responseType: 'blob' })
    const cd = String(res.headers['content-disposition'] ?? '')
    const name = /filename="([^"]+)"/.exec(cd)?.[1] ?? fallbackName
    const href = URL.createObjectURL(res.data as Blob)
    const a = document.createElement('a')
    a.href = href
    a.download = name
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(href)
    return name
  } catch (e) {
    const ax = e as AxiosError
    if (ax?.isAxiosError && ax.response?.data instanceof Blob) {
      try {
        const env = JSON.parse(await (ax.response.data as Blob).text()) as Envelope<unknown>
        if (env.error) throw new ApiRequestError(ax.response.status, env.error.code, env.error.message)
      } catch (inner) {
        if (inner instanceof ApiRequestError) throw inner
      }
    }
    throw toApiError(e)
  }
}
