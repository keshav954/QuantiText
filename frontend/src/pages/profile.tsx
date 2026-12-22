/**
 * Profile settings page — edit name, company name, or change password.
 */

import { useEffect, useState, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Coins, KeyRound, Loader2, UserCog } from 'lucide-react'
import { changePassword, getMe, updateProfile } from '@/api/auth'
import { POPULAR_CURRENCY_CODES } from '@/lib/currencies'
import { useCurrency } from '@/store/currency-context'
import { cn } from '@/lib/utils'

export function ProfilePage() {
  const queryClient = useQueryClient()
  const { currency, setCurrency, currencies } = useCurrency()
  const { data: user, isLoading } = useQuery({
    queryKey: ['auth', 'me'],
    queryFn: getMe,
  })

  const [fullName, setFullName] = useState('')
  const [companyName, setCompanyName] = useState('')
  const [savingProfile, setSavingProfile] = useState(false)
  const [profileMsg, setProfileMsg] = useState<string | null>(null)
  const [profileErr, setProfileErr] = useState<string | null>(null)

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [savingPassword, setSavingPassword] = useState(false)
  const [passwordMsg, setPasswordMsg] = useState<string | null>(null)
  const [passwordErr, setPasswordErr] = useState<string | null>(null)

  useEffect(() => {
    if (user) {
      setFullName(user.full_name ?? '')
      setCompanyName(user.org_name ?? '')
    }
  }, [user])

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault()
    setProfileMsg(null)
    setProfileErr(null)
    setSavingProfile(true)
    try {
      const updated = await updateProfile({
        full_name: fullName.trim() || undefined,
        company_name: user?.role === 'admin' ? companyName.trim() || undefined : undefined,
      })
      queryClient.setQueryData(['auth', 'me'], updated)
      await queryClient.invalidateQueries({ queryKey: ['auth', 'companies'] })
      setProfileMsg('Profile saved successfully.')
    } catch (err) {
      setProfileErr(err instanceof Error ? err.message : 'Unable to save profile')
    } finally {
      setSavingProfile(false)
    }
  }

  const handleChangePassword = async (e: FormEvent) => {
    e.preventDefault()
    setPasswordMsg(null)
    setPasswordErr(null)
    setSavingPassword(true)
    try {
      await changePassword(currentPassword, newPassword)
      setCurrentPassword('')
      setNewPassword('')
      setPasswordMsg('Password updated successfully.')
    } catch (err) {
      setPasswordErr(err instanceof Error ? err.message : 'Unable to update password')
    } finally {
      setSavingPassword(false)
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-4 max-w-2xl">
        <div className="h-10 w-48 skeleton" />
        <div className="h-64 w-full skeleton" />
      </div>
    )
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h1 className="font-editorial text-3xl font-semibold tracking-tight text-foreground flex items-center gap-2.5">
          <UserCog className="h-6 w-6 text-primary" />
          Edit Profile
        </h1>
        <p className="mt-1 font-sans text-xs text-muted-foreground">
          Update your name, company details, or password.
        </p>
      </div>

      {/* Account details card */}
      <form onSubmit={handleSaveProfile} className="editorial-main-card p-6 space-y-4">
        <h2 className="font-serif text-lg font-medium text-foreground">Account Details</h2>

        {profileMsg && (
          <div className="flex items-center gap-2 rounded-[8px] border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 font-sans text-xs text-emerald-600 dark:text-emerald-400">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{profileMsg}</span>
          </div>
        )}
        {profileErr && (
          <div className="rounded-[8px] border border-critical/40 bg-critical/10 px-3 py-2 font-sans text-xs text-critical">
            {profileErr}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="editorial-micro-label text-muted-foreground block mb-1.5">
              Email
            </label>
            <input
              type="email"
              disabled
              value={user?.email ?? ''}
              className="w-full rounded-[8px] border border-border bg-muted/60 px-3 py-2 font-sans text-sm text-muted-foreground cursor-not-allowed"
            />
          </div>
          <div>
            <label className="editorial-micro-label text-muted-foreground block mb-1.5">
              Role
            </label>
            <input
              type="text"
              disabled
              value={user?.role ?? ''}
              className="w-full rounded-[8px] border border-border bg-muted/60 px-3 py-2 font-sans text-sm capitalize text-muted-foreground cursor-not-allowed"
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="profile-full-name"
            className="editorial-micro-label text-muted-foreground block mb-1.5"
          >
            Full Name
          </label>
          <input
            id="profile-full-name"
            type="text"
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className={cn(
              'w-full rounded-[8px] border border-input bg-background px-3 py-2 font-sans text-sm text-foreground',
              'focus-ring transition-colors focus:border-primary',
            )}
          />
        </div>

        <div>
          <label
            htmlFor="profile-company-name"
            className="editorial-micro-label text-muted-foreground block mb-1.5"
          >
            Company Name
          </label>
          <input
            id="profile-company-name"
            type="text"
            disabled={user?.role !== 'admin'}
            value={companyName}
            onChange={(e) => setCompanyName(e.target.value)}
            className={cn(
              'w-full rounded-[8px] border border-input bg-background px-3 py-2 font-sans text-sm text-foreground',
              'focus-ring transition-colors focus:border-primary disabled:opacity-60 disabled:cursor-not-allowed',
            )}
          />
          {user?.role !== 'admin' && (
            <p className="mt-1 font-sans text-xs text-muted-foreground">
              Only an account admin can rename the company.
            </p>
          )}
        </div>

        <div>
          <label
            htmlFor="profile-currency-select"
            className="editorial-micro-label text-muted-foreground flex items-center gap-1.5 mb-1.5"
          >
            <Coins className="h-3.5 w-3.5 text-primary" />
            Display Currency (All World Currencies)
          </label>
          <select
            id="profile-currency-select"
            value={currency}
            onChange={(e) => setCurrency(e.target.value)}
            className={cn(
              'w-full rounded-[8px] border border-input bg-background px-3 py-2.5 font-sans text-sm text-foreground',
              'focus-ring transition-colors focus:border-primary',
            )}
          >
            <optgroup label="Popular Currencies">
              {currencies
                .filter((c) => (POPULAR_CURRENCY_CODES as readonly string[]).includes(c.code))
                .map((c) => (
                  <option key={`prof-pop-${c.code}`} value={c.code}>
                    {c.label}
                  </option>
                ))}
            </optgroup>
            <optgroup label="All World Currencies">
              {currencies.map((c) => (
                <option key={`prof-${c.code}`} value={c.code}>
                  {c.label}
                </option>
              ))}
            </optgroup>
          </select>
        </div>

        <div className="pt-1">
          <button
            id="save-profile-btn"
            type="submit"
            disabled={savingProfile}
            className="inline-flex items-center gap-2 rounded-[8px] bg-primary px-4 py-2 font-sans text-xs font-semibold uppercase tracking-wider text-primary-foreground hover:opacity-90 disabled:opacity-50 transition-opacity focus-ring"
          >
            {savingProfile && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            {savingProfile ? 'Saving…' : 'Save Changes'}
          </button>
        </div>
      </form>

      {/* Password change card */}
      <form onSubmit={handleChangePassword} className="editorial-card p-6 space-y-4">
        <h2 className="font-serif text-lg font-medium text-foreground flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-primary" />
          Change Password
        </h2>

        {passwordMsg && (
          <div className="flex items-center gap-2 rounded-[8px] border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 font-sans text-xs text-emerald-600 dark:text-emerald-400">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{passwordMsg}</span>
          </div>
        )}
        {passwordErr && (
          <div className="rounded-[8px] border border-critical/40 bg-critical/10 px-3 py-2 font-sans text-xs text-critical">
            {passwordErr}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="current-password"
              className="editorial-micro-label text-muted-foreground block mb-1.5"
            >
              Current Password
            </label>
            <input
              id="current-password"
              type="password"
              required
              minLength={6}
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="w-full rounded-[8px] border border-input bg-background px-3 py-2 font-sans text-sm text-foreground focus-ring focus:border-primary"
            />
          </div>
          <div>
            <label
              htmlFor="new-password"
              className="editorial-micro-label text-muted-foreground block mb-1.5"
            >
              New Password (min 8 chars)
            </label>
            <input
              id="new-password"
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full rounded-[8px] border border-input bg-background px-3 py-2 font-sans text-sm text-foreground focus-ring focus:border-primary"
            />
          </div>
        </div>

        <div className="pt-1">
          <button
            id="change-password-btn"
            type="submit"
            disabled={savingPassword}
            className="inline-flex items-center gap-2 rounded-[8px] border border-border bg-secondary px-4 py-2 font-sans text-xs font-medium text-foreground hover:bg-secondary/80 disabled:opacity-50 transition-colors focus-ring"
          >
            {savingPassword && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            {savingPassword ? 'Updating…' : 'Update Password'}
          </button>
        </div>
      </form>
    </div>
  )
}
