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

interface DetailState {
  scope: string | null;
  data: MemberDetailData;
  error: string | null;
  settled: boolean;
}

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
  const scope = enabled && memberId ? `${tenantId}\u0000${memberId}` : null;
  const [state, setState] = useState<DetailState>({
    scope: null,
    data: EMPTY,
    error: null,
    settled: false,
  });

  useEffect(() => {
    if (!scope || !memberId) return;
    const id = memberId;
    let cancelled = false;

    async function load() {
      // Run all five requests together and commit one complete snapshot.
      // The old implementation rendered the header/tabs as soon as the
      // member lookup resolved, then repainted every number when the other
      // four calls landed — a visible two-pass load.
      const [memberResp, transfersResp, pairsResp, activityResp, eventsResp] =
        await Promise.allSettled([
          memberApi.getById(tenantId, id),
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

      if (memberResp.status === "rejected") {
        const err = memberResp.reason;
        const message =
          err instanceof Error && err.message
            ? err.message
            : "Failed to load member";
        setState((previous) => ({
          scope,
          data: previous.scope === scope ? previous.data : EMPTY,
          error: message,
          settled: true,
        }));
        return;
      }

      const member = memberResp.value;
      setState({
        scope,
        data: {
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
        },
        error: null,
        settled: true,
      });
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [scope, tenantId, memberId]);

  const active = scope !== null && state.scope === scope;
  return {
    data: active ? state.data : EMPTY,
    loading: scope !== null && !(active && state.settled),
    error: active ? state.error : null,
  };
}
