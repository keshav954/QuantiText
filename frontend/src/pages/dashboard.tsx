/**
 * Editorial Overview Page (1200px layout):
 * - Header: eyebrow, 42px serif title, mono metadata line + 96px ScoreRing
 * - Optional ComparePanel (real two-period API comparison)
 * - 1.65fr / 1fr grid (28px gap):
 *   LEFT:  AnnotatedText (25px serif narrative + inline highlights + live NL2SQL bar), RhythmChart
 *   RIGHT: 2x2 MetricCard grid, KeywordBars (Top Products), dark SuggestionCard (Approve/Dismiss)
 */

import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { format } from 'date-fns'
import { getMe } from '@/api/auth'
import { useKPISummary, useRevenueTrend, useTopProducts } from '@/api/kpi'
import { fetchInventorySummary } from '@/api/inventory'
import { fetchAlerts } from '@/api/anomaly'
import { useRecommendations, useReports } from '@/api/reports'
import { useDateRange } from '@/store/date-range-context'
import { formatCompact, formatCurrency } from '@/lib/utils'
import { ScoreRing } from '@/components/editorial/ScoreRing'
import { AnnotatedText } from '@/components/editorial/AnnotatedText'
import { RhythmChart } from '@/components/editorial/RhythmChart'
import { MetricCard } from '@/components/editorial/MetricCard'
import { KeywordBars } from '@/components/editorial/KeywordBars'
import { SuggestionCard } from '@/components/editorial/SuggestionCard'
import { ComparePanel } from '@/components/editorial/ComparePanel'

export function Dashboard() {
  const { range, presetLabel } = useDateRange()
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
          <p className="editorial-micro-label text-primary">ORGANIZATION OVERVIEW</p>
          <h1 className="mt-2 font-editorial text-3xl sm:text-[42px] font-semibold leading-[1.1] tracking-tight text-foreground">
            {companyName}
          </h1>
          <p className="mt-3 font-mono text-xs text-muted-foreground">
            {presetLabel} ({format(range.from, 'MMM d, yyyy')} – {format(range.to, 'MMM d, yyyy')})
            {' · '}
            {totalProducts} SKUs monitored
            {' · '}
            {alerts?.unread_count ?? 0} unread alerts
          </p>
        </div>

        <ScoreRing
          score={healthScore}
          label="HEALTH"
          sublabel="Inventory readiness"
          trendLabel={
            invSummary
              ? `${totalProducts - atRiskCount}/${totalProducts} SKUs healthy`
              : null
          }
          loading={invLoading}
        />
      </div>

      {/* Friendly error banner */}
      {kpiError && (
        <div
          className="editorial-card border-critical/40 bg-critical/10 px-5 py-4"
          role="alert"
        >
          <p className="font-mono text-xs font-semibold text-critical">
            Unable to load KPI metrics: {(kpiErrObj as Error)?.message ?? 'Request failed'}
          </p>
          <p className="mt-1 font-mono text-[11px] text-muted-foreground">
            Verify the backend API is running and your session token is valid.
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

          <RhythmChart data={trend?.data ?? []} loading={trendLoading} />
        </div>

        {/* RIGHT COLUMN: 2x2 metric cards + Top products + Dark suggestion card */}
        <div className="space-y-6 min-w-0">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <MetricCard
              id="kpi-revenue"
              metricKey="revenue"
              label="TOTAL REVENUE"
              rawValue={kpi?.total_revenue ?? 0}
              formatValue={(n) => formatCurrency(n)}
              trend={kpi?.revenue_trend ?? null}
              sublabel="vs prev period"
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
              sublabel="vs prev period"
              loading={kpiLoading}
              activeHighlight={activeHighlight}
              onHoverChange={setActiveHighlight}
            />
            <MetricCard
              id="kpi-aov"
              metricKey="aov"
              label="AVG ORDER VALUE"
              rawValue={kpi?.avg_order_value ?? 0}
              formatValue={(n) => formatCurrency(n)}
              sublabel="per invoice"
              loading={kpiLoading}
              activeHighlight={activeHighlight}
              onHoverChange={setActiveHighlight}
            />
            <MetricCard
              id="kpi-customers"
              metricKey="customers"
              label="UNIQUE CUSTOMERS"
              rawValue={kpi?.unique_customers ?? 0}
              formatValue={(n) => formatCompact(Math.round(n))}
              sublabel="active buyers"
              loading={kpiLoading}
              activeHighlight={activeHighlight}
              onHoverChange={setActiveHighlight}
            />
          </div>

          <KeywordBars
            products={topProducts?.products ?? []}
            loading={topLoading}
            activeHighlight={activeHighlight}
            onHoverProduct={setActiveHighlight}
          />

          <SuggestionCard
            recommendation={pendingRec}
            pendingCount={recsData?.pending_count ?? 0}
            loading={recsLoading}
          />
        </div>
      </div>
    </div>
  )
}
