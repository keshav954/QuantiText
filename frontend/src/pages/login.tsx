/**
 * Login page — Editorial ink/ivory JWT authentication form.
 * Includes quick-pick demo company buttons when debug/demo mode is enabled.
 */

import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { login, signup } from '@/api/auth'
import { cn } from '@/lib/utils'
import { Eye, EyeOff, Loader2 } from 'lucide-react'

export function LoginPage() {
  const navigate = useNavigate()
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [fullName, setFullName] = useState('')
  const [companyName, setCompanyName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const signInWith = async (targetEmail: string, targetPassword: string) => {
    setError(null)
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
    if (mode === 'signup') {
      setError(null)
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
    <div className="flex min-h-screen items-center justify-center bg-background p-4">
      <div className="w-full max-w-md animate-fade-in">
        <div className="editorial-main-card p-8">
          {/* Wordmark */}
          <div className="mb-7 text-center">
            <h1 className="font-editorial text-4xl font-semibold tracking-tight text-foreground">
              Quanti<em className="italic font-normal text-primary">Text</em>
            </h1>
          </div>

          {/* Mode Switcher: Sign In vs Sign Up */}
          <div className="mb-5 grid grid-cols-2 rounded-[8px] border border-border bg-muted/60 p-1" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              onClick={() => {
                setMode('login')
                setError(null)
              }}
              className={cn(
                'rounded-[6px] py-1.5 font-mono text-xs font-medium transition-colors focus-ring',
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
                setEmail('')
                setPassword('')
              }}
              className={cn(
                'rounded-[6px] py-1.5 font-mono text-xs font-medium transition-colors focus-ring',
                mode === 'signup' ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground',
              )}
            >
              Sign Up
            </button>
          </div>

          {/* Error */}
          {error && (
            <div
              className="mb-4 rounded-[8px] border border-critical/40 bg-critical/10 px-4 py-3"
              role="alert"
            >
              <p className="font-mono text-xs text-critical">{error}</p>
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
                      'w-full rounded-[8px] border border-input bg-background px-3 py-2.5 font-mono text-sm text-foreground',
                      'placeholder:text-muted-foreground focus-ring transition-colors focus:border-primary',
                    )}
                    placeholder="Your name"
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
                      'w-full rounded-[8px] border border-input bg-background px-3 py-2.5 font-mono text-sm text-foreground',
                      'placeholder:text-muted-foreground focus-ring transition-colors focus:border-primary',
                    )}
                    placeholder="Company name"
                  />
                </div>
              </>
            )}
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
                  'w-full rounded-[8px] border border-input bg-background px-3 py-2.5 font-mono text-sm text-foreground',
                  'placeholder:text-muted-foreground focus-ring transition-colors',
                  'focus:border-primary',
                )}
                placeholder="you@example.com"
              />
            </div>

            <div>
              <label
                htmlFor="password"
                className="editorial-micro-label text-muted-foreground block mb-1.5"
              >
                Password
              </label>
              <div className="relative">
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className={cn(
                    'w-full rounded-[8px] border border-input bg-background px-3 py-2.5 font-mono text-sm text-foreground pr-10',
                    'placeholder:text-muted-foreground focus-ring transition-colors',
                    'focus:border-primary',
                  )}
                  placeholder="••••••••"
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

            <button
              id="login-submit"
              type="submit"
              disabled={loading}
              className={cn(
                'w-full rounded-[8px] bg-primary px-4 py-2.5 font-mono text-xs font-semibold uppercase tracking-wider text-primary-foreground',
                'transition-opacity hover:opacity-90 focus-ring disabled:opacity-50 disabled:cursor-not-allowed',
              )}
            >
              {loading ? (
                <span className="flex items-center justify-center gap-2">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  {mode === 'signup' ? 'Creating account…' : 'Signing in…'}
                </span>
              ) : mode === 'signup' ? (
                'Create Account'
              ) : (
                'Sign In'
              )}
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
