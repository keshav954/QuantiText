import { useEffect, useMemo, useState } from 'react'
import { sendChatMessage, type ChatResponse } from '@/api/copilot'
import { formatCompact, formatCurrency } from '@/lib/utils'
import { cn } from '@/lib/utils'
import { Loader2, Send } from 'lucide-react'

export interface HighlightSpan {
  term: string
  kind: 'anomaly' | 'product' | 'metric'
  key: string
}

interface AnnotatedTextProps {
  companyName: string
  reportNarrative: string | null
  totalRevenue: number
  totalOrders: number
  avgOrderValue: number
  uniqueCustomers: number
  criticalCount: number
  unreadAlertsCount: number
  topProductName?: string | null
  topProductSku?: string | null
  activeHighlight?: string | null
  onHoverTerm?: (key: string | null) => void
  loading?: boolean
}

function renderHighlightedText(
  text: string,
  spans: HighlightSpan[],
  activeHighlight: string | null,
  onHoverTerm?: (key: string | null) => void,
) {
  const validSpans = spans.filter((s) => s.term.trim().length >= 2)
  if (!validSpans.length) return text

  const escaped = validSpans.map((s) => s.term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const regex = new RegExp(`(${escaped.join('|')})`, 'gi')
  const parts = text.split(regex)

  return parts.map((part, idx) => {
    const matched = validSpans.find((s) => s.term.toLowerCase() === part.toLowerCase())
    if (!matched) return <span key={idx}>{part}</span>
    const isActive = activeHighlight === matched.key
    return (
      <mark
        key={idx}
        onMouseEnter={() => onHoverTerm?.(matched.key)}
        onMouseLeave={() => onHoverTerm?.(null)}
        className={cn(
          'bg-transparent text-inherit transition-all cursor-default',
          matched.kind === 'anomaly' ? 'highlight-long' : 'highlight-repeat',
          isActive && 'ring-2 ring-primary/50 rounded px-0.5',
        )}
      >
        {part}
      </mark>
    )
  })
}

/**
 * Main editorial narrative card (25px Fraunces serif).
 * Grounded purely on real BI narrative / live KPI figures, with an inline
 * AI Copilot question bar supporting 400ms debounce readiness & Ctrl/Cmd+Enter submit.
 */
export function AnnotatedText({
  companyName,
  reportNarrative,
  totalRevenue,
  totalOrders,
  avgOrderValue,
  uniqueCustomers,
  criticalCount,
  unreadAlertsCount,
  topProductName,
  topProductSku,
  activeHighlight = null,
  onHoverTerm,
  loading = false,
}: AnnotatedTextProps) {
  const [question, setQuestion] = useState('')
  const [debouncedDraft, setDebouncedDraft] = useState('')
  const [asking, setAsking] = useState(false)
  const [copilotReply, setCopilotReply] = useState<ChatResponse | null>(null)
  const [askError, setAskError] = useState<string | null>(null)

  // Debounce 400ms after typing so the user sees live SQL readiness feedback
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedDraft(question.trim())
    }, 400)
    return () => clearTimeout(timer)
  }, [question])

  const revStr = formatCurrency(totalRevenue)
  const ordersStr = formatCompact(totalOrders)
  const aovStr = formatCurrency(avgOrderValue)
  const custStr = formatCompact(uniqueCustomers)

  const bodyText = useMemo(() => {
    if (copilotReply?.answer) return copilotReply.answer
    if (reportNarrative && reportNarrative.trim().length > 20) {
      return reportNarrative.trim()
    }
    const stockNote =
      criticalCount > 0
        ? `${criticalCount} SKUs are critically low on stock`
        : 'no SKUs are critically low on stock'
    const alertNote =
      unreadAlertsCount > 0
        ? `${unreadAlertsCount} unread anomaly alerts await review`
        : 'zero unread anomaly alerts are open'
    const leader = topProductName
      ? ` ${topProductName} currently leads product revenue.`
      : ''

    return `${companyName} recorded ${revStr} across ${ordersStr} orders from ${custStr} active customers, averaging ${aovStr} per order. Inventory checks show ${stockNote}, and ${alertNote}.${leader}`
  }, [
    copilotReply,
    reportNarrative,
    companyName,
    revStr,
    ordersStr,
    custStr,
    aovStr,
    criticalCount,
    unreadAlertsCount,
    topProductName,
  ])

  const highlightSpans = useMemo<HighlightSpan[]>(() => {
    const list: HighlightSpan[] = [
      { term: revStr, kind: 'metric', key: 'revenue' },
      { term: `${ordersStr} orders`, kind: 'metric', key: 'orders' },
      { term: aovStr, kind: 'metric', key: 'aov' },
      { term: `${custStr} active customers`, kind: 'metric', key: 'customers' },
    ]
    if (criticalCount > 0) {
      list.push({
        term: `${criticalCount} SKUs are critically low on stock`,
        kind: 'anomaly',
        key: 'anomaly-stock',
      })
    }
    if (unreadAlertsCount > 0) {
      list.push({
        term: `${unreadAlertsCount} unread anomaly alerts`,
        kind: 'anomaly',
        key: 'anomaly-alert',
      })
    }
    if (topProductName && topProductSku) {
      list.push({ term: topProductName, kind: 'product', key: topProductSku })
    }
    return list
  }, [
    revStr,
    ordersStr,
    aovStr,
    custStr,
    criticalCount,
    unreadAlertsCount,
    topProductName,
    topProductSku,
  ])

  const handleAsk = async () => {
    const q = question.trim()
    if (!q || asking) return
    setAsking(true)
    setAskError(null)
    try {
      const res = await sendChatMessage({ question: q })
      setCopilotReply(res)
    } catch (err) {
      setAskError(err instanceof Error ? err.message : 'Unable to reach AI Chatbot')
    } finally {
      setAsking(false)
    }
  }

  return (
    <section className="editorial-main-card p-6 md:p-8" aria-label="Annotated executive summary">
      {/* Legend row */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-border">
        <div className="flex flex-wrap items-center gap-4 font-mono text-[11px] text-muted-foreground">
          <span className="inline-flex items-center gap-2">
            <span className="highlight-long text-foreground px-1.5 py-0.5">Risk / Alert</span>
            <span>Anomaly &amp; low stock</span>
          </span>
          <span className="inline-flex items-center gap-2">
            <span className="highlight-repeat text-foreground pb-0.5">Metric / SKU</span>
            <span>Linked KPI &amp; product</span>
          </span>
        </div>
        {copilotReply && (
          <button
            type="button"
            onClick={() => setCopilotReply(null)}
            className="font-mono text-[11px] text-primary hover:underline focus-ring rounded"
          >
            Reset to summary
          </button>
        )}
      </div>

      {/* Main 25px serif narrative */}
      {loading ? (
        <div className="py-8 space-y-3">
          <div className="h-7 w-full skeleton" />
          <div className="h-7 w-11/12 skeleton" />
          <div className="h-7 w-4/5 skeleton" />
        </div>
      ) : (
        <article className="py-6">
          <p className="font-editorial text-[22px] sm:text-[25px] leading-[1.55] text-foreground whitespace-pre-line">
            {renderHighlightedText(bodyText, highlightSpans, activeHighlight, onHoverTerm)}
          </p>
          {copilotReply?.sql && (
            <details className="mt-4 rounded-lg border border-border bg-muted/60 p-3">
              <summary className="cursor-pointer font-mono text-xs text-muted-foreground">
                Executed read-only SQL ({copilotReply.result?.row_count ?? 0} rows)
              </summary>
              <pre className="mt-2 overflow-x-auto font-mono text-[11px] text-foreground">
                {copilotReply.sql}
              </pre>
            </details>
          )}
        </article>
      )}

      {/* Inline AI Copilot prompt bar */}
      <div className="pt-4 border-t border-border no-print">
        <label htmlFor="overview-copilot-input" className="editorial-micro-label text-muted-foreground block mb-2">
          ASK YOUR DATA (CTRL/CMD + ENTER TO RUN READ-ONLY NL2SQL)
        </label>
        <div className="flex flex-col sm:flex-row gap-2">
          <textarea
            id="overview-copilot-input"
            rows={2}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                e.preventDefault()
                void handleAsk()
              }
            }}
            placeholder="e.g. Which 5 products have the highest revenue in the last 30 days?"
            className="flex-1 rounded-[8px] border border-input bg-background px-3 py-2 font-mono text-xs text-foreground placeholder:text-muted-foreground focus-ring resize-y"
          />
          <button
            type="button"
            disabled={!question.trim() || asking}
            onClick={() => void handleAsk()}
            className="inline-flex items-center justify-center gap-2 rounded-[8px] bg-primary px-4 py-2 font-mono text-xs font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50 transition-opacity focus-ring shrink-0"
          >
            {asking ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Analyzing
              </>
            ) : (
              <>
                <Send className="h-3.5 w-3.5" />
                Analyze
              </>
            )}
          </button>
        </div>
        {debouncedDraft && !asking && !askError && (
          <p className="mt-1.5 font-mono text-[11px] text-muted-foreground">
            Ready to query read-only warehouse: “{debouncedDraft.slice(0, 72)}{debouncedDraft.length > 72 ? '…' : ''}”
          </p>
        )}
        {askError && (
          <p className="mt-2 font-mono text-xs text-critical" role="alert">
            {askError}
          </p>
        )}
      </div>
    </section>
  )
}
