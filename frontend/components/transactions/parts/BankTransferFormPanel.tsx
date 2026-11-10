"use client";

import { Loader2 } from "lucide-react";
import { formatVnd } from "@/lib/api";
import { Button } from "@/components/members/ui/button";
import { Label } from "@/components/settings/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/transactions/ui/select";
import type { BankConfigResponse } from "@/components/transactions/types/bank-config";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { getMemberName } from "./bank-transfer-helpers";
import { useLocale } from "@/components/members/context/locale-context";

export interface PendingTransferSelectProps {
  members: MemberResponse[];
  transfers: TransferResponse[];
  selectedTransferId: string;
  onSelectTransfer: (value: string) => void;
}

export function PendingTransferSelect({
  members,
  transfers,
  selectedTransferId,
  onSelectTransfer,
}: PendingTransferSelectProps) {
  return (
    <div className="space-y-2">
      <Label htmlFor="settlementTransfer">Pending settlement *</Label>
      <Select
        value={selectedTransferId}
        onValueChange={onSelectTransfer}
      >
        <SelectTrigger id="settlementTransfer">
          <SelectValue placeholder="Select pending transfer" />
        </SelectTrigger>
        <SelectContent>
          {transfers.map((transfer) => (
            <SelectItem key={transfer.id} value={transfer.id}>
              {getMemberName(members, transfer.to_member_id)} · {formatVnd(transfer.amount)}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {transfers.length === 0 ? (
        <p className="text-xs text-muted-foreground">
          No pending Bank QR settlements are available for you.
        </p>
      ) : null}
    </div>
  );
}

export interface TransferSummaryPanelProps {
  members: MemberResponse[];
  selectedTransfer: TransferResponse | null;
}

export function TransferSummaryPanel({
  members,
  selectedTransfer,
}: TransferSummaryPanelProps) {
  return (
    <div className="space-y-2 rounded-xl border bg-muted/20 p-3 text-sm">
      <p className="text-muted-foreground">Receiver</p>
      <p className="font-medium">
        {selectedTransfer
          ? getMemberName(members, selectedTransfer.to_member_id)
          : "Select a transfer"}
      </p>
      <p className="text-muted-foreground">Amount</p>
      <p className="font-medium">
        {selectedTransfer
          ? formatVnd(selectedTransfer.amount)
          : "-"}
      </p>
    </div>
  );
}

export interface ReceivingAccountSelectProps {
  bankConfigs: BankConfigResponse[];
  selectedBankConfigId: string | null;
  onSelectBankConfig: (value: string | null) => void;
}

export function ReceivingAccountSelect({
  bankConfigs,
  selectedBankConfigId,
  onSelectBankConfig,
}: ReceivingAccountSelectProps) {
  const { t } = useLocale()

  return (
    <div className="space-y-2">
      <Label htmlFor="bankConfig">{t('transfer.account.receiving')}</Label>
      <Select
        value={selectedBankConfigId ?? ""}
        onValueChange={(value) => onSelectBankConfig(value || null)}
      >
        <SelectTrigger id="bankConfig">
          <SelectValue placeholder={t('transfer.account.personal')} />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="">{t('transfer.account.personal')}</SelectItem>
          {bankConfigs.map((config) => (
            <SelectItem key={config.id} value={config.id}>
              {config.bank_short_name} - {config.bank_account_number}
              {config.is_default && ` (${t('transfer.account.default')})`}
              {config.label && ` - ${config.label}`}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

export interface BankTransferFormPanelProps {
  members: MemberResponse[];
  pendingSettlementTransfers: TransferResponse[];
  selectedTransferId: string;
  onSelectTransfer: (value: string) => void;
  selectedSettlementTransfer: TransferResponse | null;
  bankConfigs: BankConfigResponse[];
  selectedBankConfigId: string | null;
  onSelectBankConfig: (value: string | null) => void;
  isGeneratingTransferQr: boolean;
  canGenerate: boolean;
  onGenerate: () => void;
}

export function BankTransferFormPanel({
  members,
  pendingSettlementTransfers,
  selectedTransferId,
  onSelectTransfer,
  selectedSettlementTransfer,
  bankConfigs,
  selectedBankConfigId,
  onSelectBankConfig,
  isGeneratingTransferQr,
  canGenerate,
  onGenerate,
}: BankTransferFormPanelProps) {
  return (
    <div className="min-w-0 space-y-4">
      <div className="grid gap-4 md:grid-cols-2">
        <PendingTransferSelect
          members={members}
          transfers={pendingSettlementTransfers}
          selectedTransferId={selectedTransferId}
          onSelectTransfer={onSelectTransfer}
        />
        <TransferSummaryPanel
          members={members}
          selectedTransfer={selectedSettlementTransfer}
        />
      </div>

      {bankConfigs.length > 0 && (
        <ReceivingAccountSelect
          bankConfigs={bankConfigs}
          selectedBankConfigId={selectedBankConfigId}
          onSelectBankConfig={onSelectBankConfig}
        />
      )}

      <p className="text-xs text-muted-foreground">
        The backend generates `BM&lt;transfer_id&gt;` content from the selected
        settlement transfer, so the webhook can complete that exact debt.
      </p>

      <Button
        type="button"
        onClick={onGenerate}
        disabled={isGeneratingTransferQr || !canGenerate}
      >
        {isGeneratingTransferQr ? (
          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
        ) : null}
        Generate VietQR
      </Button>
    </div>
  );
}
