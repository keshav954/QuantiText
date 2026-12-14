import { useAnimatedNumber } from '@/hooks/use-animated-number'
import { cn } from '@/lib/utils'

export type MetricHighlightKey = 'revenue' | 'orders' | 'aov' | 'customers'

interface MetricCardProps {
  id: string
  metricKey: MetricHighlightKey
  label: string
  rawValue: number
  formatValue: (n: number) => string
  sublabel: string
  trend?: number | null
  loading?: boolean
  activeHighlight?: string | null
  onHoverChange?: (key: string | null) => void
}

export function MetricCard({
  id,
  metricKey,
  label,
  rawValue,
  formatValue,
  sublabel,
  trend = null,
  loading = false,
  activeHighlight = null,
  onHoverChange,
}: MetricCardProps) {
  const animated = useAnimatedNumber(loading ? 0 : rawValue)
  const isHighlighted = activeHighlight === metricKey

  if (loading) {
    return (
      <div id={id} className="editorial-card p-5 space-y-3">
        <div className="h-3 w-24 skeleton" />
        <div className="h-9 w-28 skeleton" />
        <div className="h-3 w-20 skeleton" />
      </div>
    )
  }

  const trendUp = trend !== null && trend > 0
  const trendDown = trend !== null && trend < 0

  return (
    <div
      id={id}
      tabIndex={0}
      onMouseEnter={() => onHoverChange?.(metricKey)}
      onMouseLeave={() => onHoverChange?.(null)}
      onFocus={() => onHoverChange?.(metricKey)}
      onBlur={() => onHoverChange?.(null)}
      className={cn(
        'editorial-card p-5 transition-colors focus-ring cursor-default',
        isHighlighted && 'border-primary bg-primary/[0.04]',
      )}
      role="article"
      aria-label={`${label}: ${formatValue(rawValue)}`}
    >
      <p className="editorial-micro-label text-muted-foreground">{label}</p>
      <p
        className="mt-2 font-serif text-[34px] font-semibold leading-none tracking-tight text-foreground tabular-nums"
        aria-live="polite"
      >
        {formatValue(animated)}
      </p>
      <div className="mt-3 flex items-center gap-1.5 font-mono text-xs text-muted-foreground">
        {trend !== null && (
          <span
            className={cn(
              'font-semibold',
              trendUp && 'text-healthy',
              trendDown && 'text-primary',
            )}
          >
            {trendUp ? `▲ +${trend.toFixed(1)}%` : trendDown ? `▼ ${trend.toFixed(1)}%` : '0.0%'}
          </span>
        )}
        <span className="truncate">{sublabel}</span>
      </div>
    </div>
  )
}
