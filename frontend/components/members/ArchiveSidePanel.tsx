"use client";

import { useEffect, useState, useCallback } from "react";
import {
  Archive as ArchiveIcon,
  Loader2,
  RotateCcw,
  Search as SearchIcon,
} from "lucide-react";
import { toast } from "sonner";
import {
  SidePanel,
  SidePanelHeader,
  SidePanelTitle,
  SidePanelDescription,
} from "@/components/ui/side-panel";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { EmptyState } from "@/components/ui/empty-state";
import { memberApi } from "@/lib/api";
import { useDelayedUnmount } from "@/lib/hooks/use-delayed-unmount";
import { useLocale } from "@/lib/locale-context";
import type { MemberResponse } from "@/lib/types";
import { RestoreMemberDialog } from "./RestoreMemberDialog";

interface ArchiveSidePanelProps {
  tenantId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onRestored?: () => void;
}

const PAGE_SIZE = 50;

// Slide-over listing soft-archived members. Client-side name search only —
// pagination goes through the backend. Restore opens a confirm dialog; on
// success, the row drops optimistically from the list and the parent is told
// to refresh the main members view.
export function ArchiveSidePanel({
  tenantId,
  open,
  onOpenChange,
  onRestored,
}: ArchiveSidePanelProps) {
  const { t } = useLocale();
  const [items, setItems] = useState<MemberResponse[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [restoreTarget, setRestoreTarget] = useState<MemberResponse | null>(
    null,
  );

  const fetch = useCallback(async () => {
    setLoading(true);
    try {
      const res = await memberApi.listArchived(tenantId, {
        page: 1,
        page_size: PAGE_SIZE,
      });
      setItems(res.items);
    } catch (err: unknown) {
      const message =
        (err as { message?: string })?.message || "Failed to load archived";
      toast.error(message);
    } finally {
      setLoading(false);
    }
  }, [tenantId]);

  useEffect(() => {
    if (!open) {
      setItems([]);
      setSearchQuery("");
      return;
    }
    fetch();
  }, [open, fetch]);

  const keepMounted = useDelayedUnmount(open);
  if (!keepMounted) return null;

  const filtered = searchQuery.trim()
    ? items.filter((m) =>
        m.name.toLowerCase().includes(searchQuery.toLowerCase()),
      )
    : items;

  const handleRestored = (memberId: string) => {
    setItems((prev) => prev.filter((m) => m.id !== memberId));
    onRestored?.();
  };

  return (
    <>
      <SidePanel
        open={open}
        onClose={() => onOpenChange(false)}
        size="lg"
        ariaLabel={t("members.archive.title") || "Archived members"}
      >
        <SidePanelHeader className="p-6">
          <SidePanelTitle className="text-xl font-semibold flex items-center gap-2">
            <ArchiveIcon className="h-5 w-5 text-primary" />
            {t("members.archive.title") || "Archived members"}
          </SidePanelTitle>
          <SidePanelDescription>
            {t("members.archive.subtitle") ||
              "Soft-deleted members. Restoring brings their history back."}
          </SidePanelDescription>
        </SidePanelHeader>

        <div className="flex-1 overflow-hidden flex flex-col p-6 space-y-4">
          <div className="relative">
            <SearchIcon className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder={t("members.archive.search") || "Search by name"}
              className="pl-9 h-9 rounded-md"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>

          <div className="flex-1 overflow-y-auto custom-scrollbar">
            {loading ? (
              <div className="flex flex-col items-center justify-center py-12 gap-3">
                <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
                <p className="text-sm text-muted-foreground">
                  {t("common.loading") || "Loading..."}
                </p>
              </div>
            ) : filtered.length === 0 ? (
              <EmptyState
                title={
                  items.length === 0
                    ? t("members.archive.empty") || "No archived members."
                    : t("members.archive.noMatch") || "No matches."
                }
                icon={<ArchiveIcon className="h-10 w-10" />}
              />
            ) : (
              <Table>
                <TableHeader className="bg-muted sticky top-0 z-10">
                  <TableRow className="border-none">
                    <TableHead className="px-4 py-2 text-xs font-medium text-muted-foreground">
                      {t("members.archive.name") || "Name"}
                    </TableHead>
                    <TableHead className="px-4 py-2 text-xs font-medium text-muted-foreground">
                      {t("members.archive.archivedAt") || "Archived at"}
                    </TableHead>
                    <TableHead className="px-4 py-2 text-xs font-medium text-muted-foreground">
                      {t("members.archive.reason") || "Reason"}
                    </TableHead>
                    <TableHead className="px-4 py-2 text-xs font-medium text-muted-foreground text-right">
                      {t("members.table.actions") || "Actions"}
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filtered.map((m) => (
                    <TableRow key={m.id} className="border-border/40">
                      <TableCell className="px-4 py-2 font-medium">
                        {m.name}
                      </TableCell>
                      <TableCell className="px-4 py-2 text-xs text-muted-foreground">
                        {m.archived_at
                          ? new Date(m.archived_at).toLocaleDateString()
                          : "-"}
                      </TableCell>
                      <TableCell className="px-4 py-2 text-xs text-muted-foreground">
                        {m.archived_reason || "-"}
                      </TableCell>
                      <TableCell className="px-4 py-2 text-right">
                        <Button
                          variant="outline"
                          size="sm"
                          className="h-7 rounded-md"
                          onClick={() => setRestoreTarget(m)}
                        >
                          <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
                          {t("members.archive.restore") || "Restore"}
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </div>
        </div>
      </SidePanel>

      {restoreTarget && (
        <RestoreMemberDialog
          tenantId={tenantId}
          memberId={restoreTarget.id}
          memberName={restoreTarget.name}
          open={restoreTarget !== null}
          onOpenChange={(o) => !o && setRestoreTarget(null)}
          onRestored={() => handleRestored(restoreTarget.id)}
        />
      )}
    </>
  );
}