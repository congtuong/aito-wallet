"use client";

import {
  Users as UsersIcon,
  Loader2,
  QrCode,
  Lock as LockIcon,
  Pencil,
  Trash2,
  Archive as ArchiveIcon,
  GitMerge,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { BalanceBadge } from "@/components/BalanceBadge";
import { EmptyState } from "@/components/ui/empty-state";
import { GhostBadge } from "./GhostBadge";
import { LinkedUserPill } from "./LinkedUserPill";
import { useLocale } from "@/lib/locale-context";
import type { MemberResponse } from "@/lib/types";

interface Props {
  members: MemberResponse[];
  loading: boolean;
  onMemberClick: (memberId: string, memberName: string) => void;
  onEdit: (memberId: string) => void;
  onSettle: (memberId: string) => void;
  onResetPin: (memberId: string, memberName: string) => void;
  onDelete: (memberId: string) => void;
  /** Phase 07 archive entrypoint — opens the side-panel via parent. The empty
   *  state surfaces this shortcut so users can recover soft-deleted members
   *  when the main list is empty. */
  onViewArchived?: () => void;
  /** Phase 06: ids selected for the upcoming merge. The view owns nothing
   *  here — parent passes the set so it can decide when to enable the action
   *  button (currently only when exactly 2 are selected). */
  selectedIds?: string[];
  /** Phase 06: toggle one row's selection. */
  onToggleSelect?: (memberId: string) => void;
  /** Phase 06: open the merge dialog using the current selection. */
  onMergeSelected?: () => void;
}

// Member list view: desktop table + mobile cards. Row click opens debt panel;
// action buttons open settle/edit/pin/delete flows. Empty state when filtered
// list is empty (motion-craft §8: visible by default; we don't fade to opacity 0).
//
// Each row is delegated to MemberRow so the ghost badge / linked-user pill
// rendering stays in one place (Phase 05).
export function MembersListView({
  members,
  loading,
  onMemberClick,
  onEdit,
  onSettle,
  onResetPin,
  onDelete,
  onViewArchived,
  selectedIds,
  onToggleSelect,
  onMergeSelected,
}: Props) {
  const { t } = useLocale();
  const selectionEnabled = Boolean(onToggleSelect && onMergeSelected);
  const selectedSet = new Set(selectedIds ?? []);
  const selectionCount = selectedSet.size;

  if (loading && members.length === 0) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  if (members.length === 0) {
    return (
      <div className="space-y-3">
        <EmptyState
          title={t("members.empty.search")}
          icon={<UsersIcon className="h-10 w-10" />}
        />
        {onViewArchived && (
          <div className="flex justify-center">
            <Button
              variant="outline"
              size="sm"
              className="h-8 rounded-md"
              onClick={onViewArchived}
              data-testid="view-archived-button"
            >
              <ArchiveIcon className="mr-1.5 h-3.5 w-3.5" />
              View archived
            </Button>
          </div>
        )}
      </div>
    );
  }

  return (
    <Card className="animate-table rounded-xl border border-border overflow-hidden bg-card">
      <CardContent className="p-0">
        {selectionEnabled && (
          <div className="flex items-center justify-end gap-2 px-4 py-2 border-b border-border bg-muted/30">
            <span className="text-xs text-muted-foreground">
              {selectionCount} {t("members.merge.selected") || "selected"}
            </span>
            <Button
              variant="outline"
              size="sm"
              className="h-8 rounded-md"
              disabled={selectionCount !== 2}
              onClick={onMergeSelected}
              data-testid="merge-selected-button"
            >
              <GitMerge className="mr-1.5 h-3.5 w-3.5" />
              {t("members.merge.mergeSelected") || "Merge Selected"}
            </Button>
          </div>
        )}

        {/* Desktop Table View */}
        <div className="hidden md:block max-h-[60vh] overflow-y-auto custom-scrollbar">
          <div className="overflow-x-auto animate-page-in">
            <Table>
              <TableHeader className="bg-muted sticky top-0 z-10">
                <TableRow className="border-none">
                  {selectionEnabled && (
                    <TableHead className="w-10 px-3 py-3" />
                  )}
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
                    {selectionEnabled && (
                      <TableCell
                        className="w-10 px-3"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <input
                          type="checkbox"
                          aria-label={`select-${member.name}`}
                          data-testid={`member-checkbox-${member.id}`}
                          checked={selectedSet.has(member.id)}
                          onChange={() => onToggleSelect?.(member.id)}
                          className="h-4 w-4 accent-primary cursor-pointer"
                        />
                      </TableCell>
                    )}
                    <TableCell className="px-6 py-3 font-medium">
                      <div className="flex items-center gap-2">
                        <span>{member.name}</span>
                        {(member.user_id === null || member.user_id === undefined) && (
                          <GhostBadge />
                        )}
                        {member.linked_user && (
                          <LinkedUserPill user={member.linked_user} />
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="px-6 py-3 text-muted-foreground">
                      {member.phone || "-"}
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
                      <div className="flex justify-end gap-1">
                        {member.remaining_debt > 0 && (
                          <Button
                            variant="ghost"
                            size="icon"
                            className="rounded-md hover:bg-muted h-8 w-8"
                            title={t("members.settleDebts")}
                            onClick={() => onSettle(member.id)}
                          >
                            <QrCode className="h-4 w-4" />
                          </Button>
                        )}
                        <Button
                          variant="ghost"
                          size="icon"
                          className="rounded-md hover:bg-muted h-8 w-8"
                          title={t("members.pin.resetTitle")}
                          onClick={() => onResetPin(member.id, member.name)}
                        >
                          <LockIcon className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="rounded-md hover:bg-muted h-8 w-8"
                          onClick={() => onEdit(member.id)}
                        >
                          <Pencil className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="rounded-md hover:bg-muted h-8 w-8 hover:text-destructive"
                          onClick={() => onDelete(member.id)}
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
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
                <div className="min-w-0 flex items-center gap-2">
                  {selectionEnabled && (
                    <input
                      type="checkbox"
                      aria-label={`select-${member.name}`}
                      data-testid={`member-checkbox-${member.id}`}
                      checked={selectedSet.has(member.id)}
                      onChange={() => onToggleSelect?.(member.id)}
                      onClick={(e) => e.stopPropagation()}
                      className="h-4 w-4 accent-primary cursor-pointer"
                    />
                  )}
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <h3 className="font-medium truncate">{member.name}</h3>
                      {member.user_id === null && <GhostBadge />}
                      {member.linked_user && (
                        <LinkedUserPill user={member.linked_user} />
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {member.phone || t("members.noPhone")}
                    </p>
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
                  className="capitalize rounded-md px-2 py-0.5 border-border bg-muted/50 text-foreground text-xs"
                >
                  {member.role}
                </Badge>

                <div className="flex gap-1">
                  {member.remaining_debt > 0 && (
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8 rounded-md hover:bg-muted"
                      onClick={() => onSettle(member.id)}
                    >
                      <QrCode className="h-4 w-4" />
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 rounded-md hover:bg-muted"
                    onClick={() => onResetPin(member.id, member.name)}
                  >
                    <LockIcon className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 rounded-md hover:bg-muted"
                    onClick={() => onEdit(member.id)}
                  >
                    <Pencil className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 rounded-md hover:bg-muted hover:text-destructive"
                    onClick={() => onDelete(member.id)}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}