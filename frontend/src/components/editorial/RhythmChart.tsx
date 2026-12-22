import { useMemo, useState } from 'react'
import type { RevenueTrendPoint } from '@/api/kpi'
import { useCurrency } from '@/store/currency-context'
import { formatCurrency } from '@/lib/utils'
import { cn } from '@/lib/utils'

interface RhythmChartProps {
  data: RevenueTrendPoint[]
  loading?: boolean
  onHoverDate?: (dateLabel: string | null) => void
}

interface BucketBar {
  label: string
  shortLabel: string
  revenue: number
  orderCount: number
}

/**
 * Plain SVG/CSS revenue rhythm bar chart.
 * Automatically aggregates >60 day ranges into evenly spaced buckets so
 * multi-year (1,800+ day) datasets stay fast and legible.
 */
export function RhythmChart({ data, loading = false, onHoverDate }: RhythmChartProps) {
  const { currency } = useCurrency()
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null)

  const bars = useMemo<BucketBar[]>(() => {
    if (!data.length) return []
    const maxBars = 48
    if (data.length <= maxBars) {
      return data.map((d) => ({
        label: d.date,
        shortLabel: d.date.slice(5),
        revenue: d.revenue,
        orderCount: d.order_count,
      }))
    }
    const bucketSize = Math.ceil(data.length / maxBars)
    const buckets: BucketBar[] = []
    for (let i = 0; i < data.length; i += bucketSize) {
      const slice = data.slice(i, i + bucketSize)
      const totalRev = slice.reduce((acc, s) => acc + s.revenue, 0)
      const totalOrd = slice.reduce((acc, s) => acc + s.order_count, 0)
      buckets.push({
        label: `${slice[0].date} – ${slice[slice.length - 1].date}`,
        shortLabel: slice[0].date.slice(2, 7),
        revenue: totalRev,
        orderCount: totalOrd,
      })
    }
    return buckets
  }, [data])

  const { maxRev, avgRev, peakIndex } = useMemo(() => {
    if (!bars.length) return { maxRev: 0, avgRev: 0, peakIndex: -1 }
    let maxVal = -1
    let maxIdx = 0
    let sum = 0
    bars.forEach((b, i) => {
      sum += b.revenue
      if (b.revenue > maxVal) {
        maxVal = b.revenue
        maxIdx = i
      }
    })
    return {
      maxRev: Math.max(maxVal, 1),
      avgRev: sum / bars.length,
      peakIndex: maxIdx,
    }
  }, [bars])

  if (loading) {
    return (
      <div className="editorial-card p-6 space-y-4">
        <div className="flex justify-between">
          <div className="h-3 w-36 skeleton" />
          <div className="h-3 w-24 skeleton" />
        </div>
        <div className="h-44 w-full skeleton" />
      </div>
    )
  }

  const activeBar = hoveredIdx !== null ? bars[hoveredIdx] : bars[peakIndex] ?? null

  return (
    <section className="editorial-card p-6" aria-label="Revenue rhythm chart">
      <div className="flex flex-wrap items-baseline justify-between gap-2 mb-5">
        <div>
          <p className="editorial-micro-label text-muted-foreground">SALES OVER TIME</p>
          <p className="mt-1 font-mono text-xs text-muted-foreground">
            {bars.length > 0
              ? `Average ${formatCurrency(avgRev, currency)} per period · ${data.length} days`
              : 'No sales recorded in this date range'}
          </p>
        </div>
        {activeBar && (
          <div className="rounded-lg bg-muted px-2.5 py-1 font-mono text-xs text-foreground" aria-live="polite">
            <span className="text-muted-foreground">{activeBar.label}: </span>
            <span className="font-semibold">{formatCurrency(activeBar.revenue, currency)}</span>
            <span className="text-muted-foreground"> ({activeBar.orderCount} orders)</span>
          </div>
        )}
      </div>

      {bars.length === 0 ? (
        <div className="flex h-40 items-center justify-center rounded-lg border border-dashed border-border text-xs font-mono text-muted-foreground">
          Try choosing a longer date range, or upload sales data in Import Data.
        </div>
      ) : (
        <div className="overflow-x-auto pb-1">
          <svg
            viewBox={`0 0 ${Math.max(bars.length * 14, 280)} 140`}
            className="w-full min-w-[320px] h-40 overflow-visible"
            role="img"
            aria-label={`Bar chart showing ${bars.length} revenue periods`}
          >
            {/* Baseline */}
            <line
              x1="0"
              y1="120"
              x2={Math.max(bars.length * 14, 280)}
              y2="120"
              stroke="hsl(var(--border))"
              strokeWidth="1"
            />
            {bars.map((bar, i) => {
              const slotW = Math.max(bars.length * 14, 280) / bars.length
              const barW = Math.max(4, slotW * 0.68)
              const x = i * slotW + (slotW - barW) / 2
              const height = Math.max(4, Math.round((bar.revenue / maxRev) * 108))
              const y = 120 - height
              const isPeak = i === peakIndex
              const isHover = i === hoveredIdx
              return (
                <g
                  key={bar.label}
                  className="cursor-pointer"
                  onMouseEnter={() => {
                    setHoveredIdx(i)
                    onHoverDate?.(bar.label)
                  }}
                  onMouseLeave={() => {
                    setHoveredIdx(null)
                    onHoverDate?.(null)
                  }}
                >
                  <title>{`${bar.label}: ${formatCurrency(bar.revenue, currency)} (${bar.orderCount} orders)`}</title>
                  <rect
                    x={x}
                    y={y}
                    width={barW}
                    height={height}
                    rx={Math.min(3, barW / 2)}
                    className={cn('transition-opacity duration-150')}
                    fill={
                      isPeak || isHover
                        ? 'hsl(var(--primary))'
                        : 'hsl(var(--foreground) / 0.24)'
                    }
                    opacity={hoveredIdx !== null && !isHover && !isPeak ? 0.55 : 1}
                  />
                </g>
              )
            })}
          </svg>
          <div className="mt-1 flex justify-between font-mono text-[10px] text-muted-foreground">
            <span>{bars[0]?.shortLabel}</span>
            {bars.length > 2 && <span>{bars[Math.floor(bars.length / 2)]?.shortLabel}</span>}
            <span>{bars[bars.length - 1]?.shortLabel}</span>
          </div>
        </div>
      )}
    </section>
  )
}
