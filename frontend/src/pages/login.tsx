/**
 * Login page — Editorial ink/ivory JWT authentication form (Sign In, Sign Up, Forgot/Reset Password).
 */

import { useState, type FormEvent } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { forgotPassword, login, resetPassword, signup } from '@/api/auth'
import { AmbientBackground } from '@/components/layout/ambient-background'
import { cn } from '@/lib/utils'
import { ArrowLeft, Eye, EyeOff, Loader2 } from 'lucide-react'

type AuthMode = 'login' | 'signup' | 'forgot' | 'reset'

export function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const initialToken = new URLSearchParams(location.search).get('reset_token') ?? ''

  const [mode, setMode] = useState<AuthMode>(initialToken ? 'reset' : 'login')
  const [fullName, setFullName] = useState('')
  const [companyName, setCompanyName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [resetToken, setResetToken] = useState(initialToken)
  const [newPassword, setNewPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [infoMsg, setInfoMsg] = useState<string | null>(null)

  const signInWith = async (targetEmail: string, targetPassword: string) => {
    setError(null)
    setInfoMsg(null)
    setLoading(true)
    try {
      await login(targetEmail, targetPassword)
      navigate('/dashboard', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    setInfoMsg(null)

    if (mode === 'forgot') {
      setLoading(true)
      try {
        const res = await forgotPassword(email)
        if (res.dev_reset_token) {
          setResetToken(res.dev_reset_token)
          setMode('reset')
          setInfoMsg('Reset code ready below. Choose your new password.')
        } else {
          setInfoMsg(res.message)
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unable to request password reset')
      } finally {
        setLoading(false)
      }
      return
    }

    if (mode === 'reset') {
      setLoading(true)
      try {
        await resetPassword(resetToken, newPassword)
        setResetToken('')
        setNewPassword('')
        setPassword('')
        setMode('login')
        setInfoMsg('Password updated. You can now sign in with your new password.')
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unable to reset password')
      } finally {
        setLoading(false)
      }
      return
    }

    if (mode === 'signup') {
      setLoading(true)
      try {
        await signup({
          email,
          password,
          full_name: fullName.trim() || 'User',
          company_name: companyName.trim() || undefined,
        })
        navigate('/dashboard', { replace: true })
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Account creation failed')
      } finally {
        setLoading(false)
      }
      return
    }

    await signInWith(email, password)
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-background p-4 overflow-hidden">
      <AmbientBackground variant="hero" />
      <div className="relative z-10 w-full max-w-md animate-fade-in">
        <div className="editorial-main-card relative overflow-hidden bg-card/85 backdrop-blur-xl p-8">
          <div
            className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-primary/70 to-transparent"
            aria-hidden="true"
          />
          {/* Wordmark */}
          <div className="mb-7 text-center">
            <h1 className="font-editorial text-4xl font-semibold tracking-tight text-foreground">
              Quanti<em className="italic font-normal text-primary">Text</em>
            </h1>
          </div>

          {/* Mode Switcher: Sign In vs Sign Up */}
          {(mode === 'login' || mode === 'signup') ? (
            <div className="mb-5 grid grid-cols-2 rounded-[8px] border border-border bg-muted/60 p-1" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={mode === 'login'}
                onClick={() => {
                  setMode('login')
                  setError(null)
                  setInfoMsg(null)
                }}
                className={cn(
                  'rounded-[6px] py-1.5 font-sans text-xs font-medium transition-colors focus-ring',
                  mode === 'login' ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground',
                )}
              >
                Sign In
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === 'signup'}
                onClick={() => {
                  setMode('signup')
                  setError(null)
                  setInfoMsg(null)
                  setEmail('')
                  setPassword('')
                }}
                className={cn(
                  'rounded-[6px] py-1.5 font-sans text-xs font-medium transition-colors focus-ring',
                  mode === 'signup' ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground',
                )}
              >
                Sign Up
              </button>
            </div>
          ) : (
            <div className="mb-5 flex items-center justify-between border-b border-border pb-3">
              <button
                type="button"
                onClick={() => {
                  setMode('login')
                  setError(null)
                  setInfoMsg(null)
                }}
                className="inline-flex items-center gap-1.5 font-sans text-xs text-muted-foreground hover:text-foreground focus-ring rounded"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Back to Sign In
              </button>
              <span className="editorial-micro-label text-primary">
                {mode === 'forgot' ? 'FORGOT PASSWORD' : 'RESET PASSWORD'}
              </span>
            </div>
          )}

          {/* Success / Info banner */}
          {infoMsg && (
            <div
              className="mb-4 rounded-[8px] border border-healthy/40 bg-healthy/10 px-4 py-3"
              role="status"
            >
              <p className="font-sans text-xs text-foreground">{infoMsg}</p>
            </div>
          )}

          {/* Error */}
          {error && (
            <div
              className="mb-4 rounded-[8px] border border-critical/40 bg-critical/10 px-4 py-3"
              role="alert"
            >
              <p className="font-sans text-xs text-critical">{error}</p>
            </div>
          )}

          {/* Form */}
          <form onSubmit={handleSubmit} className="space-y-4" id="login-form">
            {mode === 'signup' && (
              <>
                <div>
                  <label
                    htmlFor="full-name"
                    className="editorial-micro-label text-muted-foreground block mb-1.5"
                  >
                    Full Name
                  </label>
                  <input
                    id="full-name"
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    className={cn(
                      'w-full rounded-[8px] border border-input bg-background px-3 py-2.5 font-sans text-sm text-foreground',
                      'focus-ring transition-colors focus:border-primary',
                    )}
                  />
                </div>
                <div>
                  <label
                    htmlFor="company-name"
                    className="editorial-micro-label text-muted-foreground block mb-1.5"
                  >
                    Company Name (Optional)
                  </label>
                  <input
                    id="company-name"
                    type="text"
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                    className={cn(
                      'w-full rounded-[8px] border border-input bg-background px-3 py-2.5 font-sans text-sm text-foreground',
                      'focus-ring transition-colors focus:border-primary',
                    )}
                  />
                </div>
              </>
            )}

            {(mode === 'login' || mode === 'signup' || mode === 'forgot') && (
              <div>
                <label
                  htmlFor="email"
                  className="editorial-micro-label text-muted-foreground block mb-1.5"
                >
                  Email
                </label>
                <input
                  id="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className={cn(
                    'w-full rounded-[8px] border border-input bg-background px-3 py-2.5 font-sans text-sm text-foreground',
                    'focus-ring transition-colors focus:border-primary',
                  )}
                />
              </div>
            )}

            {(mode === 'login' || mode === 'signup') && (
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label
                    htmlFor="password"
                    className="editorial-micro-label text-muted-foreground block"
                  >
                    Password
                  </label>
                  {mode === 'login' && (
                    <button
                      id="forgot-password-link"
                      type="button"
                      onClick={() => {
                        setMode('forgot')
                        setError(null)
                        setInfoMsg(null)
                      }}
                      className="font-sans text-[11px] text-primary hover:underline focus-ring rounded"
                    >
                      Forgot password?
                    </button>
                  )}
                </div>
                <div className="relative">
                  <input
                    id="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className={cn(
                      'w-full rounded-[8px] border border-input bg-background px-3 py-2.5 font-sans text-sm text-foreground pr-10',
                      'focus-ring transition-colors focus:border-primary',
                    )}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground focus-ring rounded"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>
            )}

            {mode === 'reset' && (
              <>
                <div>
                  <label
                    htmlFor="reset-token"
                    className="editorial-micro-label text-muted-foreground block mb-1.5"
                  >
                    Reset Code
                  </label>
                  <input
                    id="reset-token"
                    type="text"
                    required
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    className="w-full rounded-[8px] border border-input bg-background px-3 py-2.5 font-sans text-sm text-foreground focus-ring transition-colors focus:border-primary"
                  />
                </div>
                <div>
                  <label
                    htmlFor="new-password"
                    className="editorial-micro-label text-muted-foreground block mb-1.5"
                  >
                    New Password (min 8 chars)
                  </label>
                  <div className="relative">
                    <input
                      id="new-password"
                      type={showPassword ? 'text' : 'password'}
                      required
                      minLength={8}
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      className="w-full rounded-[8px] border border-input bg-background px-3 py-2.5 font-sans text-sm text-foreground pr-10 focus-ring transition-colors focus:border-primary"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground focus-ring rounded"
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
              </>
            )}

            <button
              id="login-submit"
              type="submit"
              disabled={loading}
              className={cn(
                'w-full rounded-[8px] bg-primary px-4 py-2.5 font-sans text-xs font-semibold uppercase tracking-wider text-primary-foreground',
                'transition-opacity hover:opacity-90 focus-ring disabled:opacity-50 disabled:cursor-not-allowed',
              )}
            >
              {loading ? (
                <span className="flex items-center justify-center gap-2">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  {mode === 'signup'
                    ? 'Creating account…'
                    : mode === 'forgot'
                      ? 'Sending…'
                      : mode === 'reset'
                        ? 'Updating…'
                        : 'Signing in…'}
                </span>
              ) : mode === 'signup' ? (
                'Create Account'
              ) : mode === 'forgot' ? (
                'Send Reset Link'
              ) : mode === 'reset' ? (
                'Reset Password'
              ) : (
                'Sign In'
              )}
            </button>

            {mode === 'forgot' && (
              <div className="text-center pt-1">
                <button
                  type="button"
                  onClick={() => {
                    setMode('reset')
                    setError(null)
                    setInfoMsg(null)
                  }}
                  className="font-sans text-[11px] text-muted-foreground hover:text-foreground underline underline-offset-4 focus-ring rounded"
                >
                  Already have a reset code?
                </button>
              </div>
            )}
          </form>
        </div>
      </div>
    </div>
  )
}
