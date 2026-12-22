/**
 * Formatting helpers and active world-currency state.
 */

import { type ClassValue, clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

let activeCurrencyCode = 'USD'

/** Set the global active ISO 4217 currency used by formatCurrency(). */
export function setActiveCurrency(code: string): void {
  const normalized = code.trim().toUpperCase()
  if (/^[A-Z]{3}$/.test(normalized)) {
    activeCurrencyCode = normalized
  }
}

/** Get the currently active ISO 4217 currency code. */
export function getActiveCurrency(): string {
  return activeCurrencyCode
}

/**
 * Format a numeric amount in the active (or specified) world currency.
 */
export function formatCurrency(
  value: number,
  currencyCode?: string,
  decimals = 0,
): string {
  const code = (currencyCode || activeCurrencyCode || 'USD').toUpperCase()
  const safeVal = Number.isFinite(value) ? value : 0
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: code,
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }).format(safeVal)
  } catch {
    return `${code} ${safeVal.toFixed(decimals)}`
  }
}

/**
 * Format a large number with compact notation (1.2K, 3.4M, etc.)
 */
export function formatCompact(value: number): string {
  return new Intl.NumberFormat('en-US', {
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(value)
}

/**
 * Format a percentage with sign.
 */
export function formatTrend(value: number | null): string {
  if (value === null || value === undefined) return '—'
  const sign = value > 0 ? '+' : ''
  return `${sign}${value.toFixed(1)}%`
}
