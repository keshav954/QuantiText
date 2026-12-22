import type { TopProduct } from '@/api/kpi'
import { useCurrency } from '@/store/currency-context'
import { formatCompact, formatCurrency } from '@/lib/utils'
import { cn } from '@/lib/utils'

interface KeywordBarsProps {
  products: TopProduct[]
  loading?: boolean
  activeHighlight?: string | null
  onHoverProduct?: (sku: string | null) => void
}

/**
 * Top products bar list using plain CSS progress tracks.
 * Hovering highlights matching SKUs/names in AnnotatedText.
 */
export function KeywordBars({
  products,
  loading = false,
  activeHighlight = null,
  onHoverProduct,
}: KeywordBarsProps) {
  const { currency } = useCurrency()
  const topFive = products.slice(0, 5)
  const maxRevenue = Math.max(...topFive.map((p) => p.total_revenue), 1)

  return (
    <section className="editorial-card p-5" aria-label="Top products by revenue">
      <div className="flex items-center justify-between mb-4">
        <p className="editorial-micro-label text-muted-foreground">BEST-SELLING PRODUCTS</p>
        <span className="font-mono text-[11px] text-muted-foreground">Sales · Units sold</span>
      </div>

      {loading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="space-y-1.5">
              <div className="h-3.5 w-36 skeleton" />
              <div className="h-2 w-full skeleton" />
            </div>
          ))}
        </div>
      ) : topFive.length === 0 ? (
        <p className="font-mono text-xs text-muted-foreground py-4">
          No product sales recorded yet. Upload your sales file in Import Data to see top sellers.
        </p>
      ) : (
        <div className="space-y-3.5">
          {topFive.map((prod) => {
            const pct = Math.max(6, Math.round((prod.total_revenue / maxRevenue) * 100))
            const isHighlighted = activeHighlight === prod.sku
            return (
              <div
                key={prod.product_id}
                tabIndex={0}
                onMouseEnter={() => onHoverProduct?.(prod.sku)}
                onMouseLeave={() => onHoverProduct?.(null)}
                onFocus={() => onHoverProduct?.(prod.sku)}
                onBlur={() => onHoverProduct?.(null)}
                className={cn(
                  'rounded-lg p-1.5 -mx-1.5 transition-colors focus-ring',
                  isHighlighted && 'bg-primary/[0.06]',
                )}
              >
                <div className="flex items-baseline justify-between gap-2 text-xs">
                  <span className="font-serif text-sm font-medium text-foreground truncate">
                    {prod.product_name}
                  </span>
                  <span className="font-mono text-xs shrink-0 text-foreground tabular-nums">
                    {formatCurrency(prod.total_revenue, currency)}
                    <span className="text-muted-foreground ml-1">
                      ({formatCompact(prod.total_qty)})
                    </span>
                  </span>
                </div>
                <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-muted">
                  <div
                    className="h-full rounded-full bg-primary transition-all duration-300"
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}
