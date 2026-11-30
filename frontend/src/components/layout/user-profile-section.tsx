/**
 * User Profile Section — displays user avatar, name, role badge,
 * profile photo upload, phone number editing, 2-step verification (2FA),
 * profile details modal trigger, and log out button in the sidebar.
 */

import { useEffect, useState, useRef, type ChangeEvent, type FormEvent } from 'react'
import { createPortal } from 'react-dom'
import { useUserMe, logout, deleteAccount } from '@/api/auth'
import {
  User,
  LogOut,
  X,
  Shield,
  Building,
  Mail,
  KeyRound,
  CheckCircle2,
  Calendar,
  Camera,
  Trash2,
  Phone,
  ShieldCheck,
  Check,
  Edit2,
  AlertTriangle,
} from 'lucide-react'

const ALLOWED_AVATAR_MIME_TYPES = new Set(['image/png', 'image/jpeg', 'image/webp'])
const MAX_AVATAR_BYTES = 2 * 1024 * 1024 // 2 MB

interface ExtraProfileData {
  avatarUrl?: string | null
  phone?: string
}

function getStoredProfile(): ExtraProfileData {
  if (typeof window === 'undefined') return {}
  try {
    const raw = localStorage.getItem('quantitext-user-profile-extra')
    return raw ? JSON.parse(raw) : {}
  } catch {
    return {}
  }
}

function saveStoredProfile(data: Partial<ExtraProfileData>) {
  if (typeof window === 'undefined') return
  try {
    const current = getStoredProfile()
    localStorage.setItem(
      'quantitext-user-profile-extra',
      JSON.stringify({ ...current, ...data }),
    )
  } catch {
    // Ignore sandbox or quota limits
  }
}

interface UserProfileSectionProps {
  collapsed?: boolean
}

