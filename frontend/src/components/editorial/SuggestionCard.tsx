import { Link } from 'react-router-dom'
import { useDecideRecommendation, type RecommendationOut } from '@/api/reports'
import { Check, Loader2, X } from 'lucide-react'

interface SuggestionCardProps {
  recommendation: RecommendationOut | null
  pendingCount: number
  loading?: boolean
}

/**
 * Dark editorial card (#15140F ink) surfacing one actionable closed-loop
 * recommendation with live approve / reject actions.
 */
export function SuggestionCard({
  recommendation,
  pendingCount,
  loading = false,
}: SuggestionCardProps) {
  const decideMutation = useDecideRecommendation()

  return (
    <section
      className="rounded-[14px] border border-[#2C2820] bg-[#15140F] p-5 text-[#F7F4EE]"
      aria-label="Actionable decision recommendation"
    >
      <div className="flex items-center justify-between gap-2">
        <p className="editorial-micro-label text-[#E8A87C]">
          ACTION SUGGESTION {pendingCount > 0 ? `(${pendingCount} PENDING)` : ''}
        </p>
        <Link
          to="/reports"
          className="font-mono text-[11px] text-[#B5AEA0] hover:text-[#F7F4EE] underline underline-offset-4 focus-ring rounded"
        >
          All decisions
        </Link>
      </div>

      {loading ? (
        <div className="mt-3 space-y-2">
          <div className="h-4 w-3/4 rounded bg-[#2C2820]" />
          <div className="h-4 w-1/2 rounded bg-[#2C2820]" />
        </div>
      ) : !recommendation ? (
        <div className="mt-3 space-y-3">
          <p className="font-serif text-base leading-relaxed text-[#F7F4EE]/90">
            No pending closed-loop actions right now. Run anomaly detection to surface replenishment or pricing tips from live sales.
          </p>
          <Link
            to="/alerts"
            className="inline-flex items-center rounded-[8px] border border-[#E8A87C]/40 px-3 py-1.5 font-mono text-xs font-medium text-[#E8A87C] hover:bg-[#E8A87C]/10 transition-colors focus-ring"
          >
            Inspect Alerts &amp; Run Detection
          </Link>
        </div>
      ) : (
        <div className="mt-3 space-y-4">
          <div>
            <p className="font-mono text-[11px] uppercase tracking-wider text-[#E8A87C]">
              {recommendation.action_type.replace(/_/g, ' ')}
              {recommendation.sku ? ` · ${recommendation.sku}` : ''}
            </p>
            <p className="mt-1.5 font-serif text-base leading-relaxed text-[#F7F4EE]">
              {recommendation.reason}
            </p>
          </div>

          <div className="flex items-center gap-2 pt-1">
            <button
              type="button"
              disabled={decideMutation.isPending}
              onClick={() =>
                decideMutation.mutate({ id: recommendation.id, action: 'approve' })
              }
              className="inline-flex items-center gap-1.5 rounded-[8px] bg-[#E8A87C] px-3 py-1.5 font-mono text-xs font-semibold text-[#15140F] hover:opacity-90 disabled:opacity-50 transition-opacity focus-ring"
            >
              {decideMutation.isPending ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Check className="h-3.5 w-3.5" />
              )}
              Approve
            </button>
            <button
              type="button"
              disabled={decideMutation.isPending}
              onClick={() =>
                decideMutation.mutate({ id: recommendation.id, action: 'reject' })
              }
              className="inline-flex items-center gap-1.5 rounded-[8px] border border-[#3D382E] px-3 py-1.5 font-mono text-xs font-medium text-[#F7F4EE] hover:bg-[#26231B] disabled:opacity-50 transition-colors focus-ring"
            >
              <X className="h-3.5 w-3.5" />
              Dismiss
            </button>
          </div>
        </div>
      )}
    </section>
  )
}
