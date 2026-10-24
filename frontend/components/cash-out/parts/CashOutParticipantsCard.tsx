import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api";
import { Users } from "lucide-react";
import { getCashOutMemberShares } from "@/components/cash-out/helpers/cash-out-helpers";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";
import type { Translate } from "./cash-out-detail-actions";

interface CashOutParticipantsCardProps {
  cashOut: CashOutResponse;
  members: MemberResponse[];
  t: Translate;
}

/** Participants card — per-member share of the cash-out. */
export function CashOutParticipantsCard({
  cashOut,
  members,
  t,
}: CashOutParticipantsCardProps) {
  const memberShares = getCashOutMemberShares(cashOut);
  return (
    <Card className="border border-border h-full">
      <CardHeader className="pb-3">
        <CardTitle className="text-base font-medium flex items-center gap-2">
          <Users className="h-4 w-4 text-primary" />
          {t("cashOut.detail.participants")}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-1 max-h-[280px] overflow-y-auto pr-1 custom-scrollbar">
          {memberShares.map((share) => {
            const member = members.find((m) => m.id === share.member_id);
            return (
              <div
                key={share.member_id}
                className="flex items-center justify-between p-2 rounded-md hover:bg-muted transition-colors"
              >
                <div className="min-w-0">
                  <p className="font-medium text-sm truncate text-foreground">
                    {member?.name || t("common.unknown")}
                  </p>
                  {member?.phone && (
                    <p className="text-xs text-muted-foreground">{member.phone}</p>
                  )}
                </div>
                <p className="font-semibold text-sm text-foreground shrink-0">
                  {formatVnd(share.share_amount)}
                </p>
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}
