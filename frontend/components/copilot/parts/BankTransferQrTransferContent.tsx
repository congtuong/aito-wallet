import { Copy } from 'lucide-react'

import { Button } from '@/components/members/ui/button'

interface BankTransferQrTransferContentProps {
  transferContent: string
  onCopy: () => void
}

export function BankTransferQrTransferContent({
  transferContent,
  onCopy,
}: BankTransferQrTransferContentProps) {
  return (
    <div className="rounded-xl border bg-muted/20 p-3 text-xs">
      <div className="mb-2 flex items-center justify-between gap-3">
        <span className="font-medium">Transfer content</span>
        <Button
          type="button"
          size="sm"
          variant="outline"
          className="h-7 px-2"
          onClick={onCopy}
        >
          <Copy className="mr-1 h-3.5 w-3.5" />
          Copy
        </Button>
      </div>
      <div className="break-all font-mono text-[11px]">{transferContent}</div>
    </div>
  )
}
