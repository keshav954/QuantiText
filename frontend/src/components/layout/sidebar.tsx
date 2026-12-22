/**
 * Collapsible Sidebar — houses all navigation links, company selector,
 * date range preset, compare mode, export actions, and theme toggle.
 * Opened and closed via the 3-line Menu button in TopBar.
 */

import { useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { format } from 'date-fns'
import {
  Bell,
  Building2,
  Calendar,
  Check,
  ChevronDown,
  Coins,
  Download,
  FileBarChart2,
  GitCompare,
  LayoutDashboard,
  Loader2,
  MessageSquare,
  Moon,
  Package,
  Printer,
  Sun,
  TrendingUp,
  Upload,
  X,
} from 'lucide-react'
import { getCompanies, getMe, switchCompany, type CompanyOption } from '@/api/auth'
import { api } from '@/api/client'
import type { KPISummary, RevenueTrendResponse, TopProductsResponse } from '@/api/kpi'
import { fetchInventorySummary } from '@/api/inventory'
import { downloadAllDomainsExcel } from '@/api/reports'
import { useDateRange } from '@/store/date-range-context'
import { useTheme } from '@/store/theme-context'
import { useCurrency } from '@/store/currency-context'
import { POPULAR_CURRENCY_CODES } from '@/lib/currencies'
import {
  exportDashboardCsv,
  exportDashboardJson,
  printDashboardReport,
} from '@/lib/export-report'
import { cn } from '@/lib/utils'

interface SidebarProps {
  isOpen: boolean
  onClose: () => void
}

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Overview', icon: LayoutDashboard },
  { to: '/copilot', label: 'AI Chatbot', icon: MessageSquare },
  { to: '/forecasts', label: 'Forecasts', icon: TrendingUp },
  { to: '/inventory', label: 'Inventory', icon: Package },
  { to: '/alerts', label: 'Alerts', icon: Bell },
  { to: '/reports', label: 'Reports', icon: FileBarChart2 },
  { to: '/import', label: 'Import Data', icon: Upload },
]

const DATE_PRESETS = [
  { label: 'Last 7 days', days: 7 },
  { label: 'Last 30 days', days: 30 },
  { label: 'Last 90 days', days: 90 },
  { label: 'Last 365 days', days: 365 },
  { label: 'Last 3 years', days: 1095 },
  { label: 'Last 5 years', days: 1825 },
]

