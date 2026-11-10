'use client'

import { formatVnd } from '@/lib/api'
import { useLocale } from '@/components/members/context/locale-context'

interface BankTransferQrDetailsProps {
  amount: number
  bankAccountNumber: string
  bankAccountName: string
  bankBin: string
  /** Friendly bank name when the tool returned one; BIN is the fallback. */
  bankName?: string | null
}

export function BankTransferQrDetails({
  amount,
  bankAccountNumber,
  bankAccountName,
  bankBin,
  bankName,
}: BankTransferQrDetailsProps) {
  const { t } = useLocale()

  return (
    <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
      <span className="text-muted-foreground">{t('copilot.qr.amount')}</span>
      <span className="font-medium">{formatVnd(amount)}</span>

      <span className="text-muted-foreground">
        {t('copilot.qr.accountNumber')}
      </span>
      <span className="font-medium">{bankAccountNumber}</span>

      <span className="text-muted-foreground">
        {t('copilot.qr.accountName')}
      </span>
      <span className="font-medium">{bankAccountName}</span>

      <span className="text-muted-foreground">{t('copilot.qr.bank')}</span>
      <span className="font-medium">{bankName || bankBin}</span>
    </div>
  )
}
