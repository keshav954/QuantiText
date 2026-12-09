/**
 * HTTP client — thin wrapper around fetch for the backend API.
 * Automatically injects JWT token from localStorage.
 */

const API_BASE = '/api/v1'
export const TOKEN_STORAGE_KEY = 'quantitext-token'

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

export function getAuthHeaders(extraHeaders?: HeadersInit): Record<string, string> {
  const token =
    typeof localStorage !== 'undefined' ? localStorage.getItem(TOKEN_STORAGE_KEY) : null
  const merged: Record<string, string> = {}
  if (extraHeaders && !Array.isArray(extraHeaders) && !(extraHeaders instanceof Headers)) {
    Object.assign(merged, extraHeaders)
  }
  if (token) {
    merged['Authorization'] = `Bearer ${token}`
  }
  return merged
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData
  const headers: Record<string, string> = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...getAuthHeaders(options.headers),
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })

  if (!res.ok) {
    if (res.status === 401) {
      if (typeof localStorage !== 'undefined') {
        localStorage.removeItem(TOKEN_STORAGE_KEY)
      }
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

  // Handle 204 No Content
  if (res.status === 204) return undefined as T

  return res.json() as Promise<T>
}

export async function fetchTextWithAuth(path: string): Promise<string> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    throw new ApiError(res.status, res.statusText)
  }
  return res.text()
}

export async function fetchBlobWithAuth(path: string): Promise<Blob> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: getAuthHeaders(),
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    const message =
      (typeof body.error === 'string' && body.error) ||
      (typeof body.detail === 'string' && body.detail) ||
      res.statusText
    throw new ApiError(res.status, message, body)
  }
  return res.blob()
}

export const api = {
  get: <T>(path: string) => request<T>(path, { method: 'GET' }),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'POST', body: body ? JSON.stringify(body) : undefined }),
  put: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'PUT', body: body ? JSON.stringify(body) : undefined }),
  delete: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: 'DELETE', body: body ? JSON.stringify(body) : undefined }),
}

export { ApiError }
export { request as apiFetch }
