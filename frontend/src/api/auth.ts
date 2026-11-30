/**
 * Auth API — login, logout, and /me hooks.
 */

import { useQuery } from '@tanstack/react-query'
import { api, TOKEN_STORAGE_KEY } from '@/api/client'

export interface TokenResponse {
  access_token: string
  token_type: string
  expires_in: number
}

export interface UserMe {
  id: string
  org_id: string
  email: string
  full_name: string
  role: string
  is_active: boolean
  created_at: string
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  const data = await api.post<TokenResponse>('/auth/login', { email, password })
  localStorage.setItem(TOKEN_STORAGE_KEY, data.access_token)
  return data
}

export function logout(): void {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY)
  if (token && typeof fetch === 'function') {
    void fetch('/api/v1/auth/logout', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      keepalive: true,
    }).catch(() => {})
  }
  localStorage.removeItem(TOKEN_STORAGE_KEY)
  window.location.href = '/login'
}

export async function deleteAccount(currentPassword: string): Promise<{ status: string }> {
  const res = await api.delete<{ status: string }>('/auth/me', {
    current_password: currentPassword,
  })
  localStorage.removeItem(TOKEN_STORAGE_KEY)
  localStorage.removeItem('quantitext-user-profile-extra')
  return res
}

export async function getMe(): Promise<UserMe> {
  return api.get<UserMe>('/auth/me')
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY)
}

export function useUserMe() {
  const token = getToken()
  return useQuery({
    queryKey: ['auth', 'me'],
    queryFn: () => getMe(),
    enabled: Boolean(token),
    staleTime: 10 * 60 * 1000,
    retry: false,
  })
}
