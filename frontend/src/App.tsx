/**
 * App root — auth guard + editorial 1200px layout shell + router.
 */

import { useEffect, useRef, useState } from 'react'
import { Routes, Route, Navigate, useLocation } from 'react-router-dom'
import { ArrowUp } from 'lucide-react'
import { DateRangeProvider } from '@/store/date-range-context'
import { AmbientBackground } from '@/components/layout/ambient-background'
import { Sidebar } from '@/components/layout/sidebar'
import { TopBar } from '@/components/layout/top-bar'
import { Dashboard } from '@/pages/dashboard'
import { LoginPage } from '@/pages/login'
import { ForecastsPage } from '@/pages/forecasts'
import { InventoryPage } from '@/pages/inventory'
import { AlertsPage } from '@/pages/alerts'
import { CopilotPage } from '@/pages/copilot'
import { ReportsPage } from '@/pages/reports'
import { AdminPage } from '@/pages/admin'
import { ProfilePage } from '@/pages/profile'
import { getToken, trackVisit } from '@/api/auth'

/** Redirects to /login if no JWT token is stored. */
function RequireAuth({ children }: { children: React.ReactNode }) {
  if (!getToken()) {
    return <Navigate to="/login" replace />
  }
  return <>{children}</>
}

function AppShell() {
  const [sidebarOpen, setSidebarOpen] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 1024 : true,
  )
  const [showBackToTop, setShowBackToTop] = useState(false)

  useEffect(() => {
    const onScroll = () => setShowBackToTop((window.scrollY || 0) > 280)
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  return (
    <DateRangeProvider>
      <div className="relative min-h-screen flex flex-col bg-background text-foreground">
        <AmbientBackground variant="workspace" />
        <TopBar
          sidebarOpen={sidebarOpen}
          onToggleSidebar={() => setSidebarOpen((open) => !open)}
        />
        <div className="relative z-10 flex flex-1 min-h-0">
          <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />
          <div className="flex-1 flex flex-col min-w-0">
            <main className="flex-1 w-full">
              <div className="mx-auto max-w-[1200px] px-4 py-6 md:px-6 md:py-10">
                <Routes>
                  <Route path="/" element={<Navigate to="/dashboard" replace />} />
                  <Route path="/dashboard" element={<Dashboard />} />
                  <Route path="/copilot" element={<CopilotPage />} />
                  <Route path="/forecasts" element={<ForecastsPage />} />
                  <Route path="/inventory" element={<InventoryPage />} />
                  <Route path="/alerts" element={<AlertsPage />} />
                  <Route path="/reports" element={<ReportsPage />} />
                  <Route path="/import" element={<AdminPage />} />
                  <Route path="/admin" element={<AdminPage />} />
                  <Route path="/profile" element={<ProfilePage />} />
                </Routes>
              </div>
            </main>
            <footer className="mx-auto w-full max-w-[1200px] px-4 py-4 md:px-6 border-t border-border/70 flex flex-wrap items-center justify-between gap-2 font-sans text-[11px] text-muted-foreground">
              <span>QuantiText</span>
              <span>Inventory, lead-time, and cost figures are SYNTHETIC unless uploaded via Import Data.</span>
            </footer>
          </div>
        </div>

        {/* Floating Back to Top button */}
        <button
          id="back-to-top-btn"
          type="button"
          onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
          aria-label="Scroll back to top"
          className={`fixed bottom-6 right-6 z-40 flex h-10 w-10 items-center justify-center rounded-full border border-border bg-card/90 text-foreground shadow-lg backdrop-blur-md transition-all duration-300 hover:border-primary hover:text-primary focus-ring no-print ${
            showBackToTop
              ? 'opacity-100 translate-y-0 pointer-events-auto'
              : 'opacity-0 translate-y-4 pointer-events-none'
          }`}
        >
          <ArrowUp className="h-4 w-4" />
        </button>
      </div>
    </DateRangeProvider>
  )
}

function VisitTracker() {
  const location = useLocation()
  const lastTrackedRef = useRef<string>('')

  useEffect(() => {
    const tokenKey = getToken() ? 'auth' : 'anon'
    const visitKey = `${tokenKey}:${location.pathname}`
    if (lastTrackedRef.current === visitKey) return
    lastTrackedRef.current = visitKey
    void trackVisit(location.pathname)
  }, [location.pathname])

  return null
}

export default function App() {
  return (
    <>
      <VisitTracker />
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/*"
          element={
            <RequireAuth>
              <AppShell />
            </RequireAuth>
          }
        />
      </Routes>
    </>
  )
}
