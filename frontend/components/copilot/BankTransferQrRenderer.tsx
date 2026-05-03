'use client'

import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'next/navigation'
import QRCode from 'qrcode'
import { CheckCircle2, Copy, Landmark, Loader2, Send, XCircle } from 'lucide-react'
import { toast } from 'sonner'

import { BaseToolRenderer } from './BaseToolRenderer'
import { Button } from '@/components/ui/button'
import { formatVnd, paymentApi } from '@/lib/api'
import type { BankTransferQRResponse, PaymentResponse } from '@/lib/types'

interface BankTransferQrRendererProps {
  status: 'executing' | 'inProgress' | 'complete' | 'error'
  result?: unknown
}

type WrappedToolResult = {
  result?: unknown
}

interface McpEnvelope {
  success?: boolean
  message?: string
  data?: unknown
}

function unwrapToolResult(result: unknown): unknown {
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

function isMcpError(value: unknown): value is { success: false; message: string } {
  return Boolean(
    value &&
      typeof value === 'object' &&
      'success' in value &&
      (value as McpEnvelope).success === false &&
      'message' in value,
  )
}

function isQrResponse(value: unknown): value is BankTransferQRResponse {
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

function extractQrData(value: unknown): BankTransferQRResponse | null {
  if (!value || typeof value !== 'object') return null
  const raw = 'data' in (value as McpEnvelope) ? (value as McpEnvelope).data : value
  if (!raw || typeof raw !== 'object') return null
  return raw as BankTransferQRResponse
}

export function BankTransferQrRenderer({ status, result }: BankTransferQrRendererProps) {
  const params = useParams<{ tenantId: string }>()
  const unwrapped = useMemo(() => unwrapToolResult(result), [result])
  const hasError = isMcpError(unwrapped)
  const errorMessage = hasError ? (unwrapped as { message: string }).message : null
  const initialQrResponse = isQrResponse(unwrapped) ? extractQrData(unwrapped) : null
  const [qrResponse, setQrResponse] = useState<BankTransferQRResponse | null>(initialQrResponse)
  const [qrDataUrl, setQrDataUrl] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  useEffect(() => {
    setQrResponse(initialQrResponse)
  }, [initialQrResponse])

  useEffect(() => {
    let disposed = false

    async function renderQr() {
      if (!qrResponse?.qr_payload) {
        setQrDataUrl(null)
        return
      }

      // If the payload is already a URL (VietQR quick link), use it directly
      if (qrResponse.qr_payload.startsWith('http')) {
        setQrDataUrl(qrResponse.qr_payload)
        return
      }

      const url = await QRCode.toDataURL(qrResponse.qr_payload, {
        width: 280,
        margin: 1,
      })
      if (!disposed) {
        setQrDataUrl(url)
      }
    }

    void renderQr()
    return () => {
      disposed = true
    }
  }, [qrResponse?.qr_payload])

  const copyTransferContent = async () => {
    if (!qrResponse?.transfer_content || !navigator?.clipboard) {
      return
    }
    await navigator.clipboard.writeText(qrResponse.transfer_content)
  }

  const tenantId = typeof params?.tenantId === 'string' ? params.tenantId : qrResponse?.tenant_id

  const updateStatus = (payment: PaymentResponse) => {
    setQrResponse((current) => (current ? { ...current, status: payment.status } : current))
  }

  const runPaymentAction = async (
    action: () => Promise<PaymentResponse>,
    successMessage: string,
    failureMessage: string,
  ) => {
    setIsSubmitting(true)
    try {
      const payment = await action()
      updateStatus(payment)
      toast.success(successMessage)
    } catch (error) {
      console.error(error)
      toast.error(failureMessage)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <BaseToolRenderer
      status={status}
      title={status === 'executing' ? 'Generating bank QR...' : 'Bank Transfer QR'}
      icon={Landmark}
      result={!qrResponse ? result : undefined}
    >
      {status === 'executing' && !qrResponse && !hasError ? (
        <p className="text-xs italic text-muted-foreground">Preparing QR details...</p>
      ) : hasError ? (
        <div className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-xs text-destructive">
          <XCircle className="h-4 w-4 shrink-0" />
          <span>{errorMessage || 'Failed to generate bank transfer QR'}</span>
        </div>
      ) : qrResponse ? (
        <div className="space-y-4">
          {qrDataUrl ? (
            <div className="overflow-hidden rounded-2xl border bg-white p-4">
              <img src={qrDataUrl} alt="Bank transfer QR" className="mx-auto h-56 w-56" />
            </div>
          ) : null}

          <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
            <span className="text-muted-foreground">Amount</span>
            <span className="font-medium">{formatVnd(qrResponse.amount)}</span>

            <span className="text-muted-foreground">Account number</span>
            <span className="font-medium">{qrResponse.bank_account_number}</span>

            <span className="text-muted-foreground">Account name</span>
            <span className="font-medium">{qrResponse.bank_account_name}</span>

            <span className="text-muted-foreground">Bank BIN</span>
            <span className="font-medium">{qrResponse.bank_bin}</span>
          </div>

          <div className="rounded-xl border bg-muted/20 p-3 text-xs">
            <div className="mb-2 flex items-center justify-between gap-3">
              <span className="font-medium">Transfer content</span>
              <Button type="button" size="sm" variant="outline" className="h-7 px-2" onClick={() => void copyTransferContent()}>
                <Copy className="mr-1 h-3.5 w-3.5" />
                Copy
              </Button>
            </div>
            <div className="break-all font-mono text-[11px]">{qrResponse.transfer_content}</div>
          </div>

          {tenantId ? (
            <div className="flex flex-wrap gap-2">
              {qrResponse.status === 'pending' ? (
                <Button
                  type="button"
                  size="sm"
                  className="h-8"
                  disabled={isSubmitting}
                  onClick={() =>
                    void runPaymentAction(
                      () => paymentApi.requestReview(tenantId, qrResponse.transfer_id),
                      'Review request sent',
                      'Failed to request review',
                    )
                  }
                >
                  {isSubmitting ? <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" /> : <Send className="mr-2 h-3.5 w-3.5" />}
                  Request review
                </Button>
              ) : null}

              {qrResponse.status === 'progressing' ? (
                <>
                  <Button
                    type="button"
                    size="sm"
                    className="h-8"
                    disabled={isSubmitting}
                    onClick={() =>
                      void runPaymentAction(
                        () => paymentApi.approvePayment(tenantId, qrResponse.transfer_id),
                        'Payment approved',
                        'Failed to approve payment',
                      )
                    }
                  >
                    {isSubmitting ? <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="mr-2 h-3.5 w-3.5" />}
                    Approve
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="destructive"
                    className="h-8"
                    disabled={isSubmitting}
                    onClick={() =>
                      void runPaymentAction(
                        () => paymentApi.rejectPayment(tenantId, qrResponse.transfer_id),
                        'Payment rejected',
                        'Failed to reject payment',
                      )
                    }
                  >
                    {isSubmitting ? <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" /> : <XCircle className="mr-2 h-3.5 w-3.5" />}
                    Reject
                  </Button>
                </>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : (
        <div className="text-xs whitespace-pre-wrap">{typeof result === 'string' ? result : JSON.stringify(result, null, 2)}</div>
      )}
    </BaseToolRenderer>
  )
}

export { unwrapToolResult }
