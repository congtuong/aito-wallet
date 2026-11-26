"use client";

import { MemberDetailTabs } from "../MemberDetailTabs";
import { MemberDetailLoadingState } from "./MemberDetailLoadingState";
import type { ViewerIdentity } from "./member-overview";
import type { ActivityLogResponse } from "@/components/members/types/activity";
import type { DebtPair } from "@/components/members/types/settlement";
import type { EventListResponse } from "@/components/events/types/event";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";

interface MemberDetailBodyProps {
  tenantId: string;
  member: MemberResponse | null;
  loading: boolean;
  activity: ActivityLogResponse[];
  transfers: TransferResponse[];
  events: EventListResponse[];
  owed: DebtPair[];
  owedBy: DebtPair[];
  viewer?: ViewerIdentity | null;
}

export function MemberDetailBody({
  tenantId,
  member,
  loading,
  activity,
  transfers,
  events,
  owed,
  owedBy,
  viewer,
}: MemberDetailBodyProps) {
  if (loading && !member) {
    return <MemberDetailLoadingState />;
  }
  if (!member) return null;

  return (
    <MemberDetailTabs
      tenantId={tenantId}
      member={member}
      activity={activity}
      transfers={transfers}
      events={events}
      owed={owed}
      owedBy={owedBy}
      viewer={viewer}
    />
  );
}
