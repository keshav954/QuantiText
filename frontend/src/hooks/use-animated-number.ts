import { useEffect, useRef, useState } from 'react'

/**
 * Smoothly counts from the previous numeric value to `target`.
 * Respects `prefers-reduced-motion: reduce` by snapping immediately.
 */
export function useAnimatedNumber(target: number, durationMs = 420): number {
  const [display, setDisplay] = useState(target)
  const prevRef = useRef(target)

  useEffect(() => {
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches

    if (prefersReduced || durationMs <= 0) {
      prevRef.current = target
      setDisplay(target)
      return
    }

    const startVal = prevRef.current
    const diff = target - startVal
    if (diff === 0) return

    let rafId = 0
    const startTime = performance.now()

    const step = (now: number) => {
      const elapsed = now - startTime
      const progress = Math.min(1, elapsed / durationMs)
      const eased = 1 - Math.pow(1 - progress, 3)
      const next = startVal + diff * eased
      setDisplay(next)
      if (progress < 1) {
        rafId = requestAnimationFrame(step)
      } else {
        prevRef.current = target
        setDisplay(target)
      }
    }

    rafId = requestAnimationFrame(step)
    return () => cancelAnimationFrame(rafId)
  }, [target, durationMs])

  return display
}
