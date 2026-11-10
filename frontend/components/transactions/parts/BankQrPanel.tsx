"use client";

import Image from "next/image";
import { CheckCircle2, Copy, Loader2, Send, XCircle } from "lucide-react";
import { formatVnd } from "@/lib/api";
import { Badge } from "@/components/members/ui/badge";
import { Button } from "@/components/members/ui/button";
import { Textarea } from "@/components/events/ui/textarea";
import type { BankTransferQRResponse } from "@/components/transactions/types/payment";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { useLocale } from "@/components/members/context/locale-context";
import { getMemberName, getStatusVariant } from "./bank-transfer-helpers";

export interface BankQrImageProps {
  dataUrl: string;
}

export function BankQrImage({ dataUrl }: BankQrImageProps) {
  return (
    <div className="overflow-hidden rounded-xl border bg-white p-4">
      <Image
        src={dataUrl}
        alt="Generated Bank QR"
        width={280}
        height={280}
        unoptimized
        className="mx-auto h-auto w-full max-w-[280px]"
      />
    </div>
  );
}

export interface BankQrAccountDetailsProps {
  qrResponse: BankTransferQRResponse;
  onCopyText: (value: string, label: string) => void;
}

export function BankQrAccountDetails({
  qrResponse,
  onCopyText,
}: BankQrAccountDetailsProps) {
  return (
    <>
      <div>
        <p className="text-muted-foreground">Account name</p>
        <p className="font-medium">{qrResponse.bank_account_name}</p>
      </div>
      <div>
        <p className="text-muted-foreground">Account number</p>
        <div className="flex items-center gap-2">
          <p className="font-mono">{qrResponse.bank_account_number}</p>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={() =>
              onCopyText(
                qrResponse.bank_account_number,
                "Account number",
              )
            }
            aria-label="Copy account number"
            title="Copy account number"
          >
            <Copy className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </div>
      <div>
        <p className="text-muted-foreground">Bank BIN</p>
        <p className="font-mono">{qrResponse.bank_bin}</p>
      </div>
      <div>
        <p className="text-muted-foreground">Transfer content</p>
        <div className="flex items-start gap-2">
          <Textarea
            id="bank-transfer-content"
            aria-label="Transfer content"
            readOnly
            value={qrResponse.transfer_content}
            className="min-h-[72px] font-mono"
          />
          <Button
            type="button"
            variant="outline"
            size="icon"
            onClick={() =>
              onCopyText(
                qrResponse.transfer_content,
                "Transfer content",
              )
            }
            aria-label="Copy transfer content"
            title="Copy transfer content"
          >
            <Copy className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </div>
    </>
  );
}

export interface BankQrActionButtonsProps {
  status: string;
  isReceiver: boolean;
  isProcessingAction: boolean;
  hasQrResponse: boolean;
  onRequestReview: () => void;
  onApprove: () => void;
  onReject: () => void;
}

export function BankQrActionButtons({
  status,
  isReceiver,
  isProcessingAction,
  hasQrResponse,
  onRequestReview,
  onApprove,
  onReject,
}: BankQrActionButtonsProps) {
  return (
    <>
      {status === "pending" && (
        <Button
          type="button"
          variant="secondary"
          className="w-full"
          disabled={isProcessingAction || !hasQrResponse}
          onClick={onRequestReview}
        >
          {isProcessingAction ? (
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
          ) : (
            <Send className="mr-2 h-4 w-4" />
          )}
          Request receiver review
        </Button>
      )}

      {status === "progressing" && isReceiver && (
        <div className="grid grid-cols-2 gap-2">
          <Button
            type="button"
            variant="default"
            disabled={isProcessingAction}
            onClick={onApprove}
          >
             {isProcessingAction ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <CheckCircle2 className="mr-2 h-4 w-4" />
            )}
            Confirm
          </Button>
          <Button
            type="button"
            variant="destructive"
            disabled={isProcessingAction}
            onClick={onReject}
          >
            {isProcessingAction ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <XCircle className="mr-2 h-4 w-4" />
            )}
            Reject
          </Button>
        </div>
      )}

      {status === "progressing" && !isReceiver && (
        <div className="rounded-lg bg-primary/10 p-3 text-center text-xs font-medium text-primary">
          Waiting for receiver confirmation...
        </div>
      )}
    </>
  );
}

