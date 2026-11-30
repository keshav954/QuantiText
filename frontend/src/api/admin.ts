/**
 * Admin API hooks — upload and data onboarding.
 */

import { useMutation } from '@tanstack/react-query'
import { apiFetch } from './client'

// ── Types ────────────────────────────────────────────────

export interface ColumnMapping {
  source_column: string
  target_column: string
  transform: string | null
}

export interface UploadPreviewResponse {
  filename: string
  row_count: number
  detected_columns: string[]
  suggested_mappings: ColumnMapping[]
  sample_rows: Record<string, unknown>[]
}

export interface UploadValidationResult {
  is_valid: boolean
  total_rows: number
  valid_rows: number
  error_count: number
  errors: string[]
  warnings: string[]
}

export interface UploadResult {
  success: boolean
  rows_loaded: number
  products_created: number
  orders_created: number
  message: string
}

// ── Functions ────────────────────────────────────────────

export async function uploadFile(file: File): Promise<{ filename: string; size_bytes: number }> {
  const form = new FormData()
  form.append('file', file)
  return apiFetch<{ filename: string; size_bytes: number }>('/admin/upload', {
    method: 'POST',
    body: form,
  })
}

export async function previewUpload(filename: string): Promise<UploadPreviewResponse> {
  return apiFetch<UploadPreviewResponse>('/admin/upload/preview', {
    method: 'POST',
    body: JSON.stringify({ filename }),
  })
}

export async function validateUpload(
  filename: string,
  mappings: ColumnMapping[],
): Promise<UploadValidationResult> {
  return apiFetch<UploadValidationResult>('/admin/upload/validate', {
    method: 'POST',
    body: JSON.stringify({ filename, mappings }),
  })
}

export async function confirmUpload(
  filename: string,
  mappings: ColumnMapping[],
  replaceExisting: boolean,
): Promise<UploadResult> {
  return apiFetch<UploadResult>('/admin/upload/confirm', {
    method: 'POST',
    body: JSON.stringify({ filename, mappings, replace_existing: replaceExisting }),
  })
}

// ── Hooks ────────────────────────────────────────────────

export function useUploadFile() {
  return useMutation({ mutationFn: uploadFile })
}

export function usePreviewUpload() {
  return useMutation({ mutationFn: (filename: string) => previewUpload(filename) })
}
