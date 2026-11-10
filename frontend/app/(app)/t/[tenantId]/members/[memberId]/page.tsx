"use client";

import { use, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";

import { MemberDetailHeader } from "@/components/members/MemberDetailHeader";
import { MemberDetailTabs } from "@/components/members/MemberDetailTabs";
import { useLocale } from "@/components/members/context/locale-context";
import {
  activityApi,
  eventApi,
  memberApi,
  settlementApi,
  transferApi,
} from "@/lib/api";
import type { ActivityLogResponse } from "@/components/members/types/activity";
import type { DebtPair } from "@/components/members/types/settlement";
import type { EventListResponse } from "@/components/events/types/event";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";

interface Props {
  params: Promise<{ tenantId: string; memberId: string }>;
}

export default function MemberDetailPage({ params }: Props) {
  const router = useRouter();
  const { tenantId, memberId } = use(params);
  const { t } = useLocale();

  const [member, setMember] = useState<MemberResponse | null>(null);
  const [activity, setActivity] = useState<ActivityLogResponse[]>([]);
  const [transfers, setTransfers] = useState<TransferResponse[]>([]);
  const [events, setEvents] = useState<EventListResponse[]>([]);
  const [debtPairs, setDebtPairs] = useState<DebtPair[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const memberResp = await memberApi.getById(tenantId, memberId);
        if (cancelled) return;
        setMember(memberResp);
        setLoading(false);

        // Lazy-load the tab data in parallel — the detail page renders the
        // header immediately and the tabs hydrate as each tab is opened, but
        // we pre-warm Profile + Activity since those are the two defaults
        // users land on most often. Transfers/events/settle follow on demand
        // but fetching upfront keeps the page snappy when the user clicks.
        const [activityResp, transfersResp, eventsResp, debtResp] =
          await Promise.allSettled([
            activityApi.list(tenantId, { page: 1, page_size: 20 }),
            transferApi.list(tenantId, 1, 20),
            eventApi.list(tenantId, { page: 1, page_size: 20 }),
            settlementApi.debtPairs(tenantId, memberId),
          ]);

        if (cancelled) return;

        if (activityResp.status === "fulfilled") {
          setActivity(
            (activityResp.value.items ?? []).filter(
              (entry) => entry.member_id === memberId,
            ),
          );
        }
        if (transfersResp.status === "fulfilled") {
          setTransfers(
            (transfersResp.value.items ?? []).filter(
              (t) =>
                t.from_member_id === memberId || t.to_member_id === memberId,
            ),
          );
        }
        if (eventsResp.status === "fulfilled") {
          setEvents(eventsResp.value.items ?? []);
        }
        if (debtResp.status === "fulfilled") {
          setDebtPairs(debtResp.value);
        }
      } catch (err: unknown) {
        if (cancelled) return;
        const message =
          (err as { message?: string })?.message || t("members.detail.loadFailed");
        setError(message);
        setLoading(false);
        toast.error(message);
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [tenantId, memberId]);

  if (loading && !member) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  if (error && !member) {
    return (
      <div className="space-y-4 p-6">
        <p className="text-sm text-destructive">{error}</p>
        <button
          type="button"
          onClick={() => router.push(`/t/${tenantId}/members`)}
          className="text-sm underline"
        >
          {t("members.detail.back")}
        </button>
      </div>
    );
  }

  if (!member) {
    return null;
  }

  return (
    <div className="space-y-6 pb-20">
      <MemberDetailHeader
        tenantId={tenantId}
        member={member}
        loading={loading}
      />
      <MemberDetailTabs
        member={member}
        activity={activity}
        transfers={transfers}
        events={events}
        debtPairs={debtPairs}
      />
    </div>
  );
}
