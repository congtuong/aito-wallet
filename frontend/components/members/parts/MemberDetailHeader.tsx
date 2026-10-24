"use client";

import { SidePanelHeader, SidePanelTitle } from "@/components/members/ui/side-panel";

interface MemberDetailHeaderProps {
  memberName?: string;
  loading: boolean;
}

export function MemberDetailHeader({
  memberName,
  loading,
}: MemberDetailHeaderProps) {
  return (
    <SidePanelHeader className="p-6 pb-3">
      <SidePanelTitle className="text-xl font-semibold">
        {memberName ?? (loading ? "Loading…" : "Member")}
      </SidePanelTitle>
    </SidePanelHeader>
  );
}
