/**
 * Alerts Strip — compact horizontal strip showing live alerts from /api/v1/alerts/.
 */

import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'
import { fetchAlerts, markAlertsRead } from '@/api/anomaly'
import { cn } from '@/lib/utils'

const severityConfig = {
  critical: {
    icon: AlertCircle,
    bg: 'bg-critical/10',
    border: 'border-critical/30',
    text: 'text-critical',
    dot: 'bg-critical',
  },
  warning: {
    icon: AlertTriangle,
    bg: 'bg-warning/10',
    border: 'border-warning/30',
    text: 'text-warning',
    dot: 'bg-warning',
  },
  info: {
    icon: Info,
    bg: 'bg-forecast/10',
    border: 'border-forecast/30',
    text: 'text-forecast',
    dot: 'bg-forecast',
  },
}

export function AlertsStrip() {
  const queryClient = useQueryClient()
  const [dismissed, setDismissed] = useState<Set<string>>(new Set())

  const { data, isLoading } = useQuery({
    queryKey: ['alerts', 'dashboard-strip'],
    queryFn: () => fetchAlerts({ only_unread: true, limit: 5 }),
    staleTime: 60_000,
    retry: false,
  })

  const markReadMutation = useMutation({
    mutationFn: (id: string) => markAlertsRead([id]),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['alerts'] }),
  })

  const visibleAlerts = (data?.items ?? []).filter((a) => !dismissed.has(a.id))

  return (
    <div id="alerts-strip" className="space-y-2 animate-fade-in">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-foreground">Recent Alerts</h3>
        <Link to="/alerts" className="text-xs font-medium text-primary hover:underline">
          View all
        </Link>
      </div>

      {isLoading ? (
        <div className="h-24 rounded-lg bg-muted/40 animate-pulse" />
      ) : visibleAlerts.length === 0 ? (
        <div className="flex items-center gap-2.5 rounded-lg border border-border/70 bg-card/60 px-4 py-4 text-xs text-muted-foreground">
          <CheckCircle2 className="h-4 w-4 text-healthy shrink-0" />
          <span>No unread anomaly alerts.</span>
        </div>
      ) : (
        <div className="space-y-2">
          {visibleAlerts.map((alert) => {
            const config = severityConfig[alert.severity] ?? severityConfig.info
            const Icon = config.icon
            const timeAgo = alert.created_at
              ? formatDistanceToNow(new Date(alert.created_at), { addSuffix: true })
              : ''

            return (
              <div
                key={alert.id}
                className={cn(
                  'flex items-center gap-3 rounded-lg border px-4 py-3 transition-all',
                  config.bg,
                  config.border,
                )}
                role="alert"
              >
                <div className={cn('h-2 w-2 rounded-full shrink-0 animate-pulse-glow', config.dot)} />
                <Icon className={cn('h-4 w-4 shrink-0', config.text)} />
                <p className="flex-1 text-sm text-foreground">{alert.title}</p>
                {timeAgo && <span className="text-xs text-muted-foreground shrink-0">{timeAgo}</span>}
                <button
                  type="button"
                  onClick={() => {
                    setDismissed((prev) => new Set([...prev, alert.id]))
                    markReadMutation.mutate(alert.id)
                  }}
                  className="p-1 rounded hover:bg-accent/50 transition-colors focus-ring shrink-0"
                  aria-label={`Dismiss alert: ${alert.title}`}
                >
                  <X className="h-3 w-3 text-muted-foreground" />
                </button>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
