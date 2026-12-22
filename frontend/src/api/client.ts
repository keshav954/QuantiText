/**
 * HTTP client — single configurable API layer for the QuantiText backend.
 *
 * Reads base URL from VITE_API_URL (defaulting to /api/v1 proxy).
 * Automatically injects JWT token from localStorage and centralizes typed errors.
 */

export function resolveApiBase(rawBase?: string): string {
  const cleaned = rawBase?.trim().replace(/\/+$/, '')
  if (!cleaned) return '/api/v1'
  if (cleaned.startsWith('/') || /^https?:\/\//i.test(cleaned)) {
    return cleaned
  }
  const withScheme = `https://${cleaned}`
  return withScheme.endsWith('/api/v1') ? withScheme : `${withScheme}/api/v1`
}

export const API_BASE = resolveApiBase(import.meta.env.VITE_API_URL)
export const API_ROOT = API_BASE.replace(/\/api\/v1$/, '')

/** Build a WebSocket URL relative to VITE_API_URL or current origin. */
export function buildWsUrl(path: string): string {
  if (/^https?:\/\//i.test(API_BASE)) {
    return `${API_BASE.replace(/^http/i, 'ws')}${path}`
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${window.location.host}${API_BASE}${path}`
}

class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public data?: unknown,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = localStorage.getItem('quantitext-token')

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })

  if (!res.ok) {
    if (res.status === 401) {
      localStorage.removeItem('quantitext-token')
      if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    }
    const body = await res.json().catch(() => ({}))
    const message =
      (typeof body.error === 'string' && body.error) ||
      (typeof body.detail === 'string' && body.detail) ||
      (Array.isArray(body.detail) && body.detail.map((e: { msg?: string }) => e.msg ?? JSON.stringify(e)).join('; ')) ||
      res.statusText
    throw new ApiError(res.status, message, body)
  }

  if (res.status === 204) return undefined as T

  return res.json() as Promise<T>
}

export const api = {
  get: <T>(path: string) => request<T>(path, { method: 'GET' }),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined }),
  put: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'PUT', body: body ? JSON.stringify(body) : undefined }),
  patch: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'PATCH', body: body ? JSON.stringify(body) : undefined }),
  delete: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
}

export { ApiError }
export { request as apiFetch }
