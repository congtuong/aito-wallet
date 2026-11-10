'use client'

import { Copy } from 'lucide-react'

import { Button } from '@/components/members/ui/button'
import { useLocale } from '@/components/members/context/locale-context'

interface BankTransferQrTransferContentProps {
  transferContent: string
  onCopy: () => void
}

export function BankTransferQrTransferContent({
  transferContent,
  onCopy,
}: BankTransferQrTransferContentProps) {
  const { t } = useLocale()

  return (
    <div className="rounded-xl border bg-muted/20 p-3 text-xs">
      <div className="mb-2 flex items-center justify-between gap-3">
        <span className="font-medium">{t('copilot.qr.transferContent')}</span>
        <Button
          type="button"
          size="sm"
          variant="outline"
          className="h-7 px-2"
          onClick={onCopy}
        >
          <Copy className="mr-1 h-3.5 w-3.5" />
          {t('copilot.qr.copy')}
        </Button>
      </div>
      <div className="break-all font-mono text-[11px]">{transferContent}</div>
    </div>
  )
}
