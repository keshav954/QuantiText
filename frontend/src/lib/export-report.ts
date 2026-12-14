import type { KPISummary, RevenueTrendPoint, TopProduct } from '@/api/kpi'
import type { InventorySummary } from '@/api/inventory'

export interface ExportSnapshot {
  company: string
  periodStart: string
  periodEnd: string
  generatedAt: string
  kpi: KPISummary | null
  inventory: InventorySummary | null
  topProducts: TopProduct[]
  revenueTrend: RevenueTrendPoint[]
}

function triggerBlobDownload(content: string, filename: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

function csvEscape(value: string | number | null | undefined): string {
  const s = value == null ? '' : String(value)
  if (/[",\n\r]/.test(s)) {
    return `"${s.replace(/"/g, '""')}"`
  }
  return s
}

export function exportDashboardJson(snapshot: ExportSnapshot): void {
  const slug = snapshot.company.toLowerCase().replace(/[^a-z0-9]+/g, '-')
  triggerBlobDownload(
    JSON.stringify(snapshot, null, 2),
    `quantitext-${slug}-${snapshot.periodEnd}.json`,
    'application/json;charset=utf-8',
  )
}

export function exportDashboardCsv(snapshot: ExportSnapshot): void {
  const lines: string[] = [
    'Section,Label,Metric,Orders_or_Qty',
    `Company,${csvEscape(snapshot.company)},${csvEscape(`${snapshot.periodStart} to ${snapshot.periodEnd}`)},`,
  ]
  if (snapshot.kpi) {
    lines.push(`KPI,Total Revenue,${csvEscape(snapshot.kpi.total_revenue)},${csvEscape(snapshot.kpi.revenue_trend ?? '')}`)
    lines.push(`KPI,Total Orders,${csvEscape(snapshot.kpi.total_orders)},${csvEscape(snapshot.kpi.orders_trend ?? '')}`)
    lines.push(`KPI,Avg Order Value,${csvEscape(snapshot.kpi.avg_order_value)},`)
    lines.push(`KPI,Unique Customers,${csvEscape(snapshot.kpi.unique_customers)},`)
  }
  if (snapshot.inventory) {
    lines.push(`Inventory,Total Products,${csvEscape(snapshot.inventory.total_products)},`)
    lines.push(`Inventory,Low Stock,${csvEscape(snapshot.inventory.low_stock_count)},`)
    lines.push(`Inventory,Critical Stock,${csvEscape(snapshot.inventory.critical_count)},`)
  }
  for (const p of snapshot.topProducts) {
    lines.push(`TopProduct,${csvEscape(`${p.product_name} (${p.sku})`)},${csvEscape(p.total_revenue)},${csvEscape(p.total_qty)}`)
  }
  for (const pt of snapshot.revenueTrend) {
    lines.push(`DailyRevenue,${csvEscape(pt.date)},${csvEscape(pt.revenue)},${csvEscape(pt.order_count)}`)
  }

  const slug = snapshot.company.toLowerCase().replace(/[^a-z0-9]+/g, '-')
  triggerBlobDownload(
    lines.join('\n'),
    `quantitext-${slug}-${snapshot.periodEnd}.csv`,
    'text/csv;charset=utf-8',
  )
}

export function printDashboardReport(): void {
  window.print()
}
