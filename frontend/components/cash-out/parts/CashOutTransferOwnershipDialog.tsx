import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { Button } from "@/components/members/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/transactions/ui/select";
import { Loader2 } from "lucide-react";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";
import type { Translate } from "./cash-out-detail-actions";

interface CashOutTransferOwnershipDialogProps {
  open: boolean;
  cashOut: CashOutResponse;
  members: MemberResponse[];
  newOwnerId: string;
  isTransferring: boolean;
  getMemberName: (memberId: string) => string;
  onOpenChange: (open: boolean) => void;
  onNewOwnerIdChange: (value: string) => void;
  onCancel: () => void;
  onConfirm: () => void;
  t: Translate;
}

/** Dialog for handing the cash-out over to a different payer. */
export function CashOutTransferOwnershipDialog({
  open,
  cashOut,
  members,
  newOwnerId,
  isTransferring,
  getMemberName,
  onOpenChange,
  onNewOwnerIdChange,
  onCancel,
  onConfirm,
  t,
}: CashOutTransferOwnershipDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="rounded-xl">
        <DialogHeader>
          <DialogTitle>
            {t("cashOut.detail.transfer.title") || "Transfer Ownership"}
          </DialogTitle>
          <DialogDescription>
            {t("cashOut.detail.transfer.desc", {
              name: getMemberName(cashOut.paid_by),
            }) ||
              `Select a new owner for this cash out. The current owner is ${getMemberName(cashOut.paid_by)}.`}
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-3 py-3">
          <div className="space-y-1.5">
            <label htmlFor="new-owner" className="text-sm font-medium">
              {t("cashOut.detail.transfer.newOwner") || "New Owner"}
            </label>
            <Select value={newOwnerId} onValueChange={onNewOwnerIdChange}>
              <SelectTrigger id="new-owner" className="rounded-lg h-9">
                <SelectValue
                  placeholder={
                    t("cashOut.detail.transfer.selectMember") ||
                    "Select a member"
                  }
                />
              </SelectTrigger>
              <SelectContent className="z-[502]">
                {members
                  .filter((m) => m.id !== cashOut.paid_by)
                  .map((member) => (
                    <SelectItem key={member.id} value={member.id}>
                      {member.name}
                    </SelectItem>
                  ))}
              </SelectContent>
            </Select>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" className="rounded-lg h-9" onClick={onCancel}>
            {t("common.cancel") || "Cancel"}
          </Button>
          <Button
            onClick={onConfirm}
            disabled={!newOwnerId || isTransferring}
            className="rounded-lg h-9"
          >
            {isTransferring && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
            {t("cashOut.detail.transfer.confirm") || "Transfer"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
