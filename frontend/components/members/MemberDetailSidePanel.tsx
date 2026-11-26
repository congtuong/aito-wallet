"use client";

import { SidePanel } from "@/components/members/ui/side-panel";
import { useLocale } from "@/components/members/context/locale-context";
import { useMemberDetailData } from "@/components/members/hooks/use-member-detail-data";
import { MemberDetailHeader } from "./parts/MemberDetailHeader";
import { MemberDetailBody } from "./parts/MemberDetailBody";
import type { ViewerIdentity } from "./parts/member-overview";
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
  /** The caller, resolved by the page that opens the panel. */
  viewer?: ViewerIdentity | null;
}

// Side-panel variant of the member detail page. Renders the same dashboard
// (overview / profile / activity / events) so row-click on the members list
// shows the member's position, unfinished transfers, and charts inline
// without navigating away. Data loading lives in useMemberDetailData, shared
// with the page so both surfaces show the same numbers.
export function MemberDetailSidePanel({
  tenantId,
  memberId,
  open,
  onClose,
  onEdit,
  onDelete,
  viewer,
}: Props) {
  const { t } = useLocale();
  const { data, loading } = useMemberDetailData(tenantId, memberId, open);

  return (
    <SidePanel
      open={open}
      onClose={onClose}
      showBackdrop
      ariaLabel="Member detail"
    >
      <MemberDetailHeader
        memberName={data.member?.name}
        loading={loading}
      />
      <div className="flex-1 overflow-y-auto px-6 pb-6">
        <MemberDetailBody
          tenantId={tenantId}
          member={data.member}
          loading={loading}
          activity={data.activity}
          transfers={data.transfers}
          events={data.events}
          owed={data.owed}
          owedBy={data.owedBy}
          viewer={viewer}
        />
      </div>

      <MemberDetailActionBar
        t={t}
        tenantId={tenantId}
        member={data.member}
        onEdit={onEdit}
        onDelete={onDelete}
      />
    </SidePanel>
  );
}
