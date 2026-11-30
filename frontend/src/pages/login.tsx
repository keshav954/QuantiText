/**
 * Login page — JWT authentication form with QuantiText Data-to-Decision Architecture Visualizer.
 *
 * Demonstrates the core project objective: transforming Raw Enterprise Data
 * into Actionable BI Insights & Prescriptive Decisions with a clean, professional aesthetic.
 */

import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { login } from '@/api/auth'
import { useTheme } from '@/store/theme-context'
import { cn } from '@/lib/utils'
import { Zap, Eye, EyeOff, Loader2, Sun, Moon, Info, Mail, Shield, FileText } from 'lucide-react'
import { AboutModal, ContactModal } from '@/components/common/about-contact-modal'
import { LegalModal } from '@/components/common/legal-modal'
import { Login3DBackground } from '@/components/layout/login-3d-background'
import {
  RawDataStreamPanel,
  BIInsightsPanel,
  TransformationPipelineStepper,
} from '@/components/layout/data-transformation-pipeline'

export function LoginPage() {
  const navigate = useNavigate()
  const { theme, toggleTheme } = useTheme()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [aboutOpen, setAboutOpen] = useState(false)
  const [contactOpen, setContactOpen] = useState(false)
  const [legalDoc, setLegalDoc] = useState<'privacy' | 'terms' | null>(null)

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      await login(email, password)
      navigate('/dashboard', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="relative min-h-screen flex flex-col justify-between items-center bg-background px-4 py-5 sm:py-7 transition-colors duration-200 overflow-x-hidden">
      {/* Light / Dark Mode Toggle Button */}
      <button
        id="login-theme-toggle"
        type="button"
        onClick={toggleTheme}
        className={cn(
          'fixed top-5 right-5 z-30 flex h-10 w-10 items-center justify-center rounded-xl',
          'border border-border/80 bg-card/90 shadow-md backdrop-blur-md',
          'text-foreground transition-all duration-200 hover:bg-accent hover:border-primary/40 focus-ring',
        )}
        aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
        title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
      >
        {theme === 'dark' ? (
          <Sun className="h-5 w-5 text-amber-400 transition-transform hover:rotate-45" />
        ) : (
          <Moon className="h-5 w-5 text-indigo-600 transition-transform hover:-rotate-12" />
        )}
      </button>

      {/* 3D Ambient Environment: floor grid, lighting, perspective depth */}
      <Login3DBackground />

      {/* Main Content Flow */}
      <div className="relative z-10 w-full max-w-7xl mx-auto flex flex-col items-center gap-4 sm:gap-5 my-auto">
        {/* ── Brand Watermark & Thesis Header (guaranteed zero clipping) ── */}
        <header className="flex flex-col items-center text-center select-none animate-fade-in pt-1">
          <span className="font-mono text-3xl sm:text-4xl md:text-5xl font-black tracking-[0.2em] sm:tracking-[0.25em] text-transparent bg-clip-text bg-gradient-to-b from-foreground/35 via-foreground/20 to-foreground/5 leading-none">
            QUANTITEXT
          </span>
          <div className="mt-2 inline-flex items-center gap-2 rounded-full border border-border/80 bg-card/85 dark:bg-card/70 px-3.5 py-1 text-[10px] sm:text-[11px] font-mono font-medium tracking-wider text-muted-foreground backdrop-blur-md shadow-sm">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
            <span className="text-foreground/90 font-semibold">CLOSED-LOOP</span>
            <span className="text-border">•</span>
            <span>DECISION INTELLIGENCE</span>
            <span className="text-border">•</span>
            <span>ENTERPRISE BI</span>
          </div>
        </header>

        {/* ── Responsive Pipeline Stepper for Tablet / Small Screen (Clean & Minimal) ── */}
        <div className="w-full max-w-md sm:max-w-xl xl:hidden">
          <TransformationPipelineStepper />
        </div>

        {/* ── Architecture Tripartite Layout: Raw Data ➔ Enlarged Login Core ➔ BI Insights ── */}
        <div className="flex items-center justify-center gap-6 2xl:gap-8 w-full">
          {/* Left Wing: Raw Enterprise Data Ingestion (Simple & Professional) */}
          <div className="hidden xl:flex flex-col items-center">
            <RawDataStreamPanel />
          </div>

          {/* Center: Enriched & Enlarged QuantiText AI Login Card */}
          <div className="w-full max-w-[460px] sm:max-w-[480px] animate-fade-in relative z-20">
            <div className="glass rounded-2xl p-8 sm:p-9 shadow-xl shadow-slate-900/5 dark:shadow-2xl dark:shadow-black/40 border border-border/80 dark:border-border/50 transition-colors">
              {/* Logo */}
              <div className="mb-6 sm:mb-7 text-center">
                <div className="mx-auto mb-3.5 flex h-14 w-14 sm:h-16 sm:w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 shadow-lg shadow-indigo-500/30">
                  <Zap className="h-8 w-8 sm:h-9 sm:w-9 text-white" />
                </div>
                <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-foreground">QuantiText</h1>
                <p className="mt-1.5 text-sm sm:text-base text-muted-foreground">
                  AI-powered Business Intelligence
                </p>
              </div>

              {/* Error Alert */}
              {error && (
                <div className="mb-4 rounded-lg border border-critical/30 bg-critical/10 px-4 py-3" role="alert">
                  <p className="text-sm font-medium text-critical">{error}</p>
                </div>
              )}

              {/* Form */}
              <form onSubmit={handleSubmit} className="space-y-4 sm:space-y-4.5" id="login-form">
                <div>
                  <label htmlFor="email" className="block text-sm font-semibold text-foreground mb-1.5">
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
                      'w-full rounded-xl border border-input bg-card px-3.5 py-2.5 sm:py-3 text-sm sm:text-base text-foreground',
                      'placeholder:text-muted-foreground focus-ring transition-colors',
                      'focus:border-primary',
                    )}
                    placeholder="you@example.com"
                  />
                </div>

                <div>
                  <label htmlFor="password" className="block text-sm font-semibold text-foreground mb-1.5">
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
                        'w-full rounded-xl border border-input bg-card px-3.5 py-2.5 sm:py-3 text-sm sm:text-base pr-10 text-foreground',
                        'placeholder:text-muted-foreground focus-ring transition-colors',
                        'focus:border-primary',
                      )}
                      placeholder="••••••••"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground focus-ring rounded p-1 transition-colors"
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
                    'w-full rounded-xl bg-primary px-4 py-3 text-sm sm:text-base font-semibold text-primary-foreground',
                    'transition-all duration-200 hover:opacity-90 active:scale-[0.98]',
                    'focus-ring disabled:opacity-50 disabled:cursor-not-allowed',
                    'shadow-lg shadow-primary/25',
                  )}
                >
                  {loading ? (
                    <span className="flex items-center justify-center gap-2">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Signing in…
                    </span>
                  ) : (
                    'Sign In'
                  )}
                </button>
              </form>

              {/* Dev-only setup hint (stripped in production builds) */}
              {import.meta.env.DEV && (
                <div className="mt-5 sm:mt-6 rounded-xl bg-secondary/80 border border-border/70 px-4 py-3">
                  <p className="text-xs text-muted-foreground text-center">
                    <span className="font-semibold text-foreground">Local Dev Mode:</span> Run{' '}
                    <code className="font-mono text-primary font-medium">python -m data.seed</code>{' '}
                    to initialize your local database and bootstrap admin credentials.
                  </p>
                </div>
              )}
            </div>

            {/* Synthetic data disclaimer */}
            <p className="mt-3.5 text-center text-xs text-muted-foreground">
              ⚠️ This system uses <span className="font-medium text-foreground">synthetic data</span> for demonstration.
            </p>
          </div>

          {/* Right Wing: Transformed BI Insights (Simple & Professional) */}
          <div className="hidden xl:flex flex-col items-center">
            <BIInsightsPanel />
          </div>
        </div>
      </div>

      {/* Bottom-left corner: About, Contact Us & Legal options */}
      <div className="fixed bottom-5 left-5 z-30 flex flex-wrap items-center gap-2">
        <button
          id="login-about-btn"
          type="button"
          onClick={() => setAboutOpen(true)}
          className={cn(
            'flex items-center gap-1.5 rounded-xl border border-border/80 bg-card/90 px-3 py-1.5',
            'text-xs font-medium text-muted-foreground shadow-sm backdrop-blur-md',
            'transition-all duration-200 hover:text-foreground hover:bg-accent hover:border-primary/40 focus-ring',
          )}
          aria-label="About QuantiText"
        >
          <Info className="h-3.5 w-3.5 text-primary" />
          <span>About</span>
        </button>

        <button
          id="login-contact-btn"
          type="button"
          onClick={() => setContactOpen(true)}
          className={cn(
            'flex items-center gap-1.5 rounded-xl border border-border/80 bg-card/90 px-3 py-1.5',
            'text-xs font-medium text-muted-foreground shadow-sm backdrop-blur-md',
            'transition-all duration-200 hover:text-foreground hover:bg-accent hover:border-primary/40 focus-ring',
          )}
          aria-label="Contact Us"
        >
          <Mail className="h-3.5 w-3.5 text-primary" />
          <span>Contact Us</span>
        </button>

        <button
          id="login-privacy-btn"
          type="button"
          onClick={() => setLegalDoc('privacy')}
          className={cn(
            'flex items-center gap-1.5 rounded-xl border border-border/80 bg-card/90 px-3 py-1.5',
            'text-xs font-medium text-muted-foreground shadow-sm backdrop-blur-md',
            'transition-all duration-200 hover:text-foreground hover:bg-accent hover:border-primary/40 focus-ring',
          )}
          aria-label="Privacy Policy"
        >
          <Shield className="h-3.5 w-3.5 text-primary" />
          <span>Privacy</span>
        </button>

        <button
          id="login-terms-btn"
          type="button"
          onClick={() => setLegalDoc('terms')}
          className={cn(
            'flex items-center gap-1.5 rounded-xl border border-border/80 bg-card/90 px-3 py-1.5',
            'text-xs font-medium text-muted-foreground shadow-sm backdrop-blur-md',
            'transition-all duration-200 hover:text-foreground hover:bg-accent hover:border-primary/40 focus-ring',
          )}
          aria-label="Terms of Service"
        >
          <FileText className="h-3.5 w-3.5 text-primary" />
          <span>Terms</span>
        </button>
      </div>

      {/* Individual Modals */}
      <AboutModal isOpen={aboutOpen} onClose={() => setAboutOpen(false)} />
      <ContactModal isOpen={contactOpen} onClose={() => setContactOpen(false)} />
      <LegalModal docType={legalDoc} onClose={() => setLegalDoc(null)} />
    </div>
  )
}
