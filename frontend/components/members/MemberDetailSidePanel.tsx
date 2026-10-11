"use client";

import { useEffect, useState } from "react";
import { Loader2, Pencil, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { SidePanel, SidePanelHeader, SidePanelTitle } from "@/components/ui/side-panel";
import { MemberDetailTabs } from "./MemberDetailTabs";
import { ResetPinButton } from "@/components/members/ResetPinButton";
import { useLocale } from "@/lib/locale-context";
import {
  activityApi,
  eventApi,
  memberApi,
  settlementApi,
  transferApi,
} from "@/lib/api";
import type {
  ActivityLogResponse,
  DebtPair,
  EventListResponse,
  MemberResponse,
  TransferResponse,
} from "@/lib/types";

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
      <SidePanelHeader className="p-6 pb-3">
        <SidePanelTitle className="text-xl font-semibold">
          {member?.name ?? (loading ? "Loading…" : "Member")}
        </SidePanelTitle>
      </SidePanelHeader>
      <div className="flex-1 overflow-y-auto px-6 pb-6">
        {loading && !member ? (
          <div className="flex h-40 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : member ? (
          <MemberDetailTabs
            member={member}
            activity={activity}
            transfers={transfers}
            events={events}
            debtPairs={debtPairs}
          />
        ) : null}
      </div>

      {member && (onEdit || onDelete) ? (
        <div
          className="border-t border-border bg-background/50 px-6 py-3 flex items-center justify-end gap-2"
          data-testid="member-detail-panel-actions"
        >
          {onEdit ? (
            <Button
              variant="ghost"
              size="sm"
              className="rounded-md"
              onClick={() => onEdit(member.id)}
              data-testid="member-detail-panel-edit"
            >
              <Pencil className="mr-1.5 h-3.5 w-3.5" />
              {t("members.action.edit")}
            </Button>
          ) : null}
          <ResetPinButton
            tenantId={tenantId}
            memberId={member.id}
            memberName={member.name}
          />
          {onDelete ? (
            <Button
              variant="ghost"
              size="sm"
              className="rounded-md hover:text-destructive"
              onClick={() => onDelete(member.id)}
              data-testid="member-detail-panel-delete"
            >
              <Trash2 className="mr-1.5 h-3.5 w-3.5" />
              {t("members.action.delete")}
            </Button>
          ) : null}
        </div>
      ) : null}
    </SidePanel>
  );
}
