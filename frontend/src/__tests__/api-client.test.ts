/**
 * Tests for the API client module.
 */

import { describe, it, expect, beforeEach, vi } from 'vitest'
import { changePassword, forgotPassword, getToken, logout, resetPassword, signup, switchCompany, trackVisit, updateProfile } from '@/api/auth'
import { resolveApiBase } from '@/api/client'

// Mock localStorage
const storage: Record<string, string> = {}
const localStorageMock = {
  getItem: vi.fn((key: string) => storage[key] ?? null),
  setItem: vi.fn((key: string, value: string) => { storage[key] = value }),
  removeItem: vi.fn((key: string) => { delete storage[key] }),
  clear: vi.fn(() => Object.keys(storage).forEach(k => delete storage[k])),
  length: 0,
  key: vi.fn(),
}
Object.defineProperty(globalThis, 'localStorage', { value: localStorageMock })

describe('API Client', () => {
  beforeEach(() => {
    localStorageMock.clear()
    vi.clearAllMocks()
  })

  it('getToken returns null when no token is stored', () => {
    expect(getToken()).toBeNull()
  })

  it('getToken returns the stored token', () => {
    storage['quantitext-token'] = 'test-jwt-token'
    expect(getToken()).toBe('test-jwt-token')
  })

  it('logout removes the token and redirects', () => {
    storage['quantitext-token'] = 'test-jwt-token'

    // Mock window.location
    const originalLocation = window.location
    Object.defineProperty(window, 'location', {
      writable: true,
      value: { href: '' },
    })

    logout()

    expect(localStorageMock.removeItem).toHaveBeenCalledWith('quantitext-token')
    expect(window.location.href).toBe('/login')

    // Restore
    Object.defineProperty(window, 'location', {
      writable: true,
      value: originalLocation,
    })
  })

  it('switchCompany posts org_id and stores new token', async () => {
    storage['quantitext-token'] = 'old-token'
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        access_token: 'switched-company-jwt',
        token_type: 'bearer',
        expires_in: 3600,
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const res = await switchCompany('org-123')

    expect(res.access_token).toBe('switched-company-jwt')
    expect(storage['quantitext-token']).toBe('switched-company-jwt')
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/auth/switch-company',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ org_id: 'org-123' }),
      }),
    )
    vi.unstubAllGlobals()
  })

  it('signup posts payload to /auth/signup and stores access token', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 201,
      json: async () => ({
        access_token: 'new-user-jwt',
        token_type: 'bearer',
        expires_in: 3600,
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const res = await signup({
      email: 'keshav@example.com',
      password: 'password123',
      full_name: 'Keshav',
      company_name: 'Keshav Corp',
    })

    expect(res.access_token).toBe('new-user-jwt')
    expect(storage['quantitext-token']).toBe('new-user-jwt')
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/auth/signup',
      expect.objectContaining({ method: 'POST' }),
    )
    vi.unstubAllGlobals()
  })

  it('resolveApiBase handles proxy path, full URL, and bare Render hostnames', () => {
    expect(resolveApiBase(undefined)).toBe('/api/v1')
    expect(resolveApiBase('')).toBe('/api/v1')
    expect(resolveApiBase('/api/v1/')).toBe('/api/v1')
    expect(resolveApiBase('https://api.example.com/api/v1/')).toBe('https://api.example.com/api/v1')
    expect(resolveApiBase('quantitext-api.onrender.com')).toBe(
      'https://quantitext-api.onrender.com/api/v1',
    )
  })

  it('trackVisit sends page_path to /auth/visit without throwing on failure', async () => {
    storage['quantitext-token'] = 'visitor-jwt'
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 202 })
    vi.stubGlobal('fetch', fetchMock)

    await trackVisit('/dashboard')

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/auth/visit',
      expect.objectContaining({
        method: 'POST',
        headers: expect.objectContaining({ Authorization: 'Bearer visitor-jwt' }),
      }),
    )
    vi.unstubAllGlobals()
  })

  it('updateProfile sends PATCH to /auth/me and changePassword posts to /auth/change-password', async () => {
    storage['quantitext-token'] = 'user-jwt'
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ full_name: 'Updated Name', org_name: 'New Co' }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const updated = await updateProfile({ full_name: 'Updated Name', company_name: 'New Co' })
    expect(updated.full_name).toBe('Updated Name')
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/auth/me',
      expect.objectContaining({ method: 'PATCH' }),
    )

    await changePassword('oldpass1', 'newpass123')
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/auth/change-password',
      expect.objectContaining({ method: 'POST' }),
    )
    vi.unstubAllGlobals()
  })

  it('forgotPassword and resetPassword call expected auth endpoints', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ message: 'Sent', email_configured: true }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const res = await forgotPassword('user@example.com')
    expect(res.email_configured).toBe(true)
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/auth/forgot-password',
      expect.objectContaining({ method: 'POST' }),
    )

    await resetPassword('reset-token-12345', 'newpassword123')
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/auth/reset-password',
      expect.objectContaining({ method: 'POST' }),
    )
    vi.unstubAllGlobals()
  })
})
