"use client";

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/members/ui/table";
import { Badge } from "@/components/members/ui/badge";
import { BalanceBadge } from "@/components/BalanceBadge";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { GuestBadge, PinLoginIndicator } from "@/components/members/GuestBadge";
import { MemberActionMenu } from "@/components/members/MemberActionMenu";
import {
  MemberEmptyState,
  type MemberEmptyVariant,
} from "@/components/members/MemberEmptyState";
import { MemberRowSkeleton } from "@/components/members/MemberRowSkeleton";
import { useLocale } from "@/components/members/context/locale-context";
import { MemberPinDialogProvider } from "@/components/members/context/pin-dialog-context";
import type { MemberResponse } from "@/components/members/types/member";

interface Props {
  members: MemberResponse[];
  loading: boolean;
  tenantId: string;
  /** Total member count for the current tenant (pre-filter). Lets the view
   *  distinguish "no members at all" from "filtered list is empty" without
   *  the page doing the bookkeeping.
   */
  totalCount?: number;
  /**
   * Empty-state variant chosen by the parent based on filter + total.
   * Defaults to `no-matches` for backward compatibility.
   */
  emptyVariant?: MemberEmptyVariant;
  /** True when the parent has a search/filter active — surfaces a clear CTA. */
  hasActiveFilter?: boolean;
  onClearFilter?: () => void;
  onMemberClick: (memberId: string, memberName: string) => void;
  onEdit: (memberId: string) => void;
  onSettle: (memberId: string) => void;
  onDelete: (memberId: string) => void;
  /** Phase 07 archive entrypoint — opens the side-panel via parent. The empty
   *  state surfaces this shortcut so users can recover soft-deleted members
   *  when the main list is empty. */
  onViewArchived?: () => void;
  /** Called after a member's PIN was set or reset, so the list can show
   *  the new state without a manual refresh. */
  onMemberPinChanged?: () => void;
}

/**
 * Member list view: desktop table + mobile cards. Row click opens the debt
 * panel; the action cluster at the end of each row handles reset-PIN,
 * settle, edit, and delete. Empty state is shown when the filtered list is
 * empty (motion-craft §8: visible by default; we don't fade to opacity 0).
 *
 * The action cluster is rendered by ``MemberActionMenu`` so the button
 * markup lives in exactly one place — this view only owns the chrome and the
 * per-row click logic.
 */
export function MembersListView(props: Props) {
  return (
    /*
      The PIN dialogs live here, above the rows. A row disappears the
      moment the search filters that member out, and a dialog inside the
      row vanished with it — the admin's half-typed PIN, gone. Owning
      the dialogs here means the list can change underneath them.
    */
    <MemberPinDialogProvider
      tenantId={props.tenantId}
      onChanged={props.onMemberPinChanged}
    >
      <MembersListViewContent {...props} />
    </MemberPinDialogProvider>
  );
}

function MembersListViewContent({
  members,
  loading,
  tenantId,
  totalCount,
  emptyVariant = "no-matches",
  hasActiveFilter,
  onClearFilter,
  onMemberClick,
  onEdit,
  onSettle,
  onDelete,
  onViewArchived,
}: Props) {
  const { t } = useLocale();

  if (loading && members.length === 0) {
    return <MemberRowSkeleton />;
  }

  if (members.length === 0) {
    return (
      <MemberEmptyState
        variant={emptyVariant}
        tenantId={tenantId}
        hasActiveFilter={hasActiveFilter}
        onClearFilter={onClearFilter}
        onViewArchived={onViewArchived}
      />
    );
  }

  return (
    <Card className="animate-table rounded-xl border border-border overflow-hidden bg-card">
      <CardContent className="p-0">
        {/* Desktop Table View */}
        <div className="hidden md:block max-h-[60vh] overflow-y-auto custom-scrollbar">
          <div className="overflow-x-auto animate-page-in">
            <Table>
              <TableHeader className="bg-muted sticky top-0 z-10">
                <TableRow className="border-none">
                  <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground">
                    {t("members.table.name")}
                  </TableHead>
                  <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground">
                    {t("members.table.phone")}
                  </TableHead>
                  <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground">
                    {t("members.table.role")}
                  </TableHead>
                  <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground text-right">
                    {t("members.table.balance")}
                  </TableHead>
                  <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground text-right">
                    {t("members.table.actions")}
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {members.map((member) => (
                  <TableRow
                    key={member.id}
                    className="hover:bg-muted/40 transition-colors border-border/40 cursor-pointer"
                    onClick={(e) => {
                      if ((e.target as HTMLElement).closest("button,input")) return;
                      onMemberClick(member.id, member.name);
                    }}
                  >
                    <TableCell className="px-6 py-3 font-medium">
                      <div className="flex items-center gap-2">
                        <span>{member.name}</span>
                        {member.user_id == null ? <GuestBadge /> : null}
                        {member.pin_hash != null && member.user_id != null ? (
                          <PinLoginIndicator />
                        ) : null}
                      </div>
                    </TableCell>
                    <TableCell className="px-6 py-3 text-muted-foreground">
                      {member.phone || (
                        <span className="text-xs font-medium text-signal-warning">
                          {t("members.noPhone")}
                        </span>
                      )}
                    </TableCell>
                    <TableCell className="px-6 py-3">
                      <Badge
                        variant="outline"
                        className="capitalize rounded-md px-2 py-0.5 border-border bg-muted/50 text-foreground"
                      >
                        {member.role}
                      </Badge>
                    </TableCell>
                    <TableCell className="px-6 py-3 text-right">
                      <BalanceBadge
                        balance={member.balance}
                        remainingDebt={member.remaining_debt}
                        credit={member.credit}
                      />
                    </TableCell>
                    <TableCell className="px-6 py-3 text-right">
                      <div className="flex justify-end">
                        <MemberActionMenu
                          member={member}
                          tenantId={tenantId}
                          onEdit={onEdit}
                          onSettle={onSettle}
                          onDelete={onDelete}
                          variant="table"
                        />
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </div>

        {/* Mobile Card View */}
        <div className="md:hidden divide-y divide-border max-h-[60vh] overflow-y-auto custom-scrollbar p-3 space-y-3">
          {members.map((member) => (
            <div
              key={member.id}
              className="bg-card rounded-lg p-3 space-y-3 animate-page-in border border-border cursor-pointer hover:border-primary/40 transition-colors"
              onClick={(e) => {
                if ((e.target as HTMLElement).closest("button,input")) return;
                onMemberClick(member.id, member.name);
              }}
            >
              <div className="flex justify-between items-start">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <h3 className="font-medium truncate">{member.name}</h3>
                    {member.user_id == null ? <GuestBadge /> : null}
                    {member.pin_hash != null && member.user_id != null ? (
                      <PinLoginIndicator />
                    ) : null}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {member.phone || (
                      <span className="font-medium text-signal-warning">
                        {t("members.noPhone")}
                      </span>
                    )}
                  </p>
                </div>
                <BalanceBadge
                  balance={member.balance}
                  remainingDebt={member.remaining_debt}
                  credit={member.credit}
                />
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-border">
                <Badge
                  variant="outline"
                  className="capitalize rounded-md px-2 py-0.5 border-border bg-muted/50 text-foreground text-xs"
                >
                  {member.role}
                </Badge>

                <MemberActionMenu
                  member={member}
                  tenantId={tenantId}
                  onEdit={onEdit}
                  onSettle={onSettle}
                  onDelete={onDelete}
                  variant="card"
                />
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
