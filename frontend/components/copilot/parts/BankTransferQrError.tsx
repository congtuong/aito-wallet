import { XCircle } from 'lucide-react'

interface BankTransferQrErrorProps {
  message: string | null
}

export function BankTransferQrError({ message }: BankTransferQrErrorProps) {
  return (
    <div className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-xs text-destructive">
      <XCircle className="h-4 w-4 shrink-0" />
      <span>{message || 'Failed to generate bank transfer QR'}</span>
    </div>
  )
}
