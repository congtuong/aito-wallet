"use client";

import { useEffect, useState } from "react";

import { SidePanel } from "@/components/members/ui/side-panel";
import { useLocale } from "@/components/members/context/locale-context";
import { activityApi } from "@/components/activity/api/activity";
import { eventApi } from "@/components/events/api/event";
import { memberApi } from "@/components/members/api/member";
import { settlementApi } from "@/components/members/api/settlement";
import { transferApi } from "@/components/members/api/transfer";
import type { ActivityLogResponse } from "@/components/members/types/activity";
import type { DebtPair } from "@/components/members/types/settlement";
import type { EventListResponse } from "@/components/events/types/event";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { MemberDetailHeader } from "./parts/MemberDetailHeader";
import { MemberDetailBody } from "./parts/MemberDetailBody";
import { MemberDetailActionBar } from "./parts/MemberDetailActionBar";

interface Props {
  tenantId: string;
  memberId: string | null;
  open: boolean;
  onClose: () => void;
  /**
   * Admin actions surfaced at the bottom of the panel so admins don't need
   * to close the panel to perform common operations. Callers that pass these
   * get an inline footer with edit / reset-PIN / delete.
   */
  onEdit?: (memberId: string) => void;
  onDelete?: (memberId: string) => void;
}

// Side-panel variant of the member detail page. Renders the same
// MemberDetailTabs content (profile / activity / transfers / events / settle)
// so row-click on the members list can show the info inline without
// navigating to a separate page. Admins get an inline footer with edit,
// reset-PIN, and delete shortcuts so they never need to close the panel.
export function MemberDetailSidePanel({
  tenantId,
  memberId,
  open,
  onClose,
  onEdit,
  onDelete,
}: Props) {
  const { t } = useLocale();
  const [member, setMember] = useState<MemberResponse | null>(null);
  const [activity, setActivity] = useState<ActivityLogResponse[]>([]);
  const [transfers, setTransfers] = useState<TransferResponse[]>([]);
  const [events, setEvents] = useState<EventListResponse[]>([]);
  const [debtPairs, setDebtPairs] = useState<DebtPair[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!open || !memberId) return;
    // Capture once — TS narrows the const to `string` for the rest of the
    // effect body, no need for `!` assertions on every call.
    const id = memberId;
    let cancelled = false;
    setLoading(true);

    async function load() {
      try {
        const memberResp = await memberApi.getById(tenantId, id);
        if (cancelled) return;
        setMember(memberResp);

        const [activityResp, transfersResp, eventsResp, debtResp] =
          await Promise.allSettled([
            activityApi.list(tenantId, { page: 1, page_size: 20 }),
            transferApi.list(tenantId, 1, 20),
            eventApi.list(tenantId, { page: 1, page_size: 20 }),
            settlementApi.debtPairs(tenantId, id),
          ]);

        if (cancelled) return;
        if (activityResp.status === "fulfilled") {
          setActivity(
            (activityResp.value.items ?? []).filter(
              (entry) => entry.member_id === id,
            ),
          );
        }
        if (transfersResp.status === "fulfilled") {
          setTransfers(
            (transfersResp.value.items ?? []).filter(
              (t) => t.from_member_id === id || t.to_member_id === id,
            ),
          );
        }
        if (eventsResp.status === "fulfilled") {
          setEvents(eventsResp.value.items ?? []);
        }
        if (debtResp.status === "fulfilled") {
          setDebtPairs(debtResp.value);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [tenantId, memberId, open]);

  return (
    <SidePanel
      open={open}
      onClose={onClose}
      showBackdrop
      ariaLabel="Member detail"
    >
      <MemberDetailHeader
        memberName={member?.name}
        loading={loading}
      />
      <div className="flex-1 overflow-y-auto px-6 pb-6">
        <MemberDetailBody
          member={member}
          loading={loading}
          activity={activity}
          transfers={transfers}
          events={events}
          debtPairs={debtPairs}
        />
      </div>

      <MemberDetailActionBar
        t={t}
        tenantId={tenantId}
        member={member}
        onEdit={onEdit}
        onDelete={onDelete}
      />
    </SidePanel>
  );
}
