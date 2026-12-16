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
  /** Changes when the visible page/query changes so a new result set fades in. */
  contentKey?: string;
  /** Open the create panel in place instead of navigating to /members/new. */
  onCreate?: () => void;
  onMemberClick: (memberId: string, memberName: string) => void;
  onEdit: (memberId: string) => void;
  onSettle: (memberId: string) => void;
  onDelete: (memberId: string) => void;
  /** Admin-only merge entry point. */
  isAdmin?: boolean;
  onMerge?: (memberId: string) => void;
  /** Phase 07 archive entrypoint — opens the side-panel via parent. The empty
   *  state surfaces this shortcut so users can recover soft-deleted members
   *  when the main list is empty. */
  onViewArchived?: () => void;
}

/**
 * Member list view: desktop table + mobile cards. Row click opens the debt
 * panel; every per-row action (PIN, settle, edit, merge, delete) sits behind
 * one kebab menu so the row stays compact. Empty state is shown when the
 * filtered list is empty (motion-craft §8: visible by default; we don't fade
 * to opacity 0).
 *
 * The menu is rendered by ``MemberActionMenu`` so the action list lives in
 * exactly one place — this view only owns the chrome and the per-row click
 * logic. The PIN dialogs it triggers are owned by the page
 * (``MemberPinDialogProvider``), which also holds the detail panel that
 * triggers the same dialogs.
 */
export function MembersListView({
  members,
  loading,
  tenantId,
  totalCount,
  emptyVariant = "no-matches",
  hasActiveFilter,
  onClearFilter,
  contentKey,
  onCreate,
  onMemberClick,
  onEdit,
  onSettle,
  onDelete,
  isAdmin,
  onMerge,
  onViewArchived,
}: Props) {
  const { t } = useLocale();

  if (loading && members.length === 0) {
    return <MemberRowSkeleton />;
  }

  if (members.length === 0) {
    return (
      <div key={contentKey} className="animate-page-in">
        <MemberEmptyState
          variant={emptyVariant}
          tenantId={tenantId}
          hasActiveFilter={hasActiveFilter}
          onClearFilter={onClearFilter}
          onCreate={onCreate}
          onViewArchived={onViewArchived}
        />
      </div>
    );
  }

  return (
    <Card className="animate-table rounded-xl border border-border overflow-hidden bg-card">
      <CardContent className="p-0">
        {/* Desktop Table View */}
        <div className="hidden md:block max-h-[60vh] overflow-y-auto custom-scrollbar">
          <div key={contentKey} className="overflow-x-auto animate-page-in">
            <Table>
              <TableHeader className="bg-muted sticky top-0 z-10">
                <TableRow className="border-none">
                  <TableHead className="px-4 py-3 text-xs font-medium text-muted-foreground">
                    {t("members.table.name")}
                  </TableHead>
                  <TableHead className="hidden px-4 py-3 text-xs font-medium text-muted-foreground 2xl:table-cell">
                    {t("members.table.phone")}
                  </TableHead>
                  <TableHead className="px-4 py-3 text-xs font-medium text-muted-foreground">
                    {t("members.table.role")}
                  </TableHead>
                  <TableHead className="px-4 py-3 text-xs font-medium text-muted-foreground text-right">
                    {t("members.table.balance")}
                  </TableHead>
                  <TableHead className="px-4 py-3 text-xs font-medium text-muted-foreground text-right">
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
                    <TableCell className="px-4 py-3 font-medium">
                      <div className="flex items-center gap-2">
                        <span>{member.name}</span>
                        {member.user_id == null ? <GuestBadge /> : null}
                        {member.has_pin && member.user_id != null ? (
                          <PinLoginIndicator />
                        ) : null}
                      </div>
                      {member.email ? (
                        <p className="mt-0.5 break-all text-xs font-normal text-muted-foreground">
                          {member.email}
                        </p>
                      ) : null}
                    </TableCell>
                    <TableCell className="hidden px-4 py-3 text-muted-foreground 2xl:table-cell">
                      {member.phone || member.email || (
                        <span className="text-xs font-medium text-signal-warning">
                          {t("members.noPhone")}
                        </span>
                      )}
                    </TableCell>
                    <TableCell className="px-4 py-3">
                      <Badge
                        variant="outline"
                        className="rounded-md px-2 py-0.5 border-border bg-muted/50 text-foreground"
                      >
                        {t(`members.role.${member.role}`)}
                      </Badge>
                    </TableCell>
                    <TableCell className="px-4 py-3 text-right">
                      <BalanceBadge
                        balance={member.balance}
                        remainingDebt={member.remaining_debt}
                        credit={member.credit}
                      />
                    </TableCell>
                    <TableCell className="px-4 py-3 text-right">
                      <div className="flex justify-end">
                        <MemberActionMenu
                          member={member}
                          onEdit={onEdit}
                          onSettle={onSettle}
                          onDelete={onDelete}
                          isAdmin={isAdmin}
                          onMerge={onMerge}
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
        <div
          key={contentKey}
          className="md:hidden divide-y divide-border max-h-[60vh] overflow-y-auto custom-scrollbar p-3 space-y-3"
        >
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
                    {member.has_pin && member.user_id != null ? (
                      <PinLoginIndicator />
                    ) : null}
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {member.phone ? <p>{member.phone}</p> : null}
                    {member.email ? (
                      <p className="break-all">{member.email}</p>
                    ) : null}
                    {!member.phone && !member.email ? (
                      <span className="font-medium text-signal-warning">
                        {t("members.noPhone")}
                      </span>
                    ) : null}
                  </div>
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
                  className="rounded-md px-2 py-0.5 border-border bg-muted/50 text-foreground text-xs"
                >
                  {t(`members.role.${member.role}`)}
                </Badge>

                <MemberActionMenu
                  member={member}
                  onEdit={onEdit}
                  onSettle={onSettle}
                  onDelete={onDelete}
                  isAdmin={isAdmin}
                  onMerge={onMerge}
                />
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
