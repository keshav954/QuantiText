/**
 * Login page — Editorial ink/ivory JWT authentication form.
 * Includes quick-pick demo company buttons when debug/demo mode is enabled.
 */

import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { getDemoCompanies, login, signup, type CompanyOption } from '@/api/auth'
import { cn } from '@/lib/utils'
import { Eye, EyeOff, Loader2, Building2 } from 'lucide-react'

export function LoginPage() {
  const navigate = useNavigate()
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [fullName, setFullName] = useState('')
  const [companyName, setCompanyName] = useState('')
  const [email, setEmail] = useState('admin@demo.local')
  const [password, setPassword] = useState('admin123')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [demoCompanies, setDemoCompanies] = useState<CompanyOption[]>([])

  useEffect(() => {
    let active = true
    getDemoCompanies()
      .then((list) => {
        if (active && Array.isArray(list)) {
          setDemoCompanies(list)
        }
      })
      .catch(() => {
        // Ignore if backend is offline or demo endpoint is disabled
      })
    return () => {
      active = false
    }
  }, [])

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
          {/* Editorial Wordmark */}
          <div className="mb-8 text-center">
            <p className="editorial-micro-label text-primary mb-2">
              DECISION INTELLIGENCE WORKSPACE
            </p>
            <h1 className="font-editorial text-4xl font-semibold tracking-tight text-foreground">
              Quanti<em className="italic font-normal text-primary">Text</em>
            </h1>
            <p className="mt-2 font-mono text-xs text-muted-foreground">
              Closed-loop forecasting, anomaly detection &amp; read-only NL2SQL
            </p>
          </div>

          {/* Mode Switcher: Sign In vs Create ID */}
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
              Create ID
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
                    placeholder="Keshav Sharma"
                  />
                </div>
                <div>
                  <label
                    htmlFor="company-name"
                    className="editorial-micro-label text-muted-foreground block mb-1.5"
                  >
                    Company / Domain Workspace (Optional)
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
                    placeholder="Acme Retail Ltd."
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
                  {mode === 'signup' ? 'Creating ID…' : 'Signing in…'}
                </span>
              ) : mode === 'signup' ? (
                'Create ID & Save to Excel'
              ) : (
                'Sign In'
              )}
            </button>
          </form>

          {/* Quick-pick demo companies (only returned in debug/demo mode) */}
          {demoCompanies.length > 0 ? (
            <div className="mt-6 space-y-2.5 pt-5 border-t border-border">
              <div className="flex items-center justify-between font-mono text-[11px] text-muted-foreground">
                <span className="font-medium text-foreground flex items-center gap-1.5">
                  <Building2 className="h-3.5 w-3.5 text-primary" />
                  Quick Switch ({demoCompanies.length})
                </span>
                <span>pw: admin123</span>
              </div>
              <div className="grid grid-cols-1 gap-1.5 max-h-52 overflow-y-auto pr-1">
                {demoCompanies.map((company) => {
                  const targetEmail = company.admin_email ?? ''
                  return (
                    <button
                      key={company.id}
                      type="button"
                      disabled={loading || !targetEmail}
                      onClick={() => {
                        setEmail(targetEmail)
                        setPassword('admin123')
                        void signInWith(targetEmail, 'admin123')
                      }}
                      className={cn(
                        'flex items-center justify-between gap-2 rounded-[8px] border border-border bg-muted/40 px-3 py-2 text-left transition-colors',
                        'hover:bg-muted hover:border-primary/50 focus-ring disabled:opacity-50',
                        email === targetEmail && 'border-primary bg-primary/10',
                      )}
                    >
                      <div className="min-w-0">
                        <p className="font-serif text-sm font-medium text-foreground truncate">
                          {company.name}
                        </p>
                        <p className="font-mono text-[11px] text-muted-foreground truncate">
                          {targetEmail}
                        </p>
                      </div>
                      <span className="shrink-0 rounded bg-card border border-border px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
                        {company.source}
                      </span>
                    </button>
                  )
                })}
              </div>
            </div>
          ) : (
            <div className="mt-6 rounded-[8px] bg-muted/60 px-4 py-3">
              <p className="font-mono text-[11px] text-muted-foreground text-center">
                Demo mode credentials apply only when seeded locally (`python -m data.seed`).
              </p>
            </div>
          )}
        </div>

        <p className="mt-4 text-center font-mono text-[11px] text-muted-foreground">
          Seeded inventory, lead-time, and cost figures are SYNTHETIC for demonstration.
        </p>
      </div>
    </div>
  )
}
