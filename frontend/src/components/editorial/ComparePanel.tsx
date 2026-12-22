import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { format, subDays } from 'date-fns'
import { api } from '@/api/client'
import type { KPISummary } from '@/api/kpi'
import { useDateRange } from '@/store/date-range-context'
import { useCurrency } from '@/store/currency-context'
import { formatCompact, formatCurrency } from '@/lib/utils'
import { cn } from '@/lib/utils'

const COMPARE_MODES = [
  { id: 'prior_period', label: 'Previous period' },
  { id: 'prior_90', label: '90 days earlier' },
  { id: 'prior_year', label: 'Same time last year' },
] as const

type ComparePreset = (typeof COMPARE_MODES)[number]['id']

function deltaString(current: number, baseline: number, isCurrency = false): {
  text: string
  positive: boolean
  neutral: boolean
} {
  const diff = current - baseline
  const pct = baseline > 0 ? (diff / baseline) * 100 : null
  const formattedDiff = isCurrency ? formatCurrency(Math.abs(diff)) : formatCompact(Math.abs(diff))
  const sign = diff > 0 ? '+' : diff < 0 ? '−' : ''
  const pctStr = pct !== null ? ` (${diff >= 0 ? '+' : ''}${pct.toFixed(1)}%)` : ''
  return {
    text: diff === 0 ? 'No change' : `${sign}${formattedDiff}${pctStr}`,
    positive: diff > 0,
    neutral: diff === 0,
  }
}

/**
 * Side-by-side real-data comparison between the active date window and a
 * chosen baseline period via GET /api/v1/kpi/summary.
 */
export function ComparePanel({
  currentKpi,
  onClose,
}: {
  currentKpi: KPISummary | null
  onClose: () => void
}) {
  const { range } = useDateRange()
  const { currency } = useCurrency()
  const [preset, setPreset] = useState<ComparePreset>('prior_period')

  const spanDays = Math.max(
    1,
    Math.round((range.to.getTime() - range.from.getTime()) / (1000 * 60 * 60 * 24)),
  )

  const baselineRange = (() => {
    if (preset === 'prior_90') {
      return { from: subDays(range.from, 90), to: subDays(range.to, 90) }
    }
    if (preset === 'prior_year') {
      return { from: subDays(range.from, 365), to: subDays(range.to, 365) }
    }
    const end = subDays(range.from, 1)
    return { from: subDays(end, spanDays), to: end }
  })()

  const startStr = format(baselineRange.from, 'yyyy-MM-dd')
  const endStr = format(baselineRange.to, 'yyyy-MM-dd')

  const { data: baselineKpi, isLoading } = useQuery({
    queryKey: ['kpi', 'compare', startStr, endStr],
    queryFn: () =>
      api.get<KPISummary>(`/kpi/summary?start_date=${startStr}&end_date=${endStr}`),
  })

  const rows = [
    {
      label: 'Total Sales',
      a: currentKpi?.total_revenue ?? 0,
      b: baselineKpi?.total_revenue ?? 0,
      fmt: (n: number) => formatCurrency(n, currency),
      isCurrency: true,
    },
    {
      label: 'Total Orders',
      a: currentKpi?.total_orders ?? 0,
      b: baselineKpi?.total_orders ?? 0,
      fmt: (n: number) => formatCompact(n),
      isCurrency: false,
    },
    {
      label: 'Average Order',
      a: currentKpi?.avg_order_value ?? 0,
      b: baselineKpi?.avg_order_value ?? 0,
      fmt: (n: number) => formatCurrency(n, currency),
      isCurrency: true,
    },
    {
      label: 'Customers',
      a: currentKpi?.unique_customers ?? 0,
      b: baselineKpi?.unique_customers ?? 0,
      fmt: (n: number) => formatCompact(n),
      isCurrency: false,
    },
  ]

  return (
    <section
      className="editorial-card p-6 space-y-4 animate-fade-in"
      aria-label="Period comparison"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="editorial-micro-label text-primary">COMPARE TIME PERIODS</p>
          <p className="mt-1 font-mono text-xs text-muted-foreground">
            This period ({format(range.from, 'MMM d, yyyy')} – {format(range.to, 'MMM d, yyyy')}) vs Earlier period ({format(baselineRange.from, 'MMM d, yyyy')} – {format(baselineRange.to, 'MMM d, yyyy')})
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="compare-baseline-select" className="sr-only">
            Comparison baseline period
          </label>
          <select
            id="compare-baseline-select"
            value={preset}
            onChange={(e) => setPreset(e.target.value as ComparePreset)}
            className="rounded-[8px] border border-border bg-background px-3 py-1.5 font-mono text-xs text-foreground focus-ring"
          >
            {COMPARE_MODES.map((m) => (
              <option key={m.id} value={m.id}>
                {m.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={onClose}
            className="rounded-[8px] border border-border px-3 py-1.5 font-mono text-xs text-muted-foreground hover:text-foreground focus-ring"
          >
            Close
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {rows.map((r) => {
          const d = deltaString(r.a, r.b, r.isCurrency)
          return (
            <div key={r.label} className="rounded-[12px] border border-border bg-background/50 p-4">
              <p className="editorial-micro-label text-muted-foreground">{r.label}</p>
              <div className="mt-2 flex items-baseline justify-between gap-2">
                <span className="font-serif text-xl font-semibold text-foreground">
                  {r.fmt(r.a)}
                </span>
                <span className="font-mono text-xs text-muted-foreground">
                  vs {isLoading ? '…' : r.fmt(r.b)}
                </span>
              </div>
              <p
                className={cn(
                  'mt-2 font-mono text-xs font-medium',
                  d.neutral ? 'text-muted-foreground' : d.positive ? 'text-healthy' : 'text-primary',
                )}
              >
                {isLoading ? 'Calculating…' : d.text}
              </p>
            </div>
          )
        })}
      </div>
    </section>
  )
}
