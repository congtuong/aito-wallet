"use client";

import { MemberDetailTabs } from "../MemberDetailTabs";
import { MemberDetailLoadingState } from "./MemberDetailLoadingState";
import type { ActivityLogResponse } from "@/components/members/types/activity";
import type { DebtPair } from "@/components/members/types/settlement";
import type { EventListResponse } from "@/components/events/types/event";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";

interface MemberDetailBodyProps {
  member: MemberResponse | null;
  loading: boolean;
  activity: ActivityLogResponse[];
  transfers: TransferResponse[];
  events: EventListResponse[];
  debtPairs: DebtPair[];
}

export function MemberDetailBody({
  member,
  loading,
  activity,
  transfers,
  events,
  debtPairs,
}: MemberDetailBodyProps) {
  if (loading && !member) {
    return <MemberDetailLoadingState />;
  }
  if (!member) return null;

  return (
    <MemberDetailTabs
      member={member}
      activity={activity}
      transfers={transfers}
      events={events}
      debtPairs={debtPairs}
    />
  );
}
