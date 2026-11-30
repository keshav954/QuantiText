import {
  Database,
  Layers,
  Activity,
  Sparkles,
  TrendingUp,
  Brain,
  ShieldCheck,
  Cpu,
  ArrowRight,
  Workflow,
} from 'lucide-react'
import { cn } from '@/lib/utils'

/**
 * Minimalist, ultra-professional visualization of the QuantiText project objective:
 * How Raw Enterprise Data transforms into Actionable BI Insights.
 * Crisp, clean, with zero bloat or excessive text.
 */

// ── Left Side: Raw Data Ingestion Stream (Clean & Minimalist) ───────────────────
export function RawDataStreamPanel() {
  const items = [
    {
      icon: Layers,
      name: 'Inventory & SKU Logs',
      source: 'PostgreSQL',
      color: 'text-emerald-500',
    },
    {
      icon: Activity,
      name: 'Order & Demand Feeds',
      source: 'Time-Series',
      color: 'text-cyan-500',
    },
    {
      icon: Cpu,
      name: 'Supply Chain Signals',
      source: 'Telemetry',
      color: 'text-indigo-400',
    },
  ]

  return (
    <div
      id="raw-data-stream-panel"
      className={cn(
        'w-64 lg:w-72 flex flex-col gap-3 rounded-2xl p-4 sm:p-4.5',
        'border border-border/70 bg-card/85 dark:bg-slate-900/80 backdrop-blur-xl',
        'shadow-lg shadow-slate-900/5 dark:shadow-2xl dark:shadow-black/40',
        'transition-all duration-200 select-none hover:border-emerald-500/40',
        'animate-fade-in',
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border/50 pb-2.5">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
            <Database className="h-3.5 w-3.5" />
          </div>
          <div>
            <div className="text-[9px] font-mono font-bold tracking-wider text-emerald-600 dark:text-emerald-400 uppercase">
              Phase 01
            </div>
            <h2 className="text-xs font-bold text-foreground">Raw Enterprise Data</h2>
          </div>
        </div>

        <span className="flex items-center gap-1 rounded-full bg-emerald-500/10 px-2 py-0.5 text-[9px] font-medium text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
          Live
        </span>
      </div>

      {/* Stream List (Concise & Minimal) */}
      <div className="space-y-2">
        {items.map((item) => {
          const Icon = item.icon
          return (
            <div
              key={item.name}
              className="flex items-center justify-between rounded-lg border border-border/50 bg-secondary/30 dark:bg-slate-800/30 px-2.5 py-2 transition-colors hover:bg-secondary/60"
            >
              <div className="flex items-center gap-2">
                <Icon className={cn('h-3.5 w-3.5', item.color)} />
                <span className="text-xs font-medium text-foreground">{item.name}</span>
              </div>
              <span className="rounded bg-background/80 px-1.5 py-0.5 text-[9px] font-mono text-muted-foreground border border-border/50">
                {item.source}
              </span>
            </div>
          )
        })}
      </div>

      {/* Footer Status */}
      <div className="flex items-center justify-between pt-1 text-[10px] text-muted-foreground">
        <span className="flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-medium">
          <ArrowRight className="h-3 w-3 animate-pulse" />
          Stream ➔ AI Core
        </span>
        <span className="font-mono">1.2M logs/s</span>
      </div>
    </div>
  )
}

// ── Right Side: Actionable BI Insights (Clean & Minimalist) ────────────────────
export function BIInsightsPanel() {
  const items = [
    {
      icon: TrendingUp,
      name: 'Autonomous Anomaly Detection',
      badge: 'LightGBM',
      color: 'text-primary',
    },
    {
      icon: Brain,
      name: 'SHAP Root Cause Analysis',
      badge: 'Explainable',
      color: 'text-purple-500',
    },
    {
      icon: ShieldCheck,
      name: 'Prescriptive Reorders',
      badge: 'Governed',
      color: 'text-emerald-500',
    },
  ]

  return (
    <div
      id="bi-insights-panel"
      className={cn(
        'w-64 lg:w-72 flex flex-col gap-3 rounded-2xl p-4 sm:p-4.5',
        'border border-border/70 bg-card/85 dark:bg-slate-900/80 backdrop-blur-xl',
        'shadow-lg shadow-slate-900/5 dark:shadow-2xl dark:shadow-black/40',
        'transition-all duration-200 select-none hover:border-primary/40',
        'animate-fade-in',
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border/50 pb-2.5">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-primary/10 text-primary border border-primary/20">
            <Sparkles className="h-3.5 w-3.5" />
          </div>
          <div>
            <div className="text-[9px] font-mono font-bold tracking-wider text-primary uppercase">
              Phase 02
            </div>
            <h2 className="text-xs font-bold text-foreground">Actionable BI Insights</h2>
          </div>
        </div>

        <span className="flex items-center gap-1 rounded-full bg-primary/10 px-2 py-0.5 text-[9px] font-medium text-primary border border-primary/20">
          <span className="h-1.5 w-1.5 rounded-full bg-primary animate-pulse" />
          Closed-Loop
        </span>
      </div>

      {/* Insights List (Concise & Minimal) */}
      <div className="space-y-2">
        {items.map((item) => {
          const Icon = item.icon
          return (
            <div
              key={item.name}
              className="flex items-center justify-between rounded-lg border border-border/50 bg-secondary/30 dark:bg-slate-800/30 px-2.5 py-2 transition-colors hover:bg-secondary/60"
            >
              <div className="flex items-center gap-2">
                <Icon className={cn('h-3.5 w-3.5', item.color)} />
                <span className="text-xs font-medium text-foreground">{item.name}</span>
              </div>
              <span className="rounded bg-background/80 px-1.5 py-0.5 text-[9px] font-mono text-muted-foreground border border-border/50">
                {item.badge}
              </span>
            </div>
          )
        })}
      </div>

      {/* Footer Status */}
      <div className="flex items-center justify-between pt-1 text-[10px] text-muted-foreground">
        <span className="flex items-center gap-1 text-primary font-medium">
          <Workflow className="h-3 w-3" />
          Decision Ready
        </span>
        <span className="font-mono">Audit Logged</span>
      </div>
    </div>
  )
}

// ── Top / Responsive Transformation Pipeline Stepper ──────────────────────────
export function TransformationPipelineStepper() {
  const steps = [
    { num: '01', title: 'Raw Ingestion', tag: 'ERP & Logs', color: 'text-emerald-500' },
    { num: '02', title: 'ML Core', tag: 'LightGBM', color: 'text-cyan-500' },
    { num: '03', title: 'Closed-Loop', tag: 'SHAP Causal', color: 'text-purple-500' },
    { num: '04', title: 'BI Insights', tag: 'Prescriptive', color: 'text-primary' },
  ]

  return (
    <div
      id="transformation-pipeline-stepper"
      className={cn(
        'w-full max-w-2xl mx-auto rounded-xl p-2.5 sm:p-3',
        'border border-border/70 bg-card/80 dark:bg-slate-900/70 backdrop-blur-md',
        'shadow-sm select-none transition-colors duration-200',
      )}
    >
      <div className="flex items-center justify-between mb-2 px-1">
        <span className="text-[11px] font-semibold text-foreground flex items-center gap-1.5">
          <span className="h-1.5 w-1.5 rounded-full bg-primary animate-pulse" />
          Data-to-Decision Pipeline
        </span>
        <span className="text-[10px] font-mono text-muted-foreground">
          Raw Data ➔ BI Insights
        </span>
      </div>

      <div className="grid grid-cols-4 gap-2">
        {steps.map((step) => (
          <div
            key={step.num}
            className="flex flex-col rounded-lg border border-border/50 bg-secondary/30 dark:bg-slate-800/30 p-1.5 text-center"
          >
            <span className={cn('text-[9px] font-mono font-bold', step.color)}>
              {step.num}
            </span>
            <span className="text-[11px] font-semibold text-foreground truncate">
              {step.title}
            </span>
            <span className="text-[9px] text-muted-foreground font-mono truncate">
              {step.tag}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
