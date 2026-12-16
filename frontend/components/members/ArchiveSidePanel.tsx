"use client";

import { useEffect, useState, useCallback } from "react";
import { toast } from "sonner";
import { SidePanel } from "@/components/members/ui/side-panel";
import { memberApi } from "@/lib/api";
import { useDelayedUnmount } from "@/components/events/hooks/use-delayed-unmount";
import { useLocale } from "@/components/members/context/locale-context";
import type { MemberResponse } from "@/components/members/types/member";
import { ArchivePanelHeader } from "./parts/ArchivePanelHeader";
import { ArchiveSearchInput } from "./parts/ArchiveSearchInput";
import { ArchiveMemberTable } from "./parts/ArchiveMemberTable";
import {
  ArchiveLoadingState,
  ArchiveEmptyState,
} from "./parts/ArchiveListStates";
import { ArchiveRestoreDialog } from "./parts/ArchiveRestoreDialog";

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
        ariaLabel={t("members.archive.title") || "Archived members"}
      >
        <ArchivePanelHeader t={t} />

        <div className="flex-1 overflow-hidden flex flex-col p-6 space-y-4">
          <ArchiveSearchInput
            t={t}
            value={searchQuery}
            onChange={setSearchQuery}
          />

          <div className="flex-1 overflow-y-auto custom-scrollbar">
            {loading ? (
              <ArchiveLoadingState t={t} />
            ) : (
              <div className="animate-page-in">
                {filtered.length === 0 ? (
                  <ArchiveEmptyState t={t} hasAnyArchived={items.length > 0} />
                ) : (
                  <ArchiveMemberTable
                    t={t}
                    members={filtered}
                    onRestore={setRestoreTarget}
                  />
                )}
              </div>
            )}
          </div>
        </div>
      </SidePanel>

      <ArchiveRestoreDialog
        tenantId={tenantId}
        restoreTarget={restoreTarget}
        onRestored={handleRestored}
        onDismiss={() => setRestoreTarget(null)}
      />
    </>
  );
}
