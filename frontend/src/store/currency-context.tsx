/**
 * Currency context — lets users select any ISO 4217 world currency
 * and persists preference in localStorage across sessions.
 */

import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { getAllWorldCurrencies, type CurrencyOption } from '@/lib/currencies'
import { setActiveCurrency } from '@/lib/utils'

const STORAGE_KEY = 'quantitext-currency'

interface CurrencyContextType {
  currency: string
  setCurrency: (code: string) => void
  currencies: CurrencyOption[]
}

const CurrencyContext = createContext<CurrencyContextType>({
  currency: 'USD',
  setCurrency: () => {},
  currencies: [],
})

export function CurrencyProvider({ children }: { children: ReactNode }) {
  const [currency, setCurrencyState] = useState<string>(() => {
    const saved =
      typeof window !== 'undefined' ? localStorage.getItem(STORAGE_KEY) : null
    const initial = saved && /^[A-Z]{3}$/.test(saved) ? saved : 'USD'
    setActiveCurrency(initial)
    return initial
  })

  const currencies = getAllWorldCurrencies()

  useEffect(() => {
    setActiveCurrency(currency)
    if (typeof window !== 'undefined') {
      localStorage.setItem(STORAGE_KEY, currency)
    }
  }, [currency])

  const setCurrency = (code: string) => {
    const normalized = code.trim().toUpperCase()
    if (!/^[A-Z]{3}$/.test(normalized)) return
    setActiveCurrency(normalized)
    setCurrencyState(normalized)
  }

  return (
    <CurrencyContext.Provider value={{ currency, setCurrency, currencies }}>
      {children}
    </CurrencyContext.Provider>
  )
}

export function useCurrency() {
  return useContext(CurrencyContext)
}
