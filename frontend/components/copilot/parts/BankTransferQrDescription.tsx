'use client'

import { formatVnd } from '@/lib/api'
import { useLocale } from '@/components/members/context/locale-context'

interface BankTransferQrDescriptionProps {
  amount: number
  receiverName?: string | null
  senderName?: string | null
  /** The transfer's own description (e.g. "Saturday court booking"). */
  description?: string | null
  /** Settlement batches say "settle with" and show the debt count. */
  variant?: 'transfer' | 'settlement'
  transferCount?: number
}

/**
 * Human-readable caption under the QR image.
 *
 * The QR alone is opaque: the user needs to know who they are paying, how
 * much, and what the payment is for before scanning.
 */
export function BankTransferQrDescription({
  amount,
  receiverName,
  senderName,
  description,
  variant = 'transfer',
  transferCount,
}: BankTransferQrDescriptionProps) {
  const { t } = useLocale()
  const name = receiverName || t('copilot.qr.receiver')
  const headline =
    variant === 'settlement'
      ? t('copilot.qr.settlementTo', { amount: formatVnd(amount), name })
      : t('copilot.qr.transferTo', { amount: formatVnd(amount), name })

  return (
    <div className="space-y-1 text-center">
      <p
        className="text-sm font-semibold text-foreground"
        data-testid="qr-description"
      >
        {headline}
      </p>
      {description ? (
        <p className="text-xs text-muted-foreground">{description}</p>
      ) : null}
      {variant === 'settlement' && transferCount ? (
        <p className="text-xs text-muted-foreground">
          {t('copilot.qr.debtsCount', { count: transferCount })}
        </p>
      ) : null}
      {senderName ? (
        <p className="text-[11px] text-muted-foreground">
          {t('copilot.qr.from', { name: senderName })}
        </p>
      ) : null}
    </div>
  )
}
