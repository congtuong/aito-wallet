import { formatVnd } from '@/lib/api'

interface BankTransferQrDetailsProps {
  amount: number
  bankAccountNumber: string
  bankAccountName: string
  bankBin: string
}

export function BankTransferQrDetails({
  amount,
  bankAccountNumber,
  bankAccountName,
  bankBin,
}: BankTransferQrDetailsProps) {
  return (
    <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
      <span className="text-muted-foreground">Amount</span>
      <span className="font-medium">{formatVnd(amount)}</span>

      <span className="text-muted-foreground">Account number</span>
      <span className="font-medium">{bankAccountNumber}</span>

      <span className="text-muted-foreground">Account name</span>
      <span className="font-medium">{bankAccountName}</span>

      <span className="text-muted-foreground">Bank BIN</span>
      <span className="font-medium">{bankBin}</span>
    </div>
  )
}
