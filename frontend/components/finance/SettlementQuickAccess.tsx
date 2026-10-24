"use client";

import { useState } from "react";
import { QrCode } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { Dialog, DialogContent } from "@/components/finance/ui/dialog";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { useLocale } from "@/components/members/context/locale-context";

interface Props {
  tenantId: string;
  transfers: TransferResponse[];
  members: MemberResponse[];
  onSettled: () => void;
}

// Quick-access banner shown when current member has pending outgoing transfers.
// One tap → opens QR for the first pending transfer (greedy UX per motion-craft §1
// state-change 200-300ms — no surprise flows).
export function SettlementQuickAccess({
  tenantId,
  transfers,
  members,
  onSettled,
}: Props) {
  const { t } = useLocale();
  const [selectedTransferId, setSelectedTransferId] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  const firstDebt = transfers.find((t) => t.status === "pending");
  if (!firstDebt) return null;

  const receiver =
    members.find((m) => m.id === firstDebt.to_member_id)?.name ||
    t("finance.receiver");

  return (
    <div className="bg-card border border-primary/40 p-5 rounded-xl flex flex-col md:flex-row items-center justify-between gap-4">
      <div className="space-y-1 text-center md:text-left">
        <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-accent/10 text-accent text-xs font-medium">
          <QrCode className="h-3 w-3" />
          {t("finance.settlement.actionRequired")}
        </div>
        <h2 className="text-lg font-semibold tracking-tight">
          {t("finance.settlement.pendingTitle")}
        </h2>
        <p className="text-sm text-muted-foreground max-w-md">
          {t("finance.settlement.pendingDescription")}
        </p>
      </div>

      <Dialog open={open} onOpenChange={setOpen}>
        <Button
          className="h-9 rounded-lg"
          onClick={() => {
            setSelectedTransferId(firstDebt.id);
            setOpen(true);
          }}
        >
          {t("finance.settlement.settleNow")}
        </Button>

        <DialogContent className="p-0 overflow-hidden">
          {selectedTransferId && (
            <SimpleTransferQrModal
              tenantId={tenantId}
              transferId={selectedTransferId}
              amount={firstDebt.amount}
              receiverName={receiver}
              onSuccess={() => {
                onSettled();
                setOpen(false);
              }}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
