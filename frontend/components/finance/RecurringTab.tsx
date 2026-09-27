"use client";

import { useCallback, useMemo, useState } from "react";
import { toast } from "sonner";
import {
  Card,
  CardContent,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { PaginationControls } from "@/components/ui/pagination-controls";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import { useLocale } from "@/lib/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { recurringApi, formatVnd } from "@/lib/api";
import { CalendarClock, Loader2, Power, Pencil, Plus, Repeat, Trash2 } from "lucide-react";
import { RecurringCashOutForm } from "@/components/RecurringCashOutForm";
import type {
  RecurringCashOutCreate,
  RecurringCashOutResponse,
  RecurringCashOutUpdate,
} from "@/lib/types";

function getCronLabel(pattern: string, t: (key: string) => string): string {
  const labels: Record<string, string> = {
    "weekly:mon": t("recurring.cron.weeklyMon"),
    "weekly:tue": t("recurring.cron.weeklyTue"),
    "weekly:wed": t("recurring.cron.weeklyWed"),
    "weekly:thu": t("recurring.cron.weeklyThu"),
    "weekly:fri": t("recurring.cron.weeklyFri"),
    "weekly:sat": t("recurring.cron.weeklySat"),
    "weekly:sun": t("recurring.cron.weeklySun"),
    "monthly:1": t("recurring.cron.monthly1"),
    "monthly:15": t("recurring.cron.monthly15"),
  };
  return labels[pattern] || pattern;
}

interface RecurringTabProps {
  tenantId: string;
}

export function RecurringTab({ tenantId }: RecurringTabProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editing, setEditing] = useState<RecurringCashOutResponse | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const recurring = usePaginatedData<RecurringCashOutResponse>({
    fetcher: useCallback(
      (page, pageSize) => recurringApi.list(tenantId, page, pageSize),
      [tenantId],
    ),
    deps: [tenantId],
  });

  const summary = useMemo(() => {
    const active = recurring.items.filter((r) => r.is_active).length;
    const paused = recurring.items.length - active;
    return { active, paused, total: recurring.items.length };
  }, [recurring.items]);

  const handleCreate = async (data: RecurringCashOutCreate | RecurringCashOutUpdate) => {
    try {
      await recurringApi.create(tenantId, data as RecurringCashOutCreate);
      toast.success(t("recurring.toast.createSuccess"));
      setIsCreateOpen(false);
      recurring.refresh();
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
    } catch (error) {
      toast.error(t("recurring.toast.createFailed"));
      console.error(error);
    }
  };

  const handleToggle = async (id: string) => {
    try {
      const updated = await recurringApi.toggle(tenantId, id);
      toast.success(
        updated.is_active
          ? t("recurring.toast.resumed")
          : t("recurring.toast.paused"),
      );
      recurring.refresh();
    } catch (error) {
      toast.error(t("recurring.toast.toggleFailed"));
      console.error(error);
    }
  };

  const confirmDelete = async () => {
    if (!deletingId) return;
    const id = deletingId;
    try {
      await recurringApi.delete(tenantId, id);
      toast.success(t("recurring.toast.deleteSuccess"));
      recurring.refresh();
    } catch (error) {
      toast.error(t("recurring.toast.deleteFailed"));
      console.error(error);
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold tracking-tight flex items-center gap-2">
            <CalendarClock className="h-4 w-4 text-primary" />
            {t("recurring.title")}
          </h3>
          <p className="text-xs text-muted-foreground mt-0.5">
            {t("recurring.subtitle")}
          </p>
        </div>
        <Button onClick={() => setIsCreateOpen(true)} className="h-9 rounded-lg">
          <Plus className="mr-2 h-4 w-4" />
          {t("recurring.add")}
        </Button>
      </div>

      {/* Summary line */}
      {summary.total > 0 && (
        <div className="flex items-center gap-3 text-xs text-muted-foreground">
          <Repeat className="h-3.5 w-3.5" />
          <span>
            {t("recurring.summary.total", { count: summary.total })}
          </span>
          <span className="h-3 w-px bg-border" />
          <span className="text-emerald-600 dark:text-emerald-400 font-medium">
            {t("recurring.summary.active", { count: summary.active })}
          </span>
          {summary.paused > 0 && (
            <>
              <span className="h-3 w-px bg-border" />
              <span className="text-amber-600 dark:text-amber-400 font-medium">
                {t("recurring.summary.paused", { count: summary.paused })}
              </span>
            </>
          )}
        </div>
      )}

      {/* List */}
      {recurring.loading && recurring.items.length === 0 ? (
        <div className="flex h-32 items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : recurring.items.length === 0 ? (
        <div className="flex flex-col items-center gap-3">
          <EmptyState
            icon={<CalendarClock className="h-7 w-7" />}
            title={t("recurring.empty.title")}
            body={t("recurring.empty.body")}
          />
          <Button
            onClick={() => setIsCreateOpen(true)}
            className="h-9 rounded-md"
          >
            <Plus className="mr-2 h-4 w-4" />
            {t("recurring.add")}
          </Button>
        </div>
      ) : (
        <>
          <div className="grid gap-3 max-h-[60vh] overflow-y-auto pr-1 custom-scrollbar animate-page-in">
            {recurring.items.map((item) => (
              <Card
                key={item.id}
                className="rounded-xl border-border bg-card overflow-hidden hover:border-primary/40 transition-colors"
              >
                <CardContent className="p-0">
                  <div className="flex items-center justify-between p-4 gap-4">
                    <div className="flex items-center gap-3 min-w-0">
                      <div
                        className={`h-9 w-9 rounded-lg flex items-center justify-center shrink-0 ${
                          item.is_active
                            ? "bg-emerald-500/10 text-emerald-600"
                            : "bg-muted text-muted-foreground"
                        }`}
                      >
                        <Repeat className="h-4 w-4" />
                      </div>
                      <div className="min-w-0">
                        <p className="font-medium truncate">{item.title}</p>
                        <div className="flex items-center gap-2 mt-0.5 flex-wrap">
                          <Badge
                            variant="outline"
                            className="capitalize rounded-md text-[10px] px-1.5 py-0 h-4"
                          >
                            {item.category}
                          </Badge>
                          <span className="text-xs text-muted-foreground">
                            {getCronLabel(item.cron_pattern, t)}
                          </span>
                        </div>
                      </div>
                    </div>
                    <div className="text-right shrink-0 space-y-0.5">
                      <p className="font-semibold tabular-nums">
                        {formatVnd(item.total_amount)}
                      </p>
                      <Badge
                        variant={item.is_active ? "default" : "secondary"}
                        className="rounded-md text-[10px] px-1.5 py-0 h-4"
                      >
                        {item.is_active
                          ? t("recurring.status.active")
                          : t("recurring.status.paused")}
                      </Badge>
                    </div>
                  </div>
                  <div className="flex items-center justify-between gap-3 border-t border-border px-4 py-2">
                    <p className="text-xs text-muted-foreground">
                      {item.next_run
                        ? t("recurring.nextRun", {
                            date: new Date(item.next_run).toLocaleDateString(
                              intlLocale,
                            ),
                          })
                        : t("recurring.noNextRun")}
                    </p>
                    <div className="flex items-center gap-1">
                      <Button
                        variant="ghost"
                        size="sm"
                        className="h-7 px-2 text-xs rounded-md"
                        onClick={() => setEditing(item)}
                      >
                        <Pencil className="h-3 w-3 mr-1" />
                        {t("recurring.action.edit")}
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        className="h-7 px-2 text-xs rounded-md"
                        onClick={() => handleToggle(item.id)}
                        title={
                          item.is_active
                            ? t("recurring.action.pause")
                            : t("recurring.action.resume")
                        }
                      >
                        <Power
                          className={`h-3 w-3 mr-1 ${
                            item.is_active
                              ? "text-orange-500"
                              : "text-emerald-600"
                          }`}
                        />
                        {item.is_active
                          ? t("recurring.action.pause")
                          : t("recurring.action.resume")}
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-7 w-7 rounded-md hover:text-destructive"
                        onClick={() => setDeletingId(item.id)}
                        title={t("recurring.action.delete")}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
          <PaginationControls
            currentPage={recurring.page}
            totalPages={recurring.totalPages}
            onPageChange={recurring.setPage}
            pageSize={recurring.pageSize}
            onPageSizeChange={recurring.setPageSize}
          />
        </>
      )}

      {/* Dialogs */}
      <Dialog open={isCreateOpen} onOpenChange={setIsCreateOpen}>
        <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto rounded-xl">
          <DialogHeader>
            <DialogTitle>{t("recurring.dialog.createTitle")}</DialogTitle>
            <DialogDescription>
              {t("recurring.dialog.createSubtitle")}
            </DialogDescription>
          </DialogHeader>
          <RecurringCashOutForm
            tenantId={tenantId}
            onSubmit={handleCreate}
            onCancel={() => setIsCreateOpen(false)}
          />
        </DialogContent>
      </Dialog>

      <Dialog open={editing != null} onOpenChange={(o) => !o && setEditing(null)}>
        <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto rounded-xl">
          <DialogHeader>
            <DialogTitle>{t("recurring.edit.title")}</DialogTitle>
            <DialogDescription>
              {t("recurring.edit.subtitle")}
            </DialogDescription>
          </DialogHeader>
          {editing && (
            <RecurringCashOutForm
              tenantId={tenantId}
              initialData={editing}
              onSubmit={handleUpdate}
              onCancel={() => setEditing(null)}
            />
          )}
        </DialogContent>
      </Dialog>

      <Dialog
        open={deletingId !== null}
        onOpenChange={(o) => !o && setDeletingId(null)}
      >
        <DialogContent className="max-w-sm rounded-xl">
          <DialogHeader>
            <DialogTitle>{t("recurring.confirm.deleteTitle")}</DialogTitle>
            <DialogDescription>
              {t("recurring.confirm.delete")}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="gap-2">
            <Button
              variant="outline"
              className="rounded-md"
              onClick={() => setDeletingId(null)}
            >
              {t("common.cancel")}
            </Button>
            <Button
              variant="destructive"
              className="rounded-md"
              onClick={confirmDelete}
            >
              {t("recurring.action.delete")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