export interface BankQrDetailsListProps {
  members: MemberResponse[];
  transfer: TransferResponse;
  qrResponse: BankTransferQRResponse | null;
  isProcessingAction: boolean;
  currentMemberId: string | undefined;
  onCopyText: (value: string, label: string) => void;
  onRequestReview: () => void;
  onApprove: () => void;
  onReject: () => void;
}

export function BankQrDetailsList({
  members,
  transfer,
  qrResponse,
  isProcessingAction,
  currentMemberId,
  onCopyText,
  onRequestReview,
  onApprove,
  onReject,
}: BankQrDetailsListProps) {
  const { t } = useLocale();

  return (
    <div className="space-y-3 text-sm">
      <div>
        <p className="text-muted-foreground">{t('transfer.qr.receiverLabel')}</p>
        <p className="font-medium">
          {getMemberName(members, transfer.to_member_id)}
        </p>
      </div>
      {qrResponse && (
        <BankQrAccountDetails
          qrResponse={qrResponse}
          onCopyText={onCopyText}
        />
      )}
      <div>
        <p className="text-muted-foreground">{t('transfer.qr.statusLabel')}</p>
        <Badge variant={getStatusVariant(transfer.status)}>
          {t(`finance.status.transfer.${transfer.status}`)}
        </Badge>
      </div>
      <div>
        <p className="text-muted-foreground">{t('transfer.qr.referenceLabel')}</p>
        <p className="break-all font-mono text-xs">{transfer.id}</p>
      </div>
      <div>
        <p className="text-muted-foreground">{t('transfer.qr.amountLabel')}</p>
        <p className="font-medium">{formatVnd(transfer.amount)}</p>
      </div>

      <div className="pt-2">
        <BankQrActionButtons
          status={transfer.status}
          isReceiver={currentMemberId === transfer.to_member_id}
          isProcessingAction={isProcessingAction}
          hasQrResponse={qrResponse !== null}
          onRequestReview={onRequestReview}
          onApprove={onApprove}
          onReject={onReject}
        />
      </div>
    </div>
  );
}

export function BankQrEmptyState() {
  return (
    <div className="flex h-full min-h-[260px] items-center justify-center text-center text-sm text-muted-foreground">
      Select one of your pending settlement transfers to generate a
      Bank QR.
    </div>
  );
}

export interface BankQrPanelProps {
  members: MemberResponse[];
  selectedTransfer: TransferResponse | null;
  qrResponse: BankTransferQRResponse | null;
  qrDataUrl: string | null;
  isProcessingAction: boolean;
  currentMemberId: string | undefined;
  onCopyText: (value: string, label: string) => void;
  onRequestReview: () => void;
  onApprove: () => void;
  onReject: () => void;
}

export function BankQrPanel({
  members,
  selectedTransfer,
  qrResponse,
  qrDataUrl,
  isProcessingAction,
  currentMemberId,
  onCopyText,
  onRequestReview,
  onApprove,
  onReject,
}: BankQrPanelProps) {
  return (
    <div className="min-w-0 rounded-2xl border bg-muted/20 p-4 transition-colors hover:bg-muted/30">
      {selectedTransfer ? (
        <div className="space-y-4">
          {qrResponse && qrDataUrl && <BankQrImage dataUrl={qrDataUrl} />}

          <BankQrDetailsList
            members={members}
            transfer={selectedTransfer}
            qrResponse={qrResponse}
            isProcessingAction={isProcessingAction}
            currentMemberId={currentMemberId}
            onCopyText={onCopyText}
            onRequestReview={onRequestReview}
            onApprove={onApprove}
            onReject={onReject}
          />
        </div>
      ) : (
        <BankQrEmptyState />
      )}
    </div>
  );
}
