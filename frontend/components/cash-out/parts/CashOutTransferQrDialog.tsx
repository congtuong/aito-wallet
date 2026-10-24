import { Dialog, DialogContent } from "@/components/finance/ui/dialog";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import type { Translate } from "./cash-out-detail-actions";

interface CashOutTransferQrDialogProps {
  open: boolean;
  tenantId: string;
  selectedTransferId: string | null;
  transfers: TransferResponse[];
  members: MemberResponse[];
  onOpenChange: (open: boolean) => void;
  onSuccess: () => void;
  t: Translate;
}

/** Dialog hosting the VietQR code for a single settlement transfer. */
export function CashOutTransferQrDialog({
  open,
  tenantId,
  selectedTransferId,
  transfers,
  members,
  onOpenChange,
  onSuccess,
  t,
}: CashOutTransferQrDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="p-0 overflow-hidden">
        {selectedTransferId && (
          <SimpleTransferQrModal
            tenantId={tenantId}
            transferId={selectedTransferId}
            amount={
              transfers.find((t) => t.id === selectedTransferId)
                ?.remaining_amount || 0
            }
            receiverName={
              members.find(
                (m) =>
                  m.id ===
                  transfers.find((t) => t.id === selectedTransferId)
                    ?.to_member_id,
              )?.name || t("finance.receiver") || "Receiver"
            }
            onSuccess={() => onSuccess()}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}
