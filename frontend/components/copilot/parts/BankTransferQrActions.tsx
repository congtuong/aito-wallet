import { CheckCircle2, Loader2, Send, XCircle } from 'lucide-react'

import { Button } from '@/components/members/ui/button'

export type BankTransferQrAction = 'requestReview' | 'approve' | 'reject'

interface BankTransferQrActionsProps {
  status: string
  isSubmitting: boolean
  onAction: (action: BankTransferQrAction) => void
}

export function BankTransferQrActions({
  status,
  isSubmitting,
  onAction,
}: BankTransferQrActionsProps) {
  return (
    <div className="flex flex-wrap gap-2">
      {status === 'pending' ? (
        <Button
          type="button"
          size="sm"
          className="h-8"
          disabled={isSubmitting}
          onClick={() => onAction('requestReview')}
        >
          {isSubmitting ? (
            <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
          ) : (
            <Send className="mr-2 h-3.5 w-3.5" />
          )}
          Request review
        </Button>
      ) : null}

      {status === 'progressing' ? (
        <>
          <Button
            type="button"
            size="sm"
            className="h-8"
            disabled={isSubmitting}
            onClick={() => onAction('approve')}
          >
            {isSubmitting ? (
              <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
            ) : (
              <CheckCircle2 className="mr-2 h-3.5 w-3.5" />
            )}
            Approve
          </Button>
          <Button
            type="button"
            size="sm"
            variant="destructive"
            className="h-8"
            disabled={isSubmitting}
            onClick={() => onAction('reject')}
          >
            {isSubmitting ? (
              <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
            ) : (
              <XCircle className="mr-2 h-3.5 w-3.5" />
            )}
            Reject
          </Button>
        </>
      ) : null}
    </div>
  )
}