export function Sidebar({ isOpen, onClose }: SidebarProps) {
  const { theme, toggleTheme } = useTheme()
  const { currency, setCurrency, currencies } = useCurrency()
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
    } else {
      navigate(compareActive ? '/dashboard' : '/dashboard?compare=1', { replace: true })
    }
    if (typeof window !== 'undefined' && window.innerWidth < 1024) {
      onClose()
    }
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

  const handleNavClick = () => {
    if (typeof window !== 'undefined' && window.innerWidth < 1024) {
      onClose()
    }
  }

  return (
    <>
      {/* Mobile / small-screen backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 lg:hidden no-print"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <aside
        id="app-sidebar"
        aria-label="Sidebar navigation"
        aria-hidden={!isOpen}
        className={cn(
          'no-print fixed lg:static inset-y-0 left-0 z-50 flex flex-col bg-[#15140F] text-[#F7F4EE] border-r border-[#2C2820] transition-all duration-200 ease-out shrink-0 overflow-hidden',
          isOpen
            ? 'w-64 translate-x-0 opacity-100'
            : 'w-64 -translate-x-full lg:w-0 lg:translate-x-0 lg:border-r-0 opacity-0 pointer-events-none',
        )}
      >
        <div className="flex flex-col h-full w-64 overflow-y-auto px-3.5 py-4 space-y-5">
          {/* Mobile sidebar header + close button */}
          <div className="flex items-center justify-between lg:hidden pb-2 border-b border-[#26231B]">
            <span className="font-editorial text-lg font-semibold tracking-tight text-[#F7F4EE]">
              Quanti<em className="italic font-normal text-[#E8A87C]">Text</em>
            </span>
            <button
              type="button"
              onClick={onClose}
              className="flex h-8 w-8 items-center justify-center rounded-[8px] border border-[#3D382E] bg-[#1E1C16] text-[#B5AEA0] hover:text-[#F7F4EE] focus-ring"
              aria-label="Close sidebar"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* Company / Workspace indicator */}
          <div>
            <p className="px-2 pb-1.5 font-sans text-[10px] uppercase tracking-wider text-[#B5AEA0]">
              Workspace
            </p>
            {companies.length > 1 ? (
              <div className="relative">
                <button
                  id="company-switcher"
                  type="button"
                  onClick={() => setShowCompanies(!showCompanies)}
                  className="flex w-full items-center justify-between gap-2 rounded-[8px] border border-[#3D382E] bg-[#1E1C16] px-2.5 py-2.5 font-sans text-sm text-[#F7F4EE] hover:border-[#E8A87C]/60 transition-colors focus-ring"
                  aria-expanded={showCompanies}
                >
                  <span className="flex items-center gap-2 min-w-0">
                    <Building2 className="h-3.5 w-3.5 text-[#E8A87C] shrink-0" />
                    <span className="truncate">{activeCompanyName}</span>
                  </span>
                  <ChevronDown
                    className={cn(
                      'h-3.5 w-3.5 text-[#B5AEA0] transition-transform shrink-0',
                      showCompanies && 'rotate-180',
                    )}
                  />
                </button>
                {showCompanies && (
                  <div className="mt-1.5 space-y-1 rounded-[10px] border border-[#3D382E] bg-[#1E1C16] p-1.5 max-h-56 overflow-y-auto">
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
                            'flex w-full items-center justify-between gap-2 rounded-[6px] px-2 py-1.5 text-left transition-colors hover:bg-[#26231B]',
                            isActive && 'bg-[#2C2820] text-[#E8A87C]',
                          )}
                        >
                          <div className="min-w-0">
                            <p className="font-serif text-xs font-medium truncate">
                              {company.name}
                            </p>
                            {company.admin_email && (
                              <p className="font-sans text-[10px] text-[#B5AEA0] truncate">
                                {company.admin_email}
                              </p>
                            )}
                          </div>
                          {isBusy ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin shrink-0" />
                          ) : isActive ? (
                            <Check className="h-3.5 w-3.5 shrink-0" />
                          ) : null}
                        </button>
                      )
                    })}
                  </div>
                )}
              </div>
            ) : (
              <div className="flex items-center gap-2 rounded-[8px] border border-[#3D382E] bg-[#1E1C16] px-2.5 py-2 font-sans text-xs text-[#F7F4EE]">
                <Building2 className="h-3.5 w-3.5 text-[#E8A87C] shrink-0" />
                <span className="truncate">{activeCompanyName}</span>
              </div>
            )}
          </div>

          {/* Primary Navigation Links */}
          <nav className="space-y-1 flex-1" aria-label="Primary navigation">
            <p className="px-2 pb-1.5 font-sans text-[10px] uppercase tracking-wider text-[#B5AEA0]">
              Menu
            </p>
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                onClick={handleNavClick}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-[8px] px-3 py-2.5 font-sans text-sm transition-colors focus-ring',
                    isActive
                      ? 'bg-[#F7F4EE] text-[#15140F] font-semibold'
                      : 'text-[#D6D0C4] hover:text-[#F7F4EE] hover:bg-[#26231B]',
                  )
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>

          {/* Controls: Currency, Date Range, Compare, Export / Save to Excel, Theme */}
          <div className="space-y-2.5 pt-3 border-t border-[#26231B]">
            <p className="px-2 pb-0.5 font-sans text-[11px] font-semibold uppercase tracking-wider text-[#B5AEA0]">
              Tools &amp; Export
            </p>

            {/* World Currency selector */}
            <div className="rounded-[8px] border border-[#3D382E] bg-[#1E1C16] px-2.5 py-2">
              <label
                htmlFor="sidebar-currency-select"
                className="flex items-center gap-1.5 font-sans text-[11px] font-medium uppercase tracking-wider text-[#B5AEA0] mb-1"
              >
                <Coins className="h-3.5 w-3.5 text-[#E8A87C]" />
                Currency
              </label>
              <select
                id="sidebar-currency-select"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="w-full rounded-[6px] border border-[#3D382E] bg-[#15140F] px-2 py-1.5 font-sans text-sm text-[#F7F4EE] focus-ring"
              >
                <optgroup label="Popular Currencies">
                  {currencies
                    .filter((c) => (POPULAR_CURRENCY_CODES as readonly string[]).includes(c.code))
                    .map((c) => (
                      <option key={`pop-${c.code}`} value={c.code}>
                        {c.label}
                      </option>
                    ))}
                </optgroup>
                <optgroup label="All World Currencies">
                  {currencies.map((c) => (
                    <option key={c.code} value={c.code}>
                      {c.label}
                    </option>
                  ))}
                </optgroup>
              </select>
            </div>

            {/* Date range preset */}
            <div>
              <button
                id="date-range-picker"
                type="button"
                onClick={() => {
                  setShowPresets(!showPresets)
                  setShowExport(false)
                }}
                className="flex w-full items-center justify-between gap-2 rounded-[8px] border border-[#3D382E] bg-[#1E1C16] px-2.5 py-2.5 font-sans text-sm text-[#F7F4EE] hover:border-[#E8A87C]/60 transition-colors focus-ring"
                aria-expanded={showPresets}
              >
                <span className="flex items-center gap-2">
                  <Calendar className="h-3.5 w-3.5 text-[#E8A87C]" />
                  <span>{presetLabel}</span>
                </span>
                <ChevronDown
                  className={cn(
                    'h-3.5 w-3.5 text-[#B5AEA0] transition-transform',
                    showPresets && 'rotate-180',
                  )}
                />
              </button>
              {showPresets && (
                <div className="mt-1.5 space-y-0.5 rounded-[10px] border border-[#3D382E] bg-[#1E1C16] p-1.5">
                  {DATE_PRESETS.map(({ label, days }) => (
                    <button
                      key={label}
                      type="button"
                      onClick={() => handlePreset(label, days)}
                      className={cn(
                        'flex w-full items-center justify-between rounded-[6px] px-2.5 py-1.5 font-sans text-[11px] transition-colors',
                        presetLabel === label
                          ? 'bg-[#2C2820] text-[#E8A87C] font-medium'
                          : 'text-[#B5AEA0] hover:text-[#F7F4EE] hover:bg-[#26231B]',
                      )}
                    >
                      <span>{label}</span>
                      {presetLabel === label && <Check className="h-3 w-3" />}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Compare toggle */}
            <button
              id="compare-toggle-btn"
              type="button"
              onClick={toggleCompare}
              className={cn(
                'flex w-full items-center gap-2 rounded-[8px] border px-2.5 py-2.5 font-sans text-sm transition-colors focus-ring',
                compareActive
                  ? 'border-[#E8A87C] bg-[#E8A87C]/15 text-[#E8A87C]'
                  : 'border-[#3D382E] bg-[#1E1C16] text-[#F7F4EE] hover:border-[#E8A87C]/60',
              )}
              aria-pressed={compareActive}
            >
              <GitCompare className="h-3.5 w-3.5 text-[#E8A87C]" />
              <span>Compare Periods</span>
            </button>

            {/* Export report / Save to Excel */}
            <div>
              <button
                id="export-report-btn"
                type="button"
                disabled={exporting}
                onClick={() => {
                  setShowExport(!showExport)
                  setShowPresets(false)
                }}
                className="flex w-full items-center justify-between gap-2 rounded-[8px] bg-[#F7F4EE] px-2.5 py-2.5 font-sans text-sm font-semibold text-[#15140F] hover:bg-[#EFE9DD] transition-colors focus-ring disabled:opacity-60"
                aria-expanded={showExport}
              >
                <span className="flex items-center gap-2">
                  <Download className="h-3.5 w-3.5" />
                  <span>Export / Save Excel</span>
                </span>
                <ChevronDown
                  className={cn('h-3.5 w-3.5 transition-transform', showExport && 'rotate-180')}
                />
              </button>
              {showExport && (
                <div className="mt-1.5 space-y-0.5 rounded-[10px] border border-[#3D382E] bg-[#1E1C16] p-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setShowExport(false)
                      setExporting(true)
                      downloadAllDomainsExcel().finally(() => setExporting(false))
                    }}
                    className="flex w-full items-center gap-2 rounded-[6px] px-2.5 py-1.5 font-sans text-[11px] text-[#F7F4EE] hover:bg-[#26231B]"
                  >
                    <Download className="h-3 w-3 text-[#E8A87C]" />
                    <span>Save to Excel (.xlsx)</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => void buildSnapshotAndExport('json')}
                    className="flex w-full items-center gap-2 rounded-[6px] px-2.5 py-1.5 font-sans text-[11px] text-[#B5AEA0] hover:text-[#F7F4EE] hover:bg-[#26231B]"
                  >
                    <Download className="h-3 w-3 text-[#E8A87C]" />
                    <span>Export JSON</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => void buildSnapshotAndExport('csv')}
                    className="flex w-full items-center gap-2 rounded-[6px] px-2.5 py-1.5 font-sans text-[11px] text-[#B5AEA0] hover:text-[#F7F4EE] hover:bg-[#26231B]"
                  >
                    <Download className="h-3 w-3 text-[#E8A87C]" />
                    <span>Export CSV</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowExport(false)
                      printDashboardReport()
                    }}
                    className="flex w-full items-center gap-2 rounded-[6px] px-2.5 py-1.5 font-sans text-[11px] text-[#B5AEA0] hover:text-[#F7F4EE] hover:bg-[#26231B]"
                  >
                    <Printer className="h-3 w-3 text-[#E8A87C]" />
                    <span>Print / Save PDF</span>
                  </button>
                </div>
              )}
            </div>

            {/* Theme toggle */}
            <button
              id="theme-toggle"
              type="button"
              onClick={toggleTheme}
              className="flex w-full items-center gap-2 rounded-[8px] border border-[#3D382E] bg-[#1E1C16] px-2.5 py-2.5 font-sans text-sm text-[#F7F4EE] hover:border-[#E8A87C]/60 transition-colors focus-ring"
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
            >
              {theme === 'dark' ? (
                <Sun className="h-3.5 w-3.5 text-[#E8A87C]" />
              ) : (
                <Moon className="h-3.5 w-3.5 text-[#E8A87C]" />
              )}
              <span>{theme === 'dark' ? 'Light Mode' : 'Dark Mode'}</span>
            </button>
          </div>
        </div>
      </aside>
    </>
  )
}
