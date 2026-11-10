'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import { useParams } from 'next/navigation'
import QRCode from 'qrcode'
import { Landmark } from 'lucide-react'
import { toast } from 'sonner'

import { BaseToolRenderer } from './BaseToolRenderer'
import { BankTransferQrBody } from './parts/BankTransferQrBody'
import type { BankTransferQrAction } from './parts/BankTransferQrActions'
import {
  extractErrorMessage,
  extractInitialQrResponse,
  unwrapToolResult,
} from './parts/bank-transfer-qr-payload'
import { paymentApi } from '@/lib/api'
import { usePrefersReducedMotion } from '@/components/motion/hooks/use-prefers-reduced-motion'
import type { BankTransferQRResponse, PaymentResponse } from '@/components/transactions/types/payment';

interface BankTransferQrRendererProps {
  status: 'executing' | 'inProgress' | 'complete' | 'error'
  result?: unknown
}

export function BankTransferQrRenderer({ status, result }: BankTransferQrRendererProps) {
  const params = useParams<{ tenantId: string }>()
  const unwrapped = useMemo(() => unwrapToolResult(result), [result])
  const errorMessage = extractErrorMessage(unwrapped)
  const hasError = errorMessage !== null
  const initialQrResponse = extractInitialQrResponse(unwrapped)
  const [qrResponse, setQrResponse] = useState<BankTransferQRResponse | null>(initialQrResponse)
  const [qrDataUrl, setQrDataUrl] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)
  const reduced = usePrefersReducedMotion()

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

  useEffect(() => {
    if (!qrDataUrl) return
    const timer = window.setTimeout(() => {
      containerRef.current?.scrollIntoView({
        block: 'center',
        behavior: reduced ? 'auto' : 'smooth',
      })
    }, 350)
    return () => window.clearTimeout(timer)
  }, [qrDataUrl, reduced])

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

  const handleAction = (action: BankTransferQrAction) => {
    const transferId = qrResponse?.transfer_id
    if (!tenantId || !transferId) return
    if (action === 'requestReview') {
      void runPaymentAction(
        () => paymentApi.requestReview(tenantId, transferId),
        'Review request sent',
        'Failed to request review',
      )
    } else if (action === 'approve') {
      void runPaymentAction(
        () => paymentApi.approvePayment(tenantId, transferId),
        'Payment approved',
        'Failed to approve payment',
      )
    } else {
      void runPaymentAction(
        () => paymentApi.rejectPayment(tenantId, transferId),
        'Payment rejected',
        'Failed to reject payment',
      )
    }
  }

  return (
    <BaseToolRenderer
      status={status}
      title={status === 'executing' ? 'Generating bank QR...' : 'Bank Transfer QR'}
      icon={Landmark}
      result={!qrResponse ? result : undefined}
    >
      <div ref={containerRef}>
        <BankTransferQrBody
          status={status}
          hasError={hasError}
          errorMessage={errorMessage}
          qrResponse={qrResponse}
          qrDataUrl={qrDataUrl}
          result={result}
          tenantId={tenantId}
          isSubmitting={isSubmitting}
          onCopy={() => void copyTransferContent()}
          onAction={handleAction}
        />
      </div>
    </BaseToolRenderer>
  )
}

export { unwrapToolResult }
