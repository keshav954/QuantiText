/**
 * Complete ISO 4217 world currencies catalog.
 * Uses Intl.supportedValuesOf('currency') merged with a comprehensive fallback list
 * so every currency in the world is available across all browsers and test runtimes.
 */

export interface CurrencyOption {
  code: string
  name: string
  symbol: string
  label: string
}

export const POPULAR_CURRENCY_CODES = [
  'USD',
  'INR',
  'EUR',
  'GBP',
  'AED',
  'SAR',
  'JPY',
  'CNY',
  'CAD',
  'AUD',
  'SGD',
  'CHF',
] as const

const FALLBACK_ISO_4217_CODES: string[] = [
  'AED', 'AFN', 'ALL', 'AMD', 'ANG', 'AOA', 'ARS', 'AUD', 'AWG', 'AZN',
  'BAM', 'BBD', 'BDT', 'BGN', 'BHD', 'BIF', 'BMD', 'BND', 'BOB', 'BRL',
  'BSD', 'BTN', 'BWP', 'BYN', 'BZD', 'CAD', 'CDF', 'CHF', 'CLP', 'CNY',
  'COP', 'CRC', 'CUC', 'CUP', 'CVE', 'CZK', 'DJF', 'DKK', 'DOP', 'DZD',
  'EGP', 'ERN', 'ETB', 'EUR', 'FJD', 'FKP', 'GBP', 'GEL', 'GHS', 'GIP',
  'GMD', 'GNF', 'GTQ', 'GYD', 'HKD', 'HNL', 'HTG', 'HUF', 'IDR', 'ILS',
  'INR', 'IQD', 'IRR', 'ISK', 'JMD', 'JOD', 'JPY', 'KES', 'KGS', 'KHR',
  'KMF', 'KPW', 'KRW', 'KWD', 'KYD', 'KZT', 'LAK', 'LBP', 'LKR', 'LRD',
  'LSL', 'LYD', 'MAD', 'MDL', 'MGA', 'MKD', 'MMK', 'MNT', 'MOP', 'MRU',
  'MUR', 'MVR', 'MWK', 'MXN', 'MYR', 'MZN', 'NAD', 'NGN', 'NIO', 'NOK',
  'NPR', 'NZD', 'OMR', 'PAB', 'PEN', 'PGK', 'PHP', 'PKR', 'PLN', 'PYG',
  'QAR', 'RON', 'RSD', 'RUB', 'RWF', 'SAR', 'SBD', 'SCR', 'SDG', 'SEK',
  'SGD', 'SHP', 'SLE', 'SLL', 'SOS', 'SRD', 'SSP', 'STN', 'SVC', 'SYP',
  'SZL', 'THB', 'TJS', 'TMT', 'TND', 'TOP', 'TRY', 'TTD', 'TWD', 'TZS',
  'UAH', 'UGX', 'USD', 'UYU', 'UZS', 'VES', 'VND', 'VUV', 'WST', 'XAF',
  'XCD', 'XOF', 'XPF', 'YER', 'ZAR', 'ZMW', 'ZWL',
]

function resolveCurrencyName(code: string): string {
  try {
    const display = new Intl.DisplayNames(['en'], { type: 'currency' })
    return display.of(code) || code
  } catch {
    return code
  }
}

function resolveCurrencySymbol(code: string): string {
  try {
    const parts = new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: code,
      currencyDisplay: 'narrowSymbol',
    }).formatToParts(0)
    return parts.find((p) => p.type === 'currency')?.value ?? code
  } catch {
    try {
      const parts = new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: code,
      }).formatToParts(0)
      return parts.find((p) => p.type === 'currency')?.value ?? code
    } catch {
      return code
    }
  }
}

let cachedCurrencies: CurrencyOption[] | null = null

/** Return all ISO 4217 world currencies sorted with popular currencies accessible. */
export function getAllWorldCurrencies(): CurrencyOption[] {
  if (cachedCurrencies) return cachedCurrencies

  const intlObj = Intl as unknown as { supportedValuesOf?: (key: string) => string[] }
  const intlSupported =
    typeof intlObj.supportedValuesOf === 'function' ? intlObj.supportedValuesOf('currency') : []

  const uniqueCodes = Array.from(new Set([...FALLBACK_ISO_4217_CODES, ...intlSupported])).sort()

  cachedCurrencies = uniqueCodes.map((code) => {
    const name = resolveCurrencyName(code)
    const symbol = resolveCurrencySymbol(code)
    const symbolPart = symbol && symbol !== code ? ` (${symbol})` : ''
    return {
      code,
      name,
      symbol,
      label: `${code}${symbolPart} — ${name}`,
    }
  })

  return cachedCurrencies
}
