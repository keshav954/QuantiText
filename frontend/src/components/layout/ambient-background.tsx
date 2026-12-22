/**
 * Subtle layered ambient background (geometric hairline grid + floating glow orbs + smooth scroll parallax).
 * Works cleanly in both light (ivory) and dark (ink) themes with zero layout interference.
 */

import { useEffect, useState } from 'react'
import { cn } from '@/lib/utils'

interface AmbientBackgroundProps {
  /** Slightly richer glow for hero/auth surfaces; softer behind data tables. */
  variant?: 'hero' | 'workspace'
}

export function AmbientBackground({ variant = 'workspace' }: AmbientBackgroundProps) {
  const isHero = variant === 'hero'
  const [scrollY, setScrollY] = useState(0)

  useEffect(() => {
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    if (prefersReduced) return

    let rafId = 0
    const handleScroll = () => {
      cancelAnimationFrame(rafId)
      rafId = requestAnimationFrame(() => {
        setScrollY(window.scrollY || 0)
      })
    }
    window.addEventListener('scroll', handleScroll, { passive: true })
    return () => {
      cancelAnimationFrame(rafId)
      window.removeEventListener('scroll', handleScroll)
    }
  }, [])

  const parallaxSlow = Math.min(80, scrollY * 0.06)
  const parallaxReverse = Math.min(60, scrollY * 0.04)

  return (
    <div
      className="pointer-events-none fixed inset-0 overflow-hidden z-0 no-print"
      aria-hidden="true"
    >
      {/* Subtle geometric hairline grid + center dot accent */}
      <div
        className={cn(
          'absolute inset-0 ambient-grid transition-transform duration-150 ease-out',
          isHero ? 'opacity-100' : 'opacity-65',
        )}
        style={{ transform: `translate3d(0, ${-parallaxReverse * 0.5}px, 0)` }}
      />
      {isHero && <div className="absolute inset-0 ambient-dots opacity-65" />}

      {/* Warm burnt-orange & sage ambient glow orbs with gentle scroll parallax */}
      <div
        className={cn(
          'ambient-orb-primary absolute -top-32 left-1/2 rounded-full blur-3xl',
          isHero ? 'h-[460px] w-[620px] opacity-95' : 'h-[360px] w-[520px] opacity-45',
        )}
        style={{ transform: `translate3d(-50%, ${-parallaxSlow}px, 0)` }}
      />
      <div
        className={cn(
          'ambient-orb-accent absolute -bottom-36 -left-24 rounded-full blur-3xl',
          isHero ? 'h-[400px] w-[420px] opacity-85' : 'h-[320px] w-[360px] opacity-35',
        )}
        style={{ transform: `translate3d(0, ${parallaxReverse}px, 0)` }}
      />
      <div
        className={cn(
          'ambient-orb-healthy absolute top-1/3 -right-28 rounded-full blur-3xl',
          isHero ? 'h-[360px] w-[380px] opacity-80' : 'h-[280px] w-[320px] opacity-35',
        )}
        style={{ transform: `translate3d(0, ${-parallaxSlow * 0.7}px, 0)` }}
      />
    </div>
  )
}
