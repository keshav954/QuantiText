/**
 * ScoreRing — 96px conic-gradient ring displaying real inventory health score.
 */

interface ScoreRingProps {
  score: number | null
  label?: string
  sublabel?: string
  trendLabel?: string | null
  loading?: boolean
}

export function ScoreRing({
  score,
  label = 'HEALTH',
  sublabel = 'Inventory',
  trendLabel,
  loading = false,
}: ScoreRingProps) {
  if (loading) {
    return (
      <div className="flex items-center gap-4">
        <div className="h-24 w-24 rounded-full skeleton" />
        <div className="space-y-2">
          <div className="h-3 w-16 skeleton" />
          <div className="h-4 w-24 skeleton" />
        </div>
      </div>
    )
  }

  const clamped = score === null ? 0 : Math.max(0, Math.min(100, Math.round(score)))
  const ringColor = clamped >= 75 ? 'hsl(var(--healthy))' : 'hsl(var(--primary))'

  return (
    <div className="flex items-center gap-4">
      <div
        className="relative flex h-24 w-24 shrink-0 items-center justify-center rounded-full"
        style={{
          background:
            score === null
              ? 'hsl(var(--muted))'
              : `conic-gradient(${ringColor} ${clamped * 3.6}deg, hsl(var(--muted)) 0deg)`,
        }}
        role="img"
        aria-label={score === null ? `${label} unavailable` : `${label} score ${clamped} percent`}
      >
        <div className="flex h-[78px] w-[78px] flex-col items-center justify-center rounded-full bg-card border border-border/60">
          <span className="font-serif text-2xl font-semibold leading-none text-foreground">
            {score === null ? '—' : `${clamped}`}
          </span>
          <span className="editorial-micro-label mt-1 text-muted-foreground" style={{ fontSize: '9px' }}>
            {label}
          </span>
        </div>
      </div>
      <div className="min-w-0">
        <p className="editorial-micro-label text-muted-foreground">{sublabel}</p>
        {trendLabel && (
          <p className="mt-1 font-mono text-xs font-medium text-foreground">{trendLabel}</p>
        )}
      </div>
    </div>
  )
}
