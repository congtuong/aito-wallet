"use client";

import { useCallback, useState } from "react";
import { toast } from "sonner";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Loader2, Plus, Trash2, Power, Pencil } from "lucide-react";
import { RecurringCashOutForm } from "@/components/RecurringCashOutForm";
import { PaginationControls } from "@/components/ui/pagination-controls";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import { useLocale } from "@/lib/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { recurringApi, formatVnd } from "@/lib/api";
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

  const recurring = usePaginatedData<RecurringCashOutResponse>({
    fetcher: useCallback(
      (page, pageSize) => recurringApi.list(tenantId, page, pageSize),
      [tenantId],
    ),
    deps: [tenantId],
  });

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

  const handleDelete = async (id: string) => {
    if (!confirm(t("recurring.confirm.delete"))) return;
    try {
      await recurringApi.delete(tenantId, id);
      toast.success(t("recurring.toast.deleteSuccess"));
      recurring.refresh();
    } catch (error) {
      toast.error(t("recurring.toast.deleteFailed"));
      console.error(error);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex justify-end">
        <Button
          onClick={() => setIsCreateOpen(true)}
          className="h-9 rounded-lg"
        >
          <Plus className="mr-2 h-4 w-4" />
          {t("recurring.add")}
        </Button>
      </div>

      <Card className="rounded-xl border border-border">
        <CardHeader>
          <CardTitle className="text-base font-medium">
            {t("recurring.table.title")}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {recurring.loading && recurring.items.length === 0 ? (
            <div className="flex h-32 items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : (
            <div
              key={recurring.page}
              className="max-h-[60vh] overflow-y-auto custom-scrollbar animate-page-in"
            >
              <Table>
                <TableHeader className="bg-muted sticky top-0 z-10">
                  <TableRow>
                    <TableHead className="text-xs font-medium">
                      {t("recurring.table.header.title")}
                    </TableHead>
                    <TableHead className="text-xs font-medium">
                      {t("recurring.table.header.category")}
                    </TableHead>
                    <TableHead className="text-xs font-medium text-right">
                      {t("recurring.table.header.amount")}
                    </TableHead>
                    <TableHead className="text-xs font-medium">
                      {t("recurring.table.header.schedule")}
                    </TableHead>
                    <TableHead className="text-xs font-medium">
                      {t("recurring.table.header.nextRun")}
                    </TableHead>
                    <TableHead className="text-xs font-medium">
                      {t("recurring.table.header.status")}
                    </TableHead>
                    <TableHead className="text-xs font-medium text-right">
                      {t("recurring.table.header.actions")}
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {recurring.items.length === 0 ? (
                    <TableRow>
                      <TableCell
                        colSpan={7}
                        className="h-32 text-center text-sm text-muted-foreground"
                      >
                        {t("recurring.empty")}
                      </TableCell>
                    </TableRow>
                  ) : (
                    recurring.items.map((item) => (
                      <TableRow key={item.id}>
                        <TableCell className="font-medium">
                          {item.title}
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant="outline"
                            className="capitalize rounded-md"
                          >
                            {item.category}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right font-medium">
                          {formatVnd(item.total_amount)}
                        </TableCell>
                        <TableCell className="text-sm text-muted-foreground">
                          {getCronLabel(item.cron_pattern, t)}
                        </TableCell>
                        <TableCell className="text-sm text-muted-foreground">
                          {item.next_run
                            ? new Date(item.next_run).toLocaleDateString(
                                intlLocale,
                              )
                            : "-"}
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={item.is_active ? "default" : "secondary"}
                            className="rounded-md"
                          >
                            {item.is_active
                              ? t("recurring.status.active")
                              : t("recurring.status.paused")}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right">
                          <div className="flex justify-end gap-1">
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-8 w-8 rounded-md"
                              onClick={() => setEditing(item)}
                            >
                              <Pencil className="h-4 w-4" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-8 w-8 rounded-md"
                              onClick={() => handleToggle(item.id)}
                              title={
                                item.is_active
                                  ? t("recurring.action.pause")
                                  : t("recurring.action.resume")
                              }
                            >
                              <Power
                                className={`h-4 w-4 ${item.is_active ? "text-orange-500" : "text-green-500"}`}
                              />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-8 w-8 rounded-md hover:text-destructive"
                              onClick={() => handleDelete(item.id)}
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </div>
          )}
        </CardContent>
        <div className="p-4 border-t border-border">
          <PaginationControls
            currentPage={recurring.page}
            totalPages={recurring.totalPages}
            onPageChange={recurring.setPage}
            pageSize={recurring.pageSize}
            onPageSizeChange={recurring.setPageSize}
          />
        </div>
      </Card>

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
    </div>
  );
}
