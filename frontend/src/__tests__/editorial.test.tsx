import { describe, it, expect, beforeEach, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { API_BASE, API_ROOT } from '@/api/client'
import { ScoreRing } from '@/components/editorial/ScoreRing'
import { MetricCard } from '@/components/editorial/MetricCard'
import { RhythmChart } from '@/components/editorial/RhythmChart'
import { KeywordBars } from '@/components/editorial/KeywordBars'

describe('Editorial components & client config', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('defaults API_BASE to /api/v1 and API_ROOT to empty string', () => {
    expect(API_BASE).toBe('/api/v1')
    expect(API_ROOT).toBe('')
  })

  it('renders ScoreRing with real score and aria-label', () => {
    const html = renderToStaticMarkup(
      <ScoreRing score={85} label="HEALTH" sublabel="Inventory readiness" trendLabel="17/20 SKUs healthy" />,
    )
    expect(html).toContain('85')
    expect(html).toContain('HEALTH')
    expect(html).toContain('17/20 SKUs healthy')
  })

  it('renders MetricCard with aria-live and formatted value', () => {
    const html = renderToStaticMarkup(
      <MetricCard
        id="kpi-rev-test"
        metricKey="revenue"
        label="TOTAL REVENUE"
        rawValue={184036.79}
        formatValue={(n) => `$${Math.round(n).toLocaleString()}`}
        sublabel="vs prev period"
        trend={12.4}
      />,
    )
    expect(html).toContain('TOTAL REVENUE')
    expect(html).toContain('aria-live="polite"')
    expect(html).toContain('+12.4%')
  })

  it('renders RhythmChart SVG bars and aggregates large series cleanly', () => {
    const longSeries = Array.from({ length: 180 }, (_, idx) => ({
      date: `2026-01-${String((idx % 28) + 1).padStart(2, '0')}`,
      revenue: idx === 10 ? 5000 : 1200 + idx,
      order_count: 10,
    }))
    const html = renderToStaticMarkup(<RhythmChart data={longSeries} />)
    expect(html).toContain('<svg')
    expect(html).toContain('180 days')
  })

  it('renders KeywordBars empty state and populated items', () => {
    const emptyHtml = renderToStaticMarkup(<KeywordBars products={[]} />)
    expect(emptyHtml).toContain('No product sales recorded yet')

    const populatedHtml = renderToStaticMarkup(
      <KeywordBars
        products={[
          {
            product_id: 'p1',
            sku: 'SKU-1',
            product_name: 'Cast Iron Kettle',
            category: 'Kitchen',
            total_revenue: 42500,
            total_qty: 310,
          },
        ]}
      />,
    )
    expect(populatedHtml).toContain('Cast Iron Kettle')
    expect(populatedHtml).toContain('310')
  })
})
