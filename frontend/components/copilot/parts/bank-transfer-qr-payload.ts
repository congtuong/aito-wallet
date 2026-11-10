import type { BankTransferQRResponse } from '@/components/transactions/types/payment'

type WrappedToolResult = {
  result?: unknown
}

interface McpEnvelope {
  success?: boolean
  message?: string
  data?: unknown
}

export function unwrapToolResult(result: unknown): unknown {
  if (typeof result === 'string') {
    try {
      return unwrapToolResult(JSON.parse(result))
    } catch {
      return result
    }
  }

  if (result && typeof result === 'object' && 'result' in (result as WrappedToolResult)) {
    return unwrapToolResult((result as WrappedToolResult).result)
  }

  // Unwrap MCP envelope {success, message, data}
  if (
    result &&
    typeof result === 'object' &&
    'success' in result &&
    'data' in (result as McpEnvelope)
  ) {
    return result
  }

  return result
}

export function isMcpError(value: unknown): value is { success: false; message: string } {
  return Boolean(
    value &&
      typeof value === 'object' &&
      'success' in value &&
      (value as McpEnvelope).success === false &&
      'message' in value,
  )
}

export function isQrResponse(value: unknown): value is BankTransferQRResponse {
  const data = value && typeof value === 'object' && 'data' in (value as McpEnvelope)
    ? (value as McpEnvelope).data
    : value
  return Boolean(
    data &&
      typeof data === 'object' &&
      'transfer_id' in (data as Record<string, unknown>) &&
      'qr_payload' in (data as Record<string, unknown>) &&
      'bank_account_number' in (data as Record<string, unknown>),
  )
}

export function extractQrData(value: unknown): BankTransferQRResponse | null {
  if (!value || typeof value !== 'object') return null
  const raw = 'data' in (value as McpEnvelope) ? (value as McpEnvelope).data : value
  if (!raw || typeof raw !== 'object') return null
  if (
    !('transfer_id' in (raw as Record<string, unknown>)) ||
    !('qr_payload' in (raw as Record<string, unknown>)) ||
    !('bank_account_number' in (raw as Record<string, unknown>))
  ) {
    return null
  }
  return raw as BankTransferQRResponse
}

export function extractErrorMessage(value: unknown): string | null {
  return isMcpError(value) ? value.message : null
}

export function extractInitialQrResponse(value: unknown): BankTransferQRResponse | null {
  return isQrResponse(value) ? extractQrData(value) : null
}
