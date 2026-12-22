/**
 * Subtle layered ambient background (geometric hairline grid + warm floating glow orbs).
 * Works cleanly in both light (ivory) and dark (ink) themes with zero layout interference.
 */

import { cn } from '@/lib/utils'

interface AmbientBackgroundProps {
  /** Slightly richer glow for hero/auth surfaces; softer behind data tables. */
  variant?: 'hero' | 'workspace'
}

export function AmbientBackground({ variant = 'workspace' }: AmbientBackgroundProps) {
  const isHero = variant === 'hero'

  return (
    <div
      className="pointer-events-none fixed inset-0 overflow-hidden z-0 no-print"
      aria-hidden="true"
    >
      {/* Subtle geometric hairline grid + center dot accent */}
      <div className={cn('absolute inset-0 ambient-grid', isHero ? 'opacity-100' : 'opacity-65')} />
      {isHero && <div className="absolute inset-0 ambient-dots opacity-65" />}

      {/* Warm burnt-orange & sage ambient glow orbs */}
      <div
        className={cn(
          'ambient-orb-primary absolute -top-32 left-1/2 -translate-x-1/2 rounded-full blur-3xl',
          isHero ? 'h-[460px] w-[620px] opacity-95' : 'h-[360px] w-[520px] opacity-45',
        )}
      />
      <div
        className={cn(
          'ambient-orb-accent absolute -bottom-36 -left-24 rounded-full blur-3xl',
          isHero ? 'h-[400px] w-[420px] opacity-85' : 'h-[320px] w-[360px] opacity-35',
        )}
      />
      <div
        className={cn(
          'ambient-orb-healthy absolute top-1/3 -right-28 rounded-full blur-3xl',
          isHero ? 'h-[360px] w-[380px] opacity-80' : 'h-[280px] w-[320px] opacity-35',
        )}
      />
    </div>
  )
}
