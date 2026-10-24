'use client';

import { CheckCircle2, Loader2, XCircle } from 'lucide-react';
import { Button } from '@/components/members/ui/button';

type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

export type TransferConfirmState =
  | 'idle'
  | 'confirming_approve'
  | 'confirming_reject';

interface TransferApprovalButtonsProps {
  t: Translate;
  size: 'sm';
  hasApprove: boolean;
  hasReject: boolean;
  isLoading: boolean;
  onApprove: () => void;
  onReject: () => void;
}

export function TransferApprovalButtons({
  t,
  size,
  hasApprove,
  hasReject,
  isLoading,
  onApprove,
  onReject,
}: TransferApprovalButtonsProps) {
  return (
    <div className="flex gap-2 mt-2">
      {hasApprove && (
        <Button
          size={size}
          onClick={onApprove}
          disabled={isLoading}
        >
          <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
          {t('notifications.actions.approve')}
        </Button>
      )}
      {hasReject && (
        <Button
          size={size}
          variant="destructive"
          onClick={onReject}
          disabled={isLoading}
        >
          <XCircle className="h-3.5 w-3.5 mr-1" />
          {t('notifications.actions.reject')}
        </Button>
      )}
    </div>
  );
}

interface TransferApprovalConfirmProps {
  t: Translate;
  size: 'sm';
  confirmState: TransferConfirmState;
  isLoading: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function TransferApprovalConfirm({
  t,
  size,
  confirmState,
  isLoading,
  onConfirm,
  onCancel,
}: TransferApprovalConfirmProps) {
  return (
    <div className="mt-2 space-y-2">
      <p className="text-sm text-muted-foreground">
        {confirmState === 'confirming_approve'
          ? t('notifications.actions.confirmApprove')
          : t('notifications.actions.confirmReject')}
      </p>
      <div className="flex gap-2">
        <Button
          size={size}
          variant={confirmState === 'confirming_approve' ? 'default' : 'destructive'}
          onClick={onConfirm}
          disabled={isLoading}
        >
          {isLoading ? (
            <>
              <Loader2 className="h-3.5 w-3.5 mr-1 animate-spin" />
              {confirmState === 'confirming_approve'
                ? t('notifications.actions.approving')
                : t('notifications.actions.rejecting')}
            </>
          ) : (
            t('notifications.actions.confirm')
          )}
        </Button>
        <Button
          size={size}
          variant="outline"
          onClick={onCancel}
          disabled={isLoading}
        >
          {t('notifications.actions.cancel')}
        </Button>
      </div>
    </div>
  );
}
