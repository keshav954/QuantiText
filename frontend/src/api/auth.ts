/**
 * Auth API — login, logout, and /me hooks.
 */

import { api, API_BASE } from '@/api/client'

export interface TokenResponse {
  access_token: string
  token_type: string
  expires_in: number
}

export interface UserMe {
  id: string
  org_id: string
  org_name?: string | null
  org_slug?: string | null
  email: string
  full_name: string
  role: string
  is_active: boolean
  created_at: string
}

export interface CompanyOption {
  id: string
  name: string
  slug: string
  source: string
  admin_email?: string | null
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  const data = await api.post<TokenResponse>('/auth/login', { email, password })
  localStorage.setItem('quantitext-token', data.access_token)
  return data
}

export interface SignupPayload {
  email: string
  password: string
  full_name: string
  company_name?: string
}

export async function signup(payload: SignupPayload): Promise<TokenResponse> {
  const data = await api.post<TokenResponse>('/auth/signup', payload)
  localStorage.setItem('quantitext-token', data.access_token)
  return data
}

export async function getDemoCompanies(): Promise<CompanyOption[]> {
  return api.get<CompanyOption[]>('/auth/demo-companies')
}

export async function getCompanies(): Promise<CompanyOption[]> {
  return api.get<CompanyOption[]>('/auth/companies')
}

export async function switchCompany(orgId: string): Promise<TokenResponse> {
  const data = await api.post<TokenResponse>('/auth/switch-company', { org_id: orgId })
  localStorage.setItem('quantitext-token', data.access_token)
  return data
}

export function logout(): void {
  localStorage.removeItem('quantitext-token')
  window.location.href = '/login'
}

export async function getMe(): Promise<UserMe> {
  return api.get<UserMe>('/auth/me')
}

export interface ProfileUpdatePayload {
  full_name?: string
  company_name?: string
}

export async function updateProfile(payload: ProfileUpdatePayload): Promise<UserMe> {
  return api.patch<UserMe>('/auth/me', payload)
}

export async function changePassword(
  currentPassword: string,
  newPassword: string,
): Promise<{ status: string }> {
  return api.post<{ status: string }>('/auth/change-password', {
    current_password: currentPassword,
    new_password: newPassword,
  })
}

export interface ForgotPasswordResponse {
  message: string
  email_configured: boolean
  dev_reset_token?: string | null
}

export async function forgotPassword(email: string): Promise<ForgotPasswordResponse> {
  return api.post<ForgotPasswordResponse>('/auth/forgot-password', { email })
}

export async function resetPassword(
  token: string,
  newPassword: string,
): Promise<{ status: string }> {
  return api.post<{ status: string }>('/auth/reset-password', {
    token,
    new_password: newPassword,
  })
}

export function getToken(): string | null {
  return localStorage.getItem('quantitext-token')
}

export async function trackVisit(pagePath: string): Promise<void> {
  try {
    const token = getToken()
    const headers: Record<string, string> = { 'Content-Type': 'application/json' }
    if (token) {
      headers['Authorization'] = `Bearer ${token}`
    }
    await fetch(`${API_BASE}/auth/visit`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        page_path: pagePath || '/',
        referrer: typeof document !== 'undefined' ? document.referrer || null : null,
      }),
      keepalive: true,
    })
  } catch {
    // Visit analytics must never interrupt navigation
  }
}
