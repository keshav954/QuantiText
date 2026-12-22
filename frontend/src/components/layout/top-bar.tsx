/**
 * Editorial TopBar (#15140F ink, 68px desktop height):
 * - Wordmark "Quanti" + italic "Text" in #E8A87C + Company Switcher
 * - Pill route tabs (Overview, Copilot, Forecasts, Inventory, Alerts, Reports, Admin)
 * - Date range selector, theme toggle, Compare ghost button, Export report filled button, Sign Out
 */

import { useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { format } from 'date-fns'
import {
  Building2,
  Calendar,
  Check,
  ChevronDown,
  Download,
  GitCompare,
  Loader2,
  LogOut,
  Moon,
  Printer,
  Sun,
  UserCog,
} from 'lucide-react'
import { getCompanies, getMe, logout, switchCompany, type CompanyOption } from '@/api/auth'
import { api } from '@/api/client'
import type { KPISummary, RevenueTrendResponse, TopProductsResponse } from '@/api/kpi'
import { fetchInventorySummary } from '@/api/inventory'
import { downloadAllDomainsExcel } from '@/api/reports'
import { useDateRange } from '@/store/date-range-context'
import { useTheme } from '@/store/theme-context'
import {
  exportDashboardCsv,
  exportDashboardJson,
  printDashboardReport,
} from '@/lib/export-report'
import { cn } from '@/lib/utils'

const NAV_TABS = [
  { to: '/dashboard', label: 'Overview' },
  { to: '/copilot', label: 'AI Chatbot' },
  { to: '/forecasts', label: 'Forecasts' },
  { to: '/inventory', label: 'Inventory' },
  { to: '/alerts', label: 'Alerts' },
  { to: '/reports', label: 'Reports' },
  { to: '/import', label: 'Import Data' },
]

const DATE_PRESETS = [
  { label: 'Last 7 days', days: 7 },
  { label: 'Last 30 days', days: 30 },
  { label: 'Last 90 days', days: 90 },
  { label: 'Last 365 days', days: 365 },
  { label: 'Last 3 years', days: 1095 },
  { label: 'Last 5 years', days: 1825 },
]

export function TopBar() {
  const { theme, toggleTheme } = useTheme()
  const { range, setRange, presetLabel, setPresetLabel } = useDateRange()
  const queryClient = useQueryClient()
  const location = useLocation()
  const navigate = useNavigate()

  const [showPresets, setShowPresets] = useState(false)
  const [showCompanies, setShowCompanies] = useState(false)
  const [showExport, setShowExport] = useState(false)
  const [switchingOrgId, setSwitchingOrgId] = useState<string | null>(null)
  const [exporting, setExporting] = useState(false)

  const compareActive =
    location.pathname === '/dashboard' &&
    new URLSearchParams(location.search).get('compare') === '1'

  const { data: user } = useQuery({
    queryKey: ['auth', 'me'],
    queryFn: getMe,
    staleTime: 10 * 60_000,
    retry: false,
  })

  const { data: companies = [] } = useQuery({
    queryKey: ['auth', 'companies'],
    queryFn: getCompanies,
    staleTime: 10 * 60_000,
    retry: false,
  })

  const activeCompanyName =
    user?.org_name ??
    companies.find((c) => c.id === user?.org_id)?.name ??
    'Organization'

  const handleSwitchCompany = async (company: CompanyOption) => {
    if (company.id === user?.org_id) {
      setShowCompanies(false)
      return
    }
    setSwitchingOrgId(company.id)
    try {
      await switchCompany(company.id)
      queryClient.clear()
      window.location.reload()
    } finally {
      setSwitchingOrgId(null)
      setShowCompanies(false)
    }
  }

  const handlePreset = (label: string, days: number) => {
    const to = new Date()
    const from = new Date()
    from.setDate(from.getDate() - days)
    setRange({ from, to })
    setPresetLabel(label)
    setShowPresets(false)
  }

  const toggleCompare = () => {
    if (location.pathname !== '/dashboard') {
      navigate('/dashboard?compare=1')
      return
    }
    navigate(compareActive ? '/dashboard' : '/dashboard?compare=1', { replace: true })
  }

  const buildSnapshotAndExport = async (mode: 'json' | 'csv') => {
    setExporting(true)
    setShowExport(false)
    try {
      const start = format(range.from, 'yyyy-MM-dd')
      const end = format(range.to, 'yyyy-MM-dd')
      const [kpi, inventory, top, trend] = await Promise.all([
        api.get<KPISummary>(`/kpi/summary?start_date=${start}&end_date=${end}`).catch(() => null),
        fetchInventorySummary().catch(() => null),
        api.get<TopProductsResponse>('/kpi/top-products?limit=10').catch(() => null),
        api
          .get<RevenueTrendResponse>(`/kpi/revenue-trend?start_date=${start}&end_date=${end}`)
          .catch(() => null),
      ])
      const snapshot = {
        company: activeCompanyName,
        periodStart: start,
        periodEnd: end,
        generatedAt: new Date().toISOString(),
        kpi,
        inventory,
        topProducts: top?.products ?? [],
        revenueTrend: trend?.data ?? [],
      }
      if (mode === 'json') {
        exportDashboardJson(snapshot)
      } else {
        exportDashboardCsv(snapshot)
      }
    } finally {
      setExporting(false)
    }
  }

  return (
    <header className="relative z-30 bg-[#15140F] text-[#F7F4EE] border-b border-[#2C2820] no-print">
      <div className="mx-auto max-w-[1200px] px-4 md:px-6">
        {/* Primary 68px bar */}
        <div className="flex min-h-[68px] items-center justify-between gap-3">
          {/* Left: Wordmark + Company Switcher */}
          <div className="flex items-center gap-3 min-w-0">
            <NavLink
              to="/dashboard"
              className="font-editorial text-xl font-semibold tracking-tight text-[#F7F4EE] shrink-0 focus-ring rounded"
            >
              Quanti<em className="italic font-normal text-[#E8A87C]">Text</em>
            </NavLink>

            <div className="relative">
              {companies.length > 1 ? (
                <>
                  <button
                    id="company-switcher"
                    type="button"
                    onClick={() => {
                      setShowCompanies(!showCompanies)
                      setShowPresets(false)
                      setShowExport(false)
                    }}
                    className="flex items-center gap-1.5 rounded-[8px] border border-[#3D382E] bg-[#1E1C16] px-2.5 py-1.5 font-mono text-[11px] text-[#F7F4EE] hover:border-[#E8A87C]/60 transition-colors focus-ring"
                    aria-expanded={showCompanies}
                    aria-haspopup="listbox"
                    aria-label={`Switch company workspace (current: ${activeCompanyName})`}
                  >
                    <Building2 className="h-3.5 w-3.5 text-[#E8A87C] shrink-0" />
                    <span className="max-w-[115px] sm:max-w-[155px] truncate">
                      {activeCompanyName}
                    </span>
                    <ChevronDown
                      className={cn(
                        'h-3 w-3 text-[#B5AEA0] transition-transform',
                        showCompanies && 'rotate-180',
                      )}
                    />
                  </button>

                  {showCompanies && (
                    <>
                      <div
                        className="fixed inset-0 z-40"
                        onClick={() => setShowCompanies(false)}
                      />
                      <div className="absolute left-0 top-full z-50 mt-2 w-72 sm:w-80 rounded-[14px] border border-border bg-popover p-2 text-popover-foreground shadow-2xl">
                        <p className="editorial-micro-label px-2.5 py-1.5 text-muted-foreground">
                          Switch Company Workspace
                        </p>
                        <div className="space-y-1 max-h-80 overflow-y-auto">
                          {companies.map((company) => {
                            const isActive = company.id === user?.org_id
                            const isBusy = switchingOrgId === company.id
                            return (
                              <button
                                key={company.id}
                                type="button"
                                disabled={Boolean(switchingOrgId)}
                                onClick={() => void handleSwitchCompany(company)}
                                className={cn(
                                  'flex w-full items-center justify-between gap-2 rounded-[8px] px-2.5 py-2 text-left transition-colors hover:bg-muted focus-ring',
                                  isActive && 'bg-primary/10',
                                )}
                              >
                                <div className="min-w-0">
                                  <div className="flex items-center gap-2">
                                    <span
                                      className={cn(
                                        'font-serif text-sm font-medium truncate',
                                        isActive ? 'text-primary' : 'text-foreground',
                                      )}
                                    >
                                      {company.name}
                                    </span>
                                    <span className="shrink-0 rounded bg-muted px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
                                      {company.source}
                                    </span>
                                  </div>
                                  {company.admin_email && (
                                    <p className="font-mono text-[11px] text-muted-foreground truncate">
                                      {company.admin_email}
                                    </p>
                                  )}
                                </div>
                                {isBusy ? (
                                  <Loader2 className="h-4 w-4 animate-spin text-primary shrink-0" />
                                ) : isActive ? (
                                  <Check className="h-4 w-4 text-primary shrink-0" />
                                ) : null}
                              </button>
                            )
                          })}
                        </div>
                      </div>
                    </>
                  )}
                </>
              ) : (
                <div className="flex items-center gap-1.5 rounded-[8px] border border-[#3D382E] bg-[#1E1C16] px-2.5 py-1.5 font-mono text-[11px] text-[#F7F4EE]">
                  <Building2 className="h-3.5 w-3.5 text-[#E8A87C] shrink-0" />
                  <span className="max-w-[140px] truncate">{activeCompanyName}</span>
                </div>
              )}
            </div>
          </div>

          {/* Center: Pill tabs (desktop inline) */}
          <nav
            className="hidden lg:flex items-center gap-1 overflow-x-auto py-1"
            aria-label="Primary navigation"
          >
            {NAV_TABS.map((tab) => (
              <NavLink
                key={tab.to}
                to={tab.to}
                className={({ isActive }) =>
                  cn(
                    'rounded-full px-3 py-1.5 font-mono text-xs transition-colors whitespace-nowrap focus-ring',
                    isActive
                      ? 'bg-[#F7F4EE] text-[#15140F] font-medium'
                      : 'text-[#B5AEA0] hover:text-[#F7F4EE] hover:bg-[#26231B]',
                  )
                }
              >
                {tab.label}
              </NavLink>
            ))}
          </nav>

          {/* Right: Date preset (md+), Compare ghost, Export filled, Theme, Sign out */}
          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            {/* Date range picker (desktop) */}
            <div className="relative hidden md:block">
              <button
                id="date-range-picker"
                type="button"
                onClick={() => {
                  setShowPresets(!showPresets)
                  setShowCompanies(false)
                  setShowExport(false)
                }}
                className="flex items-center gap-1.5 rounded-[8px] border border-[#3D382E] bg-[#1E1C16] px-2.5 py-1.5 font-mono text-[11px] text-[#F7F4EE] hover:border-[#E8A87C]/60 transition-colors focus-ring"
                aria-expanded={showPresets}
                aria-haspopup="listbox"
                aria-label={`Date range: ${presetLabel}`}
              >
                <Calendar className="h-3.5 w-3.5 text-[#E8A87C]" />
                <span>{presetLabel}</span>
                <ChevronDown className="h-3 w-3 text-[#B5AEA0]" />
              </button>

              {showPresets && (
                <>
                  <div className="fixed inset-0 z-40" onClick={() => setShowPresets(false)} />
                  <div className="absolute right-0 top-full z-50 mt-2 w-48 rounded-[14px] border border-border bg-popover p-1.5 text-popover-foreground shadow-2xl">
                    {DATE_PRESETS.map(({ label, days }) => (
                      <button
                        key={label}
                        type="button"
                        onClick={() => handlePreset(label, days)}
                        className={cn(
                          'flex w-full items-center rounded-[8px] px-3 py-1.5 font-mono text-xs transition-colors hover:bg-muted focus-ring',
                          presetLabel === label
                            ? 'bg-primary/10 text-primary font-semibold'
                            : 'text-foreground',
                        )}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </>
              )}
            </div>

            {/* Compare ghost button */}
            <button
              id="compare-toggle-btn"
              type="button"
              onClick={toggleCompare}
              className={cn(
                'hidden sm:inline-flex items-center gap-1.5 rounded-[8px] border px-2.5 py-1.5 font-mono text-xs transition-colors focus-ring',
                compareActive
                  ? 'border-[#E8A87C] bg-[#E8A87C]/15 text-[#E8A87C]'
                  : 'border-[#3D382E] text-[#F7F4EE] hover:bg-[#26231B]',
              )}
            >
              <GitCompare className="h-3.5 w-3.5" />
              <span>Compare</span>
            </button>

            {/* Export report light filled button */}
            <div className="relative">
              <button
                id="export-report-btn"
                type="button"
                onClick={() => {
                  setShowExport(!showExport)
                  setShowCompanies(false)
                  setShowPresets(false)
                }}
                disabled={exporting}
                className="inline-flex items-center gap-1.5 rounded-[8px] bg-[#F7F4EE] px-2.5 sm:px-3 py-1.5 font-mono text-xs font-medium text-[#15140F] hover:bg-[#EFE9DD] transition-colors focus-ring disabled:opacity-60"
                aria-expanded={showExport}
                aria-haspopup="menu"
              >
                <Download className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Export report</span>
                <span className="sm:hidden">Export</span>
              </button>

              {showExport && (
                <>
                  <div className="fixed inset-0 z-40" onClick={() => setShowExport(false)} />
                  <div
                    role="menu"
                    className="absolute right-0 top-full z-50 mt-2 w-48 rounded-[14px] border border-border bg-popover p-1.5 text-popover-foreground shadow-2xl"
                  >
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setShowExport(false)
                        setExporting(true)
                        downloadAllDomainsExcel().finally(() => setExporting(false))
                      }}
                      className="flex w-full items-center gap-2 rounded-[8px] px-3 py-2 font-mono text-xs text-foreground hover:bg-muted focus-ring"
                    >
                      <Download className="h-3.5 w-3.5 text-primary" />
                      Save to Excel (.xlsx)
                    </button>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => void buildSnapshotAndExport('json')}
                      className="flex w-full items-center gap-2 rounded-[8px] px-3 py-2 font-mono text-xs text-foreground hover:bg-muted focus-ring"
                    >
                      <Download className="h-3.5 w-3.5 text-primary" />
                      Export JSON
                    </button>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => void buildSnapshotAndExport('csv')}
                      className="flex w-full items-center gap-2 rounded-[8px] px-3 py-2 font-mono text-xs text-foreground hover:bg-muted focus-ring"
                    >
                      <Download className="h-3.5 w-3.5 text-primary" />
                      Export CSV
                    </button>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setShowExport(false)
                        printDashboardReport()
                      }}
                      className="flex w-full items-center gap-2 rounded-[8px] px-3 py-2 font-mono text-xs text-foreground hover:bg-muted focus-ring"
                    >
                      <Printer className="h-3.5 w-3.5 text-primary" />
                      Print / Save PDF
                    </button>
                  </div>
                </>
              )}
            </div>

            {/* Theme toggle */}
            <button
              id="theme-toggle"
              type="button"
              onClick={toggleTheme}
              className="flex h-8 w-8 items-center justify-center rounded-[8px] border border-[#3D382E] bg-[#1E1C16] text-[#F7F4EE] hover:border-[#E8A87C]/60 transition-colors focus-ring"
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
            >
              {theme === 'dark' ? (
                <Sun className="h-3.5 w-3.5 text-[#E8A87C]" />
              ) : (
                <Moon className="h-3.5 w-3.5 text-[#E8A87C]" />
              )}
            </button>

            {/* Edit Profile */}
            <button
              id="edit-profile-btn"
              type="button"
              onClick={() => navigate('/profile')}
              className="flex h-8 w-8 items-center justify-center rounded-[8px] border border-[#3D382E] bg-[#1E1C16] text-[#F7F4EE] hover:border-[#E8A87C]/60 transition-colors focus-ring"
              aria-label="Edit profile"
              title={user ? `Edit Profile (${user.full_name})` : 'Edit Profile'}
            >
              <UserCog className="h-3.5 w-3.5 text-[#E8A87C]" />
            </button>

            {/* Sign out */}
            <button
              id="logout-btn"
              type="button"
              onClick={logout}
              className="flex h-8 w-8 items-center justify-center rounded-[8px] border border-[#3D382E] bg-[#1E1C16] text-[#B5AEA0] hover:text-[#F7F4EE] hover:border-[#E8A87C]/60 transition-colors focus-ring"
              aria-label="Sign out"
              title={user ? `Sign out (${user.email})` : 'Sign out'}
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        {/* Mobile/tablet horizontally scrollable tabs + date button */}
        <div className="flex lg:hidden items-center justify-between gap-2 pb-2.5 pt-0.5 border-t border-[#26231B]">
          <nav
            className="flex items-center gap-1 overflow-x-auto py-1 flex-1"
            aria-label="Mobile navigation"
          >
            {NAV_TABS.map((tab) => (
              <NavLink
                key={tab.to}
                to={tab.to}
                className={({ isActive }) =>
                  cn(
                    'rounded-full px-3 py-1 font-mono text-[11px] transition-colors whitespace-nowrap focus-ring',
                    isActive
                      ? 'bg-[#F7F4EE] text-[#15140F] font-medium'
                      : 'text-[#B5AEA0] hover:text-[#F7F4EE]',
                  )
                }
              >
                {tab.label}
              </NavLink>
            ))}
          </nav>

          <button
            type="button"
            onClick={toggleCompare}
            className={cn(
              'sm:hidden shrink-0 rounded-[8px] border px-2 py-1 font-mono text-[11px] focus-ring',
              compareActive
                ? 'border-[#E8A87C] text-[#E8A87C]'
                : 'border-[#3D382E] text-[#B5AEA0]',
            )}
            aria-label="Toggle compare mode"
          >
            Compare
          </button>
        </div>
      </div>
    </header>
  )
}
