import { BankTransferQrActions, type BankTransferQrAction } from './BankTransferQrActions'
import { BankTransferQrDescription } from './BankTransferQrDescription'
import { BankTransferQrDetails } from './BankTransferQrDetails'
import { BankTransferQrError } from './BankTransferQrError'
import { BankTransferQrGenerating } from './BankTransferQrGenerating'
import { BankTransferQrImage } from './BankTransferQrImage'
import { BankTransferQrTransferContent } from './BankTransferQrTransferContent'
import type { BankTransferQRResponse } from '@/components/transactions/types/payment'

interface BankTransferQrBodyProps {
  status: string
  hasError: boolean
  errorMessage: string | null
  qrResponse: BankTransferQRResponse | null
  qrDataUrl: string | null
  result: unknown
  tenantId: string | undefined
  isSubmitting: boolean
  onCopy: () => void
  onAction: (action: BankTransferQrAction) => void
}

export function BankTransferQrBody({
  status,
  hasError,
  errorMessage,
  qrResponse,
  qrDataUrl,
  result,
  tenantId,
  isSubmitting,
  onCopy,
  onAction,
}: BankTransferQrBodyProps) {
  if (status === 'executing' && !qrResponse && !hasError) {
    return <BankTransferQrGenerating />
  }

  if (hasError) {
    return <BankTransferQrError message={errorMessage} />
  }

  if (!qrResponse) {
    return (
      <div className="text-xs whitespace-pre-wrap">
        {typeof result === 'string' ? result : JSON.stringify(result, null, 2)}
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {qrDataUrl ? <BankTransferQrImage dataUrl={qrDataUrl} /> : null}

      <BankTransferQrDescription
        amount={qrResponse.remaining_amount ?? qrResponse.amount}
        receiverName={qrResponse.to_member_name}
        senderName={qrResponse.from_member_name}
        description={qrResponse.description}
      />

      <BankTransferQrDetails
        amount={qrResponse.remaining_amount ?? qrResponse.amount}
        bankAccountNumber={qrResponse.bank_account_number}
        bankAccountName={qrResponse.bank_account_name}
        bankBin={qrResponse.bank_bin}
        bankName={qrResponse.bank_name}
      />

      <BankTransferQrTransferContent
        transferContent={qrResponse.transfer_content}
        onCopy={onCopy}
      />

      {tenantId ? (
        <BankTransferQrActions
          status={qrResponse.status}
          isSubmitting={isSubmitting}
          onAction={onAction}
        />
      ) : null}
    </div>
  )
}