export function UserProfileSection({ collapsed }: UserProfileSectionProps) {
  const { data: user } = useUserMe()
  const [detailsOpen, setDetailsOpen] = useState(false)

  // Extra profile preferences stored locally in browser
  const [avatarUrl, setAvatarUrl] = useState<string | null>(() => getStoredProfile().avatarUrl ?? null)
  const [phone, setPhone] = useState<string>(() => getStoredProfile().phone ?? '+1 (555) 234-5678')

  const fullName = user?.full_name || 'Account User'
  const email = user?.email || ''
  const role = user?.role || 'viewer'
  const orgId = user?.org_id || 'Primary Tenant'

  // Generate initials (e.g., "Admin User" -> "AU")
  const initials = fullName
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('') || 'U'

  const handleUpdateAvatar = (url: string | null) => {
    setAvatarUrl(url)
    saveStoredProfile({ avatarUrl: url })
  }

  const handleUpdatePhone = (newPhone: string) => {
    setPhone(newPhone)
    saveStoredProfile({ phone: newPhone })
  }

  const handleLogout = () => {
    logout()
  }

  return (
    <>
      <div className="border-t border-border/80 dark:border-border/50 p-2.5">
        {collapsed ? (
          /* Collapsed Mode: Avatar Button */
          <div className="flex justify-center">
            <button
              id="user-profile-trigger-collapsed"
              type="button"
              onClick={() => setDetailsOpen(true)}
              className="relative flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 font-bold text-xs text-white shadow-md shadow-indigo-500/20 hover:scale-105 transition-all focus-ring overflow-hidden"
              title={`${fullName} (${role}) — Click to view profile or sign out`}
              aria-label="User profile"
            >
              {avatarUrl ? (
                <img
                  src={avatarUrl}
                  alt={fullName}
                  className="h-full w-full object-cover"
                />
              ) : (
                initials
              )}
              <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full bg-emerald-500 ring-2 ring-card" />
            </button>
          </div>
        ) : (
          /* Expanded Mode: Full User Card with Details Trigger & Quick Logout */
          <div
            id="user-profile-card"
            className="flex items-center justify-between rounded-xl border border-border/70 bg-card/60 p-2 hover:bg-card hover:border-border transition-all"
          >
            {/* Clickable user profile details trigger */}
            <button
              id="user-profile-trigger"
              type="button"
              onClick={() => setDetailsOpen(true)}
              className="flex items-center gap-2.5 min-w-0 flex-1 text-left rounded-lg p-1 hover:bg-accent/60 transition-colors focus-ring"
              title="Click to view profile details"
              aria-label="View user profile"
            >
              <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 font-bold text-xs text-white shadow-sm shadow-indigo-500/20 overflow-hidden">
                {avatarUrl ? (
                  <img
                    src={avatarUrl}
                    alt={fullName}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  initials
                )}
                <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full bg-emerald-500 ring-2 ring-card" />
              </div>

              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5">
                  <p className="text-xs font-semibold text-foreground truncate max-w-[95px]">
                    {fullName}
                  </p>
                  <span className="rounded bg-primary/10 px-1.5 py-0.2 text-[9px] font-bold uppercase tracking-wider text-primary">
                    {role}
                  </span>
                </div>
                <p className="text-[11px] text-muted-foreground truncate max-w-[120px]">
                  {email}
                </p>
              </div>
            </button>

            {/* Quick Logout Button */}
            <button
              id="sidebar-logout-btn"
              type="button"
              onClick={handleLogout}
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-muted-foreground hover:bg-critical/10 hover:text-critical transition-colors focus-ring"
              title="Sign Out"
              aria-label="Sign Out"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>

      {/* User Details Modal with Photo Upload, Phone, Security & Account Deletion */}
      <UserProfileModal
        isOpen={detailsOpen}
        onClose={() => setDetailsOpen(false)}
        fullName={fullName}
        email={email}
        role={role}
        orgId={orgId}
        initials={initials}
        avatarUrl={avatarUrl}
        phone={phone}
        createdAt={user?.created_at}
        onUpdateAvatar={handleUpdateAvatar}
        onUpdatePhone={handleUpdatePhone}
        onLogout={handleLogout}
      />
    </>
  )
}

interface UserProfileModalProps {
  isOpen: boolean
  onClose: () => void
  fullName: string
  email: string
  role: string
  orgId: string
  initials: string
  avatarUrl: string | null
  phone: string
  createdAt?: string
  onUpdateAvatar: (url: string | null) => void
  onUpdatePhone: (newPhone: string) => void
  onLogout: () => void
}

export function UserProfileModal({
  isOpen,
  onClose,
  fullName,
  email,
  role,
  orgId,
  initials,
  avatarUrl,
  phone,
  createdAt,
  onUpdateAvatar,
  onUpdatePhone,
  onLogout,
}: UserProfileModalProps) {
  const fileInputRef = useRef<HTMLInputElement>(null)

  // Phone editing state
  const [isEditingPhone, setIsEditingPhone] = useState(false)
  const [phoneDraft, setPhoneDraft] = useState(phone)
  const [avatarError, setAvatarError] = useState<string | null>(null)

  // Account deletion flow
  const [confirmingDelete, setConfirmingDelete] = useState(false)
  const [deletePassword, setDeletePassword] = useState('')
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    if (isOpen) {
      window.addEventListener('keydown', handleKeyDown)
      setPhoneDraft(phone)
      setIsEditingPhone(false)
      setAvatarError(null)
      setConfirmingDelete(false)
      setDeletePassword('')
      setDeleteError(null)
    }
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, onClose, phone])

  if (!isOpen || typeof document === 'undefined') return null

  // Handle Photo file selection safely (PNG/JPEG/WebP <= 2 MB; SVG disallowed)
  const handlePhotoUpload = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    if (!ALLOWED_AVATAR_MIME_TYPES.has(file.type)) {
      setAvatarError('Only PNG, JPEG, or WebP images are supported (SVG not permitted).')
      return
    }
    if (file.size > MAX_AVATAR_BYTES) {
      setAvatarError('Image file must be 2 MB or smaller.')
      return
    }
    setAvatarError(null)

    const reader = new FileReader()
    reader.onload = () => {
      if (typeof reader.result === 'string' && reader.result.startsWith('data:image/')) {
        onUpdateAvatar(reader.result)
      }
    }
    reader.readAsDataURL(file)
  }

  const handleSavePhone = (e?: FormEvent) => {
    e?.preventDefault()
    if (!phoneDraft.trim()) return
    onUpdatePhone(phoneDraft.trim())
    setIsEditingPhone(false)
  }

  const handleDeleteAccount = async (e: FormEvent) => {
    e.preventDefault()
    setDeleteError(null)
    setDeleting(true)
    try {
      await deleteAccount(deletePassword)
      window.location.href = '/login'
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : 'Unable to delete account')
    } finally {
      setDeleting(false)
    }
  }

  const modalContent = (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm animate-fade-in"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="user-profile-modal-title"
    >
      <div
        className="w-full max-w-lg max-h-[92vh] overflow-y-auto overflow-x-hidden rounded-2xl border border-border/80 bg-card p-6 shadow-2xl shadow-black/40 space-y-5 text-foreground relative animate-scale-in"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header with Avatar & Profile Photo Upload Controls */}
        <div className="flex items-start justify-between border-b border-border/80 pb-5">
          <div className="flex items-center gap-4">
            {/* Avatar with Camera Trigger */}
            <div className="relative group">
              <div className="relative flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 font-extrabold text-lg text-white shadow-lg shadow-indigo-500/25 overflow-hidden">
                {avatarUrl ? (
                  <img
                    id="user-modal-avatar-img"
                    src={avatarUrl}
                    alt={fullName}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  initials
                )}
                <span className="absolute bottom-0 right-0 h-3.5 w-3.5 rounded-full bg-emerald-500 ring-2 ring-card" />
              </div>

              {/* Upload Overlay Button */}
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="absolute inset-0 flex items-center justify-center rounded-2xl bg-black/50 text-white opacity-0 group-hover:opacity-100 transition-opacity"
                title="Change Profile Photo"
                aria-label="Change Profile Photo"
              >
                <Camera className="h-5 w-5" />
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/png,image/jpeg,image/webp"
                id="avatar-file-input"
                className="hidden"
                onChange={handlePhotoUpload}
              />
            </div>

            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <h2 id="user-profile-modal-title" className="text-lg font-bold tracking-tight text-foreground">
                  {fullName}
                </h2>
                <span className="rounded-full bg-primary/10 px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-primary">
                  {role}
                </span>
              </div>
              <p className="text-xs text-muted-foreground">{email}</p>
              {avatarError && (
                <p id="avatar-upload-error" className="text-[11px] text-critical font-medium" role="alert">
                  {avatarError}
                </p>
              )}

              {/* Photo Actions */}
              <div className="flex items-center gap-2 pt-1 text-xs">
                <button
                  id="upload-photo-btn"
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                >
                  <Camera className="h-3.5 w-3.5" />
                  {avatarUrl ? 'Change Photo' : 'Add Photo'}
                </button>
                {avatarUrl && (
                  <>
                    <span className="text-muted-foreground">•</span>
                    <button
                      id="remove-photo-btn"
                      type="button"
                      onClick={() => onUpdateAvatar(null)}
                      className="inline-flex items-center gap-1 font-medium text-critical hover:underline"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Remove
                    </button>
                  </>
                )}
              </div>
            </div>
          </div>

          {/* Close Button */}
          <button
            id="profile-modal-close"
            type="button"
            onClick={onClose}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-border/80 bg-muted/40 text-muted-foreground hover:bg-accent hover:text-foreground hover:border-primary/40 transition-colors focus-ring"
            aria-label="Close Profile dialog"
            title="Close dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Account Details & Phone Number Section */}
        <div className="space-y-2.5">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Account Details & Contact
          </p>

          <div className="rounded-xl border border-border/70 bg-secondary/50 divide-y divide-border/60 text-xs">
            {/* Full Name */}
            <div className="flex items-center justify-between p-3">
              <span className="flex items-center gap-2 text-muted-foreground font-medium">
                <User className="h-4 w-4 text-primary" />
                Full Name
              </span>
              <span className="font-semibold text-foreground">{fullName}</span>
            </div>

            {/* Email Address */}
            <div className="flex items-center justify-between p-3">
              <span className="flex items-center gap-2 text-muted-foreground font-medium">
                <Mail className="h-4 w-4 text-primary" />
                Email Address
              </span>
              <span className="font-mono text-[11px] text-foreground">{email}</span>
            </div>

            {/* Phone Number with In-place Edit */}
            <div className="p-3">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-muted-foreground font-medium">
                  <Phone className="h-4 w-4 text-primary" />
                  Phone Number
                </span>
                {!isEditingPhone && (
                  <div className="flex items-center gap-2">
                    <span id="current-phone-display" className="font-mono text-foreground font-medium">
                      {phone}
                    </span>
                    <button
                      id="edit-phone-btn"
                      type="button"
                      onClick={() => setIsEditingPhone(true)}
                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                    >
                      <Edit2 className="h-3 w-3" />
                      Edit
                    </button>
                  </div>
                )}
              </div>

              {isEditingPhone && (
                <form onSubmit={handleSavePhone} className="mt-2.5 flex items-center gap-2">
                  <input
                    id="phone-input"
                    type="tel"
                    required
                    value={phoneDraft}
                    onChange={(e) => setPhoneDraft(e.target.value)}
                    placeholder="+1 (555) 000-0000"
                    className="flex-1 rounded-lg border border-input bg-background px-3 py-1.5 text-xs text-foreground placeholder:text-muted-foreground focus-ring font-mono"
                  />
                  <button
                    id="save-phone-btn"
                    type="submit"
                    className="inline-flex items-center gap-1 rounded-lg bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground hover:opacity-90 transition-opacity"
                  >
                    <Check className="h-3.5 w-3.5" />
                    Save
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setPhoneDraft(phone)
                      setIsEditingPhone(false)
                    }}
                    className="rounded-lg border border-border px-2.5 py-1.5 text-xs text-muted-foreground hover:text-foreground"
                  >
                    Cancel
                  </button>
                </form>
              )}
            </div>

            {/* Role & Permissions */}
            <div className="flex items-center justify-between p-3">
              <span className="flex items-center gap-2 text-muted-foreground font-medium">
                <Shield className="h-4 w-4 text-indigo-500" />
                Assigned Role
              </span>
              <span className="font-semibold text-foreground capitalize">
                {role === 'admin' ? 'Administrator (Full Access)' : role}
              </span>
            </div>

            {/* Organization */}
            <div className="flex items-center justify-between p-3">
              <span className="flex items-center gap-2 text-muted-foreground font-medium">
                <Building className="h-4 w-4 text-purple-500" />
                Organization
              </span>
              <span className="font-mono text-[11px] text-foreground truncate max-w-[160px]">
                {orgId}
              </span>
            </div>

            {/* Session State */}
            <div className="flex items-center justify-between p-3">
              <span className="flex items-center gap-2 text-muted-foreground font-medium">
                <KeyRound className="h-4 w-4 text-amber-500" />
                Session State
              </span>
              <span className="flex items-center gap-1.5 font-medium text-healthy">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Active Authenticated Session
              </span>
            </div>

            {createdAt && (
              <div className="flex items-center justify-between p-3">
                <span className="flex items-center gap-2 text-muted-foreground font-medium">
                  <Calendar className="h-4 w-4 text-muted-foreground" />
                  Account Created
                </span>
                <span className="text-muted-foreground">
                  {new Date(createdAt).toLocaleDateString()}
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Security Status & Self-Service Account Deletion */}
        <div className="space-y-2.5">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Security &amp; Account Management
          </p>

          <div className="rounded-xl border border-border/80 bg-secondary/50 p-4 space-y-3">
            <div className="flex items-start gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-muted text-muted-foreground">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <h3 className="text-xs font-bold text-foreground">
                    2-Step Verification (TOTP)
                  </h3>
                  <span
                    id="two-factor-status-badge"
                    className="rounded-full bg-muted px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-muted-foreground"
                  >
                    Not Enabled
                  </span>
                </div>
                <p className="text-[11px] text-muted-foreground">
                  Server-enforced 2FA requires free open-source authenticator TOTP integration on the backend before activation. Sessions are currently protected by Argon2id hashing, brute-force rate limits, and Redis token revocation.
                </p>
              </div>
            </div>

            <div className="border-t border-border/60 pt-3">
              {!confirmingDelete ? (
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-foreground">Delete Account &amp; Data</p>
                    <p className="text-[11px] text-muted-foreground">
                      Permanently erase your user account and Copilot chat history.
                    </p>
                  </div>
                  <button
                    id="delete-account-btn"
                    type="button"
                    onClick={() => setConfirmingDelete(true)}
                    className="rounded-lg border border-critical/30 bg-critical/10 px-3 py-1.5 text-xs font-semibold text-critical hover:bg-critical hover:text-white transition-all shrink-0"
                  >
                    Delete Account
                  </button>
                </div>
              ) : (
                <form
                  id="delete-account-form"
                  onSubmit={handleDeleteAccount}
                  className="rounded-lg border border-critical/30 bg-critical/5 p-3 space-y-2.5 animate-fade-in"
                >
                  <div className="flex items-center gap-2 text-xs font-semibold text-critical">
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                    <span>Confirm Permanent Account Deletion</span>
                  </div>
                  <p className="text-[11px] text-muted-foreground">
                    Enter your current password to permanently delete your account and chat sessions.
                  </p>
                  <input
                    id="delete-account-password"
                    type="password"
                    required
                    value={deletePassword}
                    onChange={(e) => setDeletePassword(e.target.value)}
                    placeholder="Current password"
                    className="w-full rounded-lg border border-input bg-background px-3 py-1.5 text-xs text-foreground focus-ring"
                  />
                  {deleteError && (
                    <p className="text-[11px] text-critical" role="alert">
                      {deleteError}
                    </p>
                  )}
                  <div className="flex items-center gap-2">
                    <button
                      id="delete-account-confirm-btn"
                      type="submit"
                      disabled={deleting}
                      className="flex-1 rounded-lg bg-critical px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
                    >
                      {deleting ? 'Deleting…' : 'Permanently Delete'}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setConfirmingDelete(false)
                        setDeletePassword('')
                        setDeleteError(null)
                      }}
                      className="rounded-lg border border-border px-3 py-1.5 text-xs text-muted-foreground hover:text-foreground"
                    >
                      Cancel
                    </button>
                  </div>
                </form>
              )}
            </div>
          </div>
        </div>

        {/* Footer Actions: Log Out and Close buttons */}
        <div className="flex items-center justify-between pt-3 border-t border-border/80">
          <button
            id="profile-modal-logout-btn"
            type="button"
            onClick={onLogout}
            className="flex items-center gap-2 rounded-xl bg-critical/10 border border-critical/30 px-4 py-2 text-xs font-semibold text-critical hover:bg-critical hover:text-white transition-all shadow-sm focus-ring"
          >
            <LogOut className="h-4 w-4" />
            Log Out
          </button>

          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-border/80 bg-secondary/80 px-4 py-2 text-xs font-semibold text-foreground hover:bg-accent transition-colors focus-ring"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  )

  return createPortal(modalContent, document.body)
}
