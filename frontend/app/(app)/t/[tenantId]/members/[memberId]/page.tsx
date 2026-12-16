"use client";

import { use } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";

import { MemberDetailHeader } from "@/components/members/MemberDetailHeader";
import { MemberDetailTabs } from "@/components/members/MemberDetailTabs";
import { useLocale } from "@/components/members/context/locale-context";
import { useMemberDetailData } from "@/components/members/hooks/use-member-detail-data";

interface Props {
  params: Promise<{ tenantId: string; memberId: string }>;
}

export default function MemberDetailPage({ params }: Props) {
  const router = useRouter();
  const { tenantId, memberId } = use(params);
  const { t } = useLocale();
  const { data, loading, error } = useMemberDetailData(tenantId, memberId);

  if (loading && !data.member) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  if (error && !data.member) {
    return (
      <div className="space-y-4 p-6">
        <p className="text-sm text-destructive">
          {error || t("members.detail.loadFailed")}
        </p>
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

  if (!data.member) {
    return null;
  }

  return (
    <div className="space-y-6 pb-20">
      <div className="animate-page-in">
        <MemberDetailHeader
          tenantId={tenantId}
          member={data.member}
          loading={loading}
        />
      </div>
      <MemberDetailTabs
        tenantId={tenantId}
        member={data.member}
        activity={data.activity}
        transfers={data.transfers}
        events={data.events}
        owed={data.owed}
        owedBy={data.owedBy}
      />
    </div>
  );
}
