/**
 * Health API — checks backend /health endpoint.
 */

import { useQuery } from '@tanstack/react-query'
import { API_ROOT } from '@/api/client'

export interface HealthResponse {
  status: string
  timestamp: string
  version: string
  services: {
    postgres: string
    redis: string
  }
}

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: async () => {
      const res = await fetch(`${API_ROOT}/health`)
      if (!res.ok) throw new Error('Backend unreachable')
      return res.json() as Promise<HealthResponse>
    },
    staleTime: 30_000,
    retry: 1,
  })
}
