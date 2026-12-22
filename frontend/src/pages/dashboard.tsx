/**
 * Editorial Overview Page (1200px layout):
 * - Header: eyebrow, 42px serif title, mono metadata line + 96px ScoreRing
 * - Optional ComparePanel (real two-period API comparison)
 * - 1.65fr / 1fr grid (28px gap):
 *   LEFT:  AnnotatedText (25px serif narrative + inline highlights + live NL2SQL bar), RhythmChart
 *   RIGHT: 2x2 MetricCard grid, KeywordBars (Top Products), dark SuggestionCard (Approve/Dismiss)
 */

import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { format } from 'date-fns'
import { MessageSquare, Package, TrendingUp, Upload, UserCog } from 'lucide-react'
import { getMe } from '@/api/auth'
import { useKPISummary, useRevenueTrend, useTopProducts } from '@/api/kpi'
import { fetchInventorySummary } from '@/api/inventory'
import { fetchAlerts } from '@/api/anomaly'
import { useRecommendations, useReports } from '@/api/reports'
import { useDateRange } from '@/store/date-range-context'
import { useCurrency } from '@/store/currency-context'
import { formatCompact, formatCurrency } from '@/lib/utils'
import { ScoreRing } from '@/components/editorial/ScoreRing'
import { AnnotatedText } from '@/components/editorial/AnnotatedText'
import { RhythmChart } from '@/components/editorial/RhythmChart'
import { MetricCard } from '@/components/editorial/MetricCard'
import { KeywordBars } from '@/components/editorial/KeywordBars'
import { SuggestionCard } from '@/components/editorial/SuggestionCard'
import { ComparePanel } from '@/components/editorial/ComparePanel'
import { ScrollReveal } from '@/components/layout/scroll-reveal'

