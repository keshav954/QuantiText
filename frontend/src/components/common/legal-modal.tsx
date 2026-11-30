/**
 * Privacy Policy & Terms of Service modal (India DPDP Act & Zero-Cost transparency).
 * Rendered via React Portal into document.body.
 */

import { useEffect } from 'react'
import { createPortal } from 'react-dom'
import { X, Shield, FileText } from 'lucide-react'

interface LegalModalProps {
  docType: 'privacy' | 'terms' | null
  onClose: () => void
}

export function LegalModal({ docType, onClose }: LegalModalProps) {
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    if (docType) {
      window.addEventListener('keydown', handleKeyDown)
    }
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [docType, onClose])

  if (!docType || typeof document === 'undefined') return null

  const isPrivacy = docType === 'privacy'

  const modalContent = (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm animate-fade-in"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="legal-modal-title"
    >
      <div
        className="w-full max-w-lg max-h-[88vh] overflow-y-auto overflow-x-hidden rounded-2xl border border-border/80 bg-card p-6 shadow-2xl shadow-black/40 space-y-4 text-foreground relative animate-scale-in"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-border/80 pb-3.5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
              {isPrivacy ? <Shield className="h-5 w-5" /> : <FileText className="h-5 w-5" />}
            </div>
            <div>
              <h2 id="legal-modal-title" className="text-base font-bold tracking-tight text-foreground">
                {isPrivacy ? 'Privacy Policy' : 'Terms of Service'}
              </h2>
              <p className="text-[11px] text-muted-foreground">QuantiText Business Intelligence Platform</p>
            </div>
          </div>

          <button
            id="legal-modal-close"
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-border/80 bg-muted/40 text-muted-foreground hover:bg-accent hover:text-foreground transition-colors focus-ring"
            aria-label="Close legal dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {isPrivacy ? (
          <div className="space-y-3 text-xs text-muted-foreground leading-relaxed">
            <section>
              <h3 className="font-semibold text-foreground mb-1">1. Data We Collect</h3>
              <p>
                QuantiText stores only account essentials (full name, work email, role, organization ID),
                optional browser-local UI preferences (theme, optional local phone/avatar preview),
                security audit logs (request timestamps, actions, client IP), and business CSV/XLSX datasets uploaded by authorized managers.
              </p>
            </section>
            <section>
              <h3 className="font-semibold text-foreground mb-1">2. AI &amp; Analytics Privacy</h3>
              <p>
                Customer-level PII is never transmitted to LLM prompts. Copilot NL2SQL sends only schema metadata and aggregated summary rows capped at 10 preview rows, prioritizing self-hosted local AI when enabled.
              </p>
            </section>
            <section>
              <h3 className="font-semibold text-foreground mb-1">3. Zero Third-Party Tracking</h3>
              <p>
                QuantiText loads zero third-party ad pixels, session recorders, or analytics trackers. Browser storage is used strictly for authentication and functional UI state.
              </p>
            </section>
            <section>
              <h3 className="font-semibold text-foreground mb-1">4. Retention &amp; Your Deletion Rights</h3>
              <p>
                You can permanently delete your account and personal Copilot chat history anytime from your Sidebar Profile modal (&ldquo;Delete Account&rdquo;), or contact{' '}
                <span className="font-mono text-foreground">support@quantitext.local</span>.
              </p>
            </section>
          </div>
        ) : (
          <div className="space-y-3 text-xs text-muted-foreground leading-relaxed">
            <section>
              <h3 className="font-semibold text-foreground mb-1">1. Authorized Business Use</h3>
              <p>
                Access to QuantiText is scoped to your assigned organization and role (Viewer, Analyst, Manager, or Admin). Sharing credentials or attempting cross-tenant access is strictly prohibited.
              </p>
            </section>
            <section>
              <h3 className="font-semibold text-foreground mb-1">2. Human-in-the-Loop Decision Support</h3>
              <p>
                Forecasts, anomaly signals, and replenishment recommendations are advisory only. Authorized personnel must review and explicitly approve procurement or inventory actions before execution.
              </p>
            </section>
            <section>
              <h3 className="font-semibold text-foreground mb-1">3. Synthetic Data Disclaimer</h3>
              <p>
                Built-in inventory stock, supplier lead times, and unit cost parameters are synthetic demonstration datasets unless replaced by verified uploads from your organization.
              </p>
            </section>
          </div>
        )}

        <div className="flex justify-end pt-2 border-t border-border/60">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-border/80 bg-secondary/80 px-4 py-1.5 text-xs font-medium text-foreground hover:bg-accent transition-colors focus-ring"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  )

  return createPortal(modalContent, document.body)
}
