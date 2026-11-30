/**
 * Unit tests for UserProfileSection and UserProfileModal.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { act } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router-dom'
import { UserProfileSection } from '@/components/layout/user-profile-section'
import * as authApi from '@/api/auth'

// @ts-expect-error React act testing flag
globalThis.IS_REACT_ACT_ENVIRONMENT = true

describe('UserProfileSection', () => {
  let container: HTMLDivElement
  let queryClient: QueryClient

  beforeEach(() => {
    container = document.createElement('div')
    document.body.appendChild(container)
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
      },
    })
  })

  it('renders user initials, name, role badge, and email in expanded mode', () => {
    const root = createRoot(container)
    act(() => {
      root.render(
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <UserProfileSection collapsed={false} />
          </BrowserRouter>
        </QueryClientProvider>,
      )
    })

    expect(container.textContent).toContain('Admin User')
    expect(container.textContent).toContain('admin')
    expect(container.textContent).toContain('admin@demo.local')

    const logoutBtn = container.querySelector('#sidebar-logout-btn') as HTMLButtonElement
    expect(logoutBtn).not.toBeNull()
  })

  it('opens UserProfileModal with detailed user information and allows closing', () => {
    const root = createRoot(container)
    act(() => {
      root.render(
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <UserProfileSection collapsed={false} />
          </BrowserRouter>
        </QueryClientProvider>,
      )
    })

    const trigger = container.querySelector('#user-profile-trigger') as HTMLButtonElement
    expect(trigger).not.toBeNull()

    // Open modal
    act(() => {
      trigger.click()
    })

    expect(document.body.textContent).toContain('Account Details & Contact')
    expect(document.body.textContent).toContain('Full Name')
    expect(document.body.textContent).toContain('Administrator (Full Access)')
    expect(document.body.textContent).toContain('Active Authenticated Session')

    const closeBtn = document.body.querySelector('#profile-modal-close') as HTMLButtonElement
    expect(closeBtn).not.toBeNull()

    // Close modal
    act(() => {
      closeBtn.click()
    })

    expect(document.body.querySelector('#profile-modal-close')).toBeNull()
  })

  it('calls logout when the quick logout button is clicked', () => {
    const logoutSpy = vi.spyOn(authApi, 'logout').mockImplementation(() => {})

    const root = createRoot(container)
    act(() => {
      root.render(
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <UserProfileSection collapsed={false} />
          </BrowserRouter>
        </QueryClientProvider>,
      )
    })

    const logoutBtn = container.querySelector('#sidebar-logout-btn') as HTMLButtonElement
    expect(logoutBtn).not.toBeNull()

    act(() => {
      logoutBtn.click()
    })

    expect(logoutSpy).toHaveBeenCalledTimes(1)
    logoutSpy.mockRestore()
  })

  it('renders collapsed avatar and opens modal when clicked', () => {
    const root = createRoot(container)
    act(() => {
      root.render(
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <UserProfileSection collapsed={true} />
          </BrowserRouter>
        </QueryClientProvider>,
      )
    })

    const collapsedTrigger = container.querySelector('#user-profile-trigger-collapsed') as HTMLButtonElement
    expect(collapsedTrigger).not.toBeNull()
    expect(collapsedTrigger.textContent).toContain('AU')

    act(() => {
      collapsedTrigger.click()
    })

    expect(document.body.textContent).toContain('Account Details & Contact')
  })

  it('allows editing and saving phone number', () => {
    const root = createRoot(container)
    act(() => {
      root.render(
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <UserProfileSection collapsed={false} />
          </BrowserRouter>
        </QueryClientProvider>,
      )
    })

    const trigger = container.querySelector('#user-profile-trigger') as HTMLButtonElement
    act(() => {
      trigger.click()
    })

    const editPhoneBtn = document.body.querySelector('#edit-phone-btn') as HTMLButtonElement
    expect(editPhoneBtn).not.toBeNull()

    act(() => {
      editPhoneBtn.click()
    })

    const phoneInput = document.body.querySelector('#phone-input') as HTMLInputElement
    const savePhoneBtn = document.body.querySelector('#save-phone-btn') as HTMLButtonElement
    expect(phoneInput).not.toBeNull()
    expect(savePhoneBtn).not.toBeNull()

    act(() => {
      const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
        window.HTMLInputElement.prototype,
        'value',
      )?.set
      nativeInputValueSetter?.call(phoneInput, '+91 98765 43210')
      phoneInput.dispatchEvent(new Event('input', { bubbles: true }))
      phoneInput.dispatchEvent(new Event('change', { bubbles: true }))
      savePhoneBtn.click()
    })

    expect(document.body.querySelector('#current-phone-display')?.textContent).toBe('+91 98765 43210')
  })

  it('allows activating and deactivating 2-Step Verification with OTP', () => {
    const root = createRoot(container)
    act(() => {
      root.render(
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <UserProfileSection collapsed={false} />
          </BrowserRouter>
        </QueryClientProvider>,
      )
    })

    const trigger = container.querySelector('#user-profile-trigger') as HTMLButtonElement
    act(() => {
      trigger.click()
    })

    const enable2faBtn = document.body.querySelector('#enable-2fa-btn') as HTMLButtonElement
    expect(enable2faBtn).not.toBeNull()

    // Click enable 2FA -> opens OTP confirmation
    act(() => {
      enable2faBtn.click()
    })

    expect(document.body.textContent).toContain('Verify Phone for 2-Step Verification')
    const otpVerifyBtn = document.body.querySelector('#otp-verify-btn') as HTMLButtonElement
    expect(otpVerifyBtn).not.toBeNull()

    // Verify OTP code
    act(() => {
      otpVerifyBtn.click()
    })

    // Now 2FA is active
    expect(document.body.querySelector('#two-factor-status-badge')?.textContent).toContain('Active')
    expect(document.body.textContent).toContain('Protected by 2-Step SMS Verification')

    const disable2faBtn = document.body.querySelector('#disable-2fa-btn') as HTMLButtonElement
    expect(disable2faBtn).not.toBeNull()

    // Disable 2FA
    act(() => {
      disable2faBtn.click()
    })

    expect(document.body.querySelector('#two-factor-status-badge')?.textContent).toContain('Disabled')
  })

  it('renders photo upload controls in modal', () => {
    const root = createRoot(container)
    act(() => {
      root.render(
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <UserProfileSection collapsed={false} />
          </BrowserRouter>
        </QueryClientProvider>,
      )
    })

    const trigger = container.querySelector('#user-profile-trigger') as HTMLButtonElement
    act(() => {
      trigger.click()
    })

    const uploadPhotoBtn = document.body.querySelector('#upload-photo-btn') as HTMLButtonElement
    const fileInput = document.body.querySelector('#avatar-file-input') as HTMLInputElement

    expect(uploadPhotoBtn).not.toBeNull()
    expect(fileInput).not.toBeNull()
    expect(uploadPhotoBtn.textContent).toContain('Photo')
  })
})