export function Dashboard() {
  const { range, presetLabel } = useDateRange()
  const { currency } = useCurrency()
  const location = useLocation()
  const navigate = useNavigate()
  const [activeHighlight, setActiveHighlight] = useState<string | null>(null)

  const compareOpen = new URLSearchParams(location.search).get('compare') === '1'

  const { data: user } = useQuery({
    queryKey: ['auth', 'me'],
    queryFn: getMe,
    staleTime: 10 * 60_000,
    retry: false,
  })
  const { data: kpi, isLoading: kpiLoading, isError: kpiError, error: kpiErrObj } = useKPISummary()
  const { data: trend, isLoading: trendLoading } = useRevenueTrend()
  const { data: topProducts, isLoading: topLoading } = useTopProducts(10)

  const { data: invSummary, isLoading: invLoading } = useQuery({
    queryKey: ['inventory', 'summary'],
    queryFn: fetchInventorySummary,
  })
  const { data: alerts } = useQuery({
    queryKey: ['alerts', { only_unread: true, limit: 5 }],
    queryFn: () => fetchAlerts({ only_unread: true, limit: 5 }),
  })
  const { data: reportsData } = useReports(1)
  const { data: recsData, isLoading: recsLoading } = useRecommendations('pending')

  const companyName = user?.org_name ?? 'Active Organization'
  const latestReport = reportsData?.items?.[0] ?? null
  const pendingRec = recsData?.items?.[0] ?? null

  const totalProducts = invSummary?.total_products ?? 0
  const atRiskCount = (invSummary?.low_stock_count ?? 0) + (invSummary?.critical_count ?? 0)
  const healthScore =
    totalProducts > 0
      ? Math.max(0, Math.round(((totalProducts - atRiskCount) / totalProducts) * 100))
      : null

  const leadProduct = topProducts?.products?.[0] ?? null

  return (
    <div className="space-y-8">
      {/* Document-style header + ScoreRing */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 pb-6 border-b border-border">
        <div className="min-w-0">
          <p className="editorial-micro-label text-primary">BUSINESS OVERVIEW</p>
          <h1 className="mt-2 font-editorial text-3xl sm:text-[42px] font-semibold leading-[1.1] tracking-tight text-foreground">
            {companyName}
          </h1>
          <p className="mt-3 font-sans text-sm text-muted-foreground">
            {presetLabel} ({format(range.from, 'MMM d, yyyy')} – {format(range.to, 'MMM d, yyyy')})
            {' · '}
            {totalProducts} {totalProducts === 1 ? 'product' : 'products'} tracked
            {' · '}
            {alerts?.unread_count ?? 0} new alerts
          </p>
        </div>

        <ScoreRing
          score={healthScore}
          label="STOCK"
          sublabel="Stock health"
          trendLabel={
            invSummary
              ? `${totalProducts - atRiskCount} of ${totalProducts} items well stocked`
              : null
          }
          loading={invLoading}
        />
      </div>

      {/* Friendly quick-action strip */}
      <div className="flex flex-wrap items-center gap-2.5 no-print">
        <Link
          to="/import"
          className="inline-flex items-center gap-2 rounded-[8px] bg-primary px-4 py-2.5 font-sans text-sm font-semibold text-primary-foreground hover:opacity-90 transition-opacity focus-ring"
        >
          <Upload className="h-4 w-4" />
          Import Data
        </Link>
        <Link
          to="/copilot"
          className="inline-flex items-center gap-2 rounded-[8px] border border-border bg-card px-4 py-2.5 font-sans text-sm font-medium text-foreground hover:bg-muted transition-colors focus-ring"
        >
          <MessageSquare className="h-4 w-4 text-primary" />
          Ask AI Assistant
        </Link>
        <Link
          to="/forecasts"
          className="inline-flex items-center gap-2 rounded-[8px] border border-border bg-card px-4 py-2.5 font-sans text-sm font-medium text-foreground hover:bg-muted transition-colors focus-ring"
        >
          <TrendingUp className="h-4 w-4 text-primary" />
          Sales Predictions
        </Link>
        <Link
          to="/inventory"
          className="inline-flex items-center gap-2 rounded-[8px] border border-border bg-card px-4 py-2.5 font-sans text-sm font-medium text-foreground hover:bg-muted transition-colors focus-ring"
        >
          <Package className="h-4 w-4 text-primary" />
          Stock Levels
        </Link>
        <Link
          to="/profile"
          className="inline-flex items-center gap-2 rounded-[8px] border border-border bg-card px-4 py-2.5 font-sans text-sm font-medium text-foreground hover:bg-muted transition-colors focus-ring"
        >
          <UserCog className="h-4 w-4 text-primary" />
          Edit Profile
        </Link>
      </div>

      {/* Empty state guidance for new workspaces */}
      {!kpiLoading && !invLoading && totalProducts === 0 && (kpi?.total_orders ?? 0) === 0 && (
        <div className="editorial-card border-primary/30 bg-primary/5 p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="font-serif text-lg font-medium text-foreground">
              Welcome to {companyName}
            </h2>
            <p className="mt-1 font-sans text-xs text-muted-foreground">
              No sales or stock records uploaded yet. Import a CSV or Excel sheet to view charts, stock warnings, and sales predictions.
            </p>
          </div>
          <Link
            to="/import"
            className="shrink-0 inline-flex items-center justify-center gap-2 rounded-[8px] bg-primary px-4 py-2.5 font-sans text-xs font-semibold text-primary-foreground hover:opacity-90 transition-opacity focus-ring"
          >
            <Upload className="h-3.5 w-3.5" />
            Upload CSV / Excel
          </Link>
        </div>
      )}

      {/* Friendly error banner */}
      {kpiError && (
        <div
          className="editorial-card border-critical/40 bg-critical/10 px-5 py-4"
          role="alert"
        >
          <p className="font-sans text-xs font-semibold text-critical">
            Could not load dashboard metrics: {(kpiErrObj as Error)?.message ?? 'Request failed'}
          </p>
          <p className="mt-1 font-sans text-[11px] text-muted-foreground">
            Please refresh the page or try signing in again.
          </p>
        </div>
      )}

      {/* Optional Compare Mode Panel */}
      {compareOpen && (
        <ComparePanel
          currentKpi={kpi ?? null}
          onClose={() => navigate('/dashboard', { replace: true })}
        />
      )}

      {/* Two-column editorial grid: 1.65fr / 1fr with 28px gap */}
      <div className="grid grid-cols-1 lg:grid-cols-[1.65fr_1fr] gap-7 items-start">
        {/* LEFT COLUMN: Hero narrative + Revenue rhythm chart */}
        <div className="space-y-7 min-w-0">
          <ScrollReveal delayMs={40}>
            <AnnotatedText
              companyName={companyName}
              reportNarrative={latestReport?.narrative ?? null}
              totalRevenue={kpi?.total_revenue ?? 0}
              totalOrders={kpi?.total_orders ?? 0}
              avgOrderValue={kpi?.avg_order_value ?? 0}
              uniqueCustomers={kpi?.unique_customers ?? 0}
              criticalCount={invSummary?.critical_count ?? 0}
              unreadAlertsCount={alerts?.unread_count ?? 0}
              topProductName={leadProduct?.product_name}
              topProductSku={leadProduct?.sku}
              activeHighlight={activeHighlight}
              onHoverTerm={setActiveHighlight}
              loading={kpiLoading}
            />
          </ScrollReveal>

          <ScrollReveal delayMs={120}>
            <RhythmChart data={trend?.data ?? []} loading={trendLoading} />
          </ScrollReveal>
        </div>

        {/* RIGHT COLUMN: 2x2 metric cards + Top products + Dark suggestion card */}
        <div className="space-y-6 min-w-0">
          <ScrollReveal delayMs={80}>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <MetricCard
                id="kpi-revenue"
                metricKey="revenue"
                label="TOTAL SALES"
                rawValue={kpi?.total_revenue ?? 0}
                formatValue={(n) => formatCurrency(n, currency)}
                trend={kpi?.revenue_trend ?? null}
                sublabel="vs previous period"
                loading={kpiLoading}
                activeHighlight={activeHighlight}
                onHoverChange={setActiveHighlight}
              />
              <MetricCard
                id="kpi-orders"
                metricKey="orders"
                label="TOTAL ORDERS"
                rawValue={kpi?.total_orders ?? 0}
                formatValue={(n) => formatCompact(Math.round(n))}
                trend={kpi?.orders_trend ?? null}
                sublabel="vs previous period"
                loading={kpiLoading}
                activeHighlight={activeHighlight}
                onHoverChange={setActiveHighlight}
              />
              <MetricCard
                id="kpi-aov"
                metricKey="aov"
                label="AVERAGE ORDER"
                rawValue={kpi?.avg_order_value ?? 0}
                formatValue={(n) => formatCurrency(n, currency)}
                sublabel="per order"
                loading={kpiLoading}
                activeHighlight={activeHighlight}
                onHoverChange={setActiveHighlight}
              />
              <MetricCard
                id="kpi-customers"
                metricKey="customers"
                label="CUSTOMERS"
                rawValue={kpi?.unique_customers ?? 0}
                formatValue={(n) => formatCompact(Math.round(n))}
                sublabel="who placed orders"
                loading={kpiLoading}
                activeHighlight={activeHighlight}
                onHoverChange={setActiveHighlight}
              />
            </div>
          </ScrollReveal>

          <ScrollReveal delayMs={160}>
            <KeywordBars
              products={topProducts?.products ?? []}
              loading={topLoading}
              activeHighlight={activeHighlight}
              onHoverProduct={setActiveHighlight}
            />
          </ScrollReveal>

          <ScrollReveal delayMs={220}>
            <SuggestionCard
              recommendation={pendingRec}
              pendingCount={recsData?.pending_count ?? 0}
              loading={recsLoading}
            />
          </ScrollReveal>
        </div>
      </div>
    </div>
  )
}
