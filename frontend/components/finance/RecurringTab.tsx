"use client";

import { useRef, useState } from "react";
import { toast } from "sonner";
import type { UsePaginatedDataReturn } from "@/components/finance/hooks/use-paginated-data";
import type { RecurringCounts } from "@/components/finance/hooks/use-recurring-tab-data";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { recurringApi } from "@/lib/api";
import { RecurringCreateDialog } from "./parts/RecurringCreateDialog";
import { RecurringDeleteDialog } from "./parts/RecurringDeleteDialog";
import { RecurringEditDialog } from "./parts/RecurringEditDialog";
import { RecurringTabHeader } from "./parts/RecurringTabHeader";
import { RecurringTabList } from "./parts/RecurringTabList";
import { RecurringTabPagination } from "./parts/RecurringTabPagination";
import { RecurringTabSummary } from "./parts/RecurringTabSummary";
import type {
  RecurringCashOutCreate,
  RecurringCashOutResponse,
  RecurringCashOutUpdate,
} from "@/components/finance/types/recurring";

interface RecurringTabProps {
  tenantId: string;
  recurring: UsePaginatedDataReturn<RecurringCashOutResponse>;
  counts: RecurringCounts;
  refreshCounts: () => void;
}

export function RecurringTab({
  tenantId,
  recurring,
  counts,
  refreshCounts,
}: RecurringTabProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editing, setEditing] = useState<RecurringCashOutResponse | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  // Double-clicking pause/delete used to fire two requests; the last response
  // decided the visible state, which may not be the stored one.
  const [busyId, setBusyId] = useState<string | null>(null);
  const busyRef = useRef<string | null>(null);

  const pausedCount = Math.max(0, counts.total - counts.active);

  const handleCreate = async (data: RecurringCashOutCreate | RecurringCashOutUpdate) => {
    try {
      await recurringApi.create(tenantId, data as RecurringCashOutCreate);
      toast.success(t("recurring.toast.createSuccess"));
      setIsCreateOpen(false);
      recurring.refresh();
      refreshCounts();
    } catch (error) {
      toast.error(t("recurring.toast.createFailed"));
      console.error(error);
    }
  };

  const handleUpdate = async (data: RecurringCashOutCreate | RecurringCashOutUpdate) => {
    if (!editing) return;
    try {
      await recurringApi.update(tenantId, editing.id, data);
      toast.success(t("recurring.edit.updateSuccess"));
      setEditing(null);
      recurring.refresh();
      refreshCounts();
    } catch (error) {
      toast.error(t("recurring.toast.createFailed"));
      console.error(error);
    }
  };

  const handleToggle = async (id: string) => {
    if (busyRef.current) return;
    busyRef.current = id;
    setBusyId(id);
    try {
      const updated = await recurringApi.toggle(tenantId, id);
      toast.success(
        updated.is_active
          ? t("recurring.toast.resumed")
          : t("recurring.toast.paused"),
      );
      recurring.refresh();
      refreshCounts();
    } catch (error) {
      toast.error(t("recurring.toast.toggleFailed"));
      console.error(error);
    } finally {
      busyRef.current = null;
      setBusyId(null);
    }
  };

  const confirmDelete = async () => {
    if (!deletingId || busyRef.current) return;
    const id = deletingId;
    busyRef.current = id;
    setBusyId(id);
    try {
      await recurringApi.delete(tenantId, id);
      toast.success(t("recurring.toast.deleteSuccess"));
      recurring.refresh();
      refreshCounts();
    } catch (error) {
      toast.error(t("recurring.toast.deleteFailed"));
      console.error(error);
    } finally {
      busyRef.current = null;
      setBusyId(null);
      setDeletingId(null);
    }
  };

  return (
    <div className="space-y-4">
      <RecurringTabHeader t={t} onAdd={() => setIsCreateOpen(true)} />

      <RecurringTabSummary
        t={t}
        total={counts.total}
        active={counts.active}
        paused={pausedCount}
      />

      <RecurringTabList
        t={t}
        loading={recurring.loading}
        busyId={busyId}
        items={recurring.items}
        intlLocale={intlLocale}
        onAdd={() => setIsCreateOpen(true)}
        onEdit={setEditing}
        onToggle={handleToggle}
        onDelete={setDeletingId}
      />
      {recurring.items.length > 0 && (
        <RecurringTabPagination
          currentPage={recurring.page}
          totalPages={recurring.totalPages}
          onPageChange={recurring.setPage}
          pageSize={recurring.pageSize}
          onPageSizeChange={recurring.setPageSize}
        />
      )}

      <RecurringCreateDialog
        t={t}
        open={isCreateOpen}
        onOpenChange={setIsCreateOpen}
        tenantId={tenantId}
        onSubmit={handleCreate}
        onCancel={() => setIsCreateOpen(false)}
      />

      <RecurringEditDialog
        t={t}
        open={editing != null}
        onClose={() => setEditing(null)}
        tenantId={tenantId}
        editing={editing}
        onSubmit={handleUpdate}
      />

      <RecurringDeleteDialog
        t={t}
        open={deletingId !== null}
        onClose={() => setDeletingId(null)}
        onConfirm={confirmDelete}
        busy={busyId !== null}
      />
    </div>
  );
}
