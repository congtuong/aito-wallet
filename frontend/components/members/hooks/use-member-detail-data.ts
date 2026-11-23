"use client";

import { useEffect, useState } from "react";

import {
  activityApi,
  eventApi,
  memberApi,
  settlementApi,
  transferApi,
} from "@/lib/api";
import type { ActivityLogResponse } from "@/components/members/types/activity";
import type { MemberResponse } from "@/components/members/types/member";
import type { DebtPair } from "@/components/members/types/settlement";
import type { EventListResponse } from "@/components/events/types/event";
import type { TransferResponse } from "@/components/transactions/types/transfer";

export interface MemberDetailData {
  member: MemberResponse | null;
  /** Member-scoped transfer history, server-filtered — never the first page
   *  of the tenant-wide feed. */
  transfers: TransferResponse[];
  /** Open debts where the member is the payer. */
  owed: DebtPair[];
  /** Open debts where the member is the creditor. */
  owedBy: DebtPair[];
  activity: ActivityLogResponse[];
  events: EventListResponse[];
}

const EMPTY: MemberDetailData = {
  member: null,
  transfers: [],
  owed: [],
  owedBy: [],
  activity: [],
  events: [],
};

/**
 * Everything the member detail sheet renders, in one load.
 *
 * The side panel and the full-page detail view are two surfaces of the same
 * view; sharing this hook is what keeps their numbers identical. Each source
 * degrades independently: a member is still shown when the debt endpoints
 * fail, and a forbidden `all-pairs` for a non-admin viewer just leaves the
 * debt lists empty.
 */
export function useMemberDetailData(
  tenantId: string,
  memberId: string | null,
  enabled: boolean = true,
): { data: MemberDetailData; loading: boolean; error: string | null } {
  const [data, setData] = useState<MemberDetailData>(EMPTY);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!enabled || !memberId) return;
    const id = memberId;
    let cancelled = false;
    setLoading(true);
    setError(null);
    setData(EMPTY);

    async function load() {
      try {
        const member = await memberApi.getById(tenantId, id);
        if (cancelled) return;
        setData((current) => ({ ...current, member }));

        const [transfersResp, pairsResp, activityResp, eventsResp] =
          await Promise.allSettled([
            // The charts read the last six months plus anything still open.
            // The endpoint bounds that server-side; walking pages here
            // downloaded the member's entire settled history to draw it.
            transferApi.memberHistory(tenantId, id),
            settlementApi.allPairs(tenantId, id),
            activityApi.list(tenantId, {
              page: 1,
              page_size: 20,
              actor: id,
            }),
            eventApi.list(tenantId, { page: 1, page_size: 50 }),
          ]);

        if (cancelled) return;
        setData({
          member,
          transfers:
            transfersResp.status === "fulfilled" ? transfersResp.value : [],
          owed:
            pairsResp.status === "fulfilled"
              ? (pairsResp.value.owed ?? [])
              : [],
          owedBy:
            pairsResp.status === "fulfilled"
              ? (pairsResp.value.owed_by ?? [])
              : [],
          activity:
            activityResp.status === "fulfilled"
              ? (activityResp.value.items ?? [])
              : [],
          events:
            eventsResp.status === "fulfilled"
              ? (eventsResp.value.items ?? []).filter(
                  (event) => event.created_by_member_id === id,
                )
              : [],
        });
      } catch (err) {
        if (cancelled) return;
        setError(
          err instanceof Error && err.message
            ? err.message
            : "Failed to load member",
        );
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [tenantId, memberId, enabled]);

  return { data, loading, error };
}
