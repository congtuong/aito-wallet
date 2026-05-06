"use client";

import { useCallback, use, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { recurringApi, formatVnd } from "@/lib/api";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import type {
  RecurringCashOutCreate,
  RecurringCashOutResponse,
} from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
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
import { useLocale } from "@/lib/locale-context";
import { toIntlLocale } from "@/lib/i18n";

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

export default function RecurringPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const router = useRouter();
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  const [isDialogOpen, setIsDialogOpen] = useState(false);

  const recurring = usePaginatedData<RecurringCashOutResponse>({
    fetcher: useCallback(
      (page, pageSize) => recurringApi.list(tenantId, page, pageSize),
      [tenantId],
    ),
    deps: [tenantId],
  });

  const handleSubmit = async (data: RecurringCashOutCreate) => {
    try {
      await recurringApi.create(tenantId, data.paid_by, data);
      toast.success(t("recurring.toast.createSuccess"));
      setIsDialogOpen(false);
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

  if (recurring.loading && recurring.items.length === 0) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            {t("recurring.title")}
          </h1>
          <p className="text-muted-foreground">{t("recurring.subtitle")}</p>
        </div>
        <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
          <DialogTrigger
            onClick={() => setIsDialogOpen(true)}
            className="hidden"
          />
          <Button onClick={() => setIsDialogOpen(true)}>
            <Plus className="mr-2 h-4 w-4" />
            {t("recurring.add")}
          </Button>
          <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto">
            <DialogHeader>
              <DialogTitle>{t("recurring.dialog.createTitle")}</DialogTitle>
              <DialogDescription>
                {t("recurring.dialog.createSubtitle")}
              </DialogDescription>
            </DialogHeader>
            <RecurringCashOutForm
              tenantId={tenantId}
              onSubmit={(data) => handleSubmit(data as RecurringCashOutCreate)}
              onCancel={() => setIsDialogOpen(false)}
            />
          </DialogContent>
        </Dialog>
      </div>

      {/* Recurring Items Table */}
      <Card>
        <CardHeader>
          <CardTitle>{t("recurring.table.title")}</CardTitle>
        </CardHeader>
        <CardContent>
          <div
            key={recurring.page}
            className="max-h-[60vh] overflow-y-auto custom-scrollbar animate-page-in"
          >
            <Table>
              <TableHeader className="bg-muted sticky top-0 z-10 shadow-sm">
                <TableRow>
                  <TableHead>{t("recurring.table.header.title")}</TableHead>
                  <TableHead>{t("recurring.table.header.category")}</TableHead>
                  <TableHead className="text-right">
                    {t("recurring.table.header.amount")}
                  </TableHead>
                  <TableHead>{t("recurring.table.header.schedule")}</TableHead>
                  <TableHead>{t("recurring.table.header.nextRun")}</TableHead>
                  <TableHead>{t("recurring.table.header.status")}</TableHead>
                  <TableHead className="text-right">
                    {t("recurring.table.header.actions")}
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recurring.items.length === 0 ? (
                  <TableRow>
                    <TableCell
                      colSpan={7}
                      className="h-24 text-center text-muted-foreground"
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
                        <Badge variant="outline" className="capitalize">
                          {item.category}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right">
                        {formatVnd(item.total_amount)}
                      </TableCell>
                      <TableCell>
                        {getCronLabel(item.cron_pattern, t)}
                      </TableCell>
                      <TableCell>
                        {item.next_run
                          ? new Date(item.next_run).toLocaleDateString(
                              intlLocale,
                            )
                          : "-"}
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant={item.is_active ? "default" : "secondary"}
                        >
                          {item.is_active
                            ? t("recurring.status.active")
                            : t("recurring.status.paused")}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right">
                        <div className="flex justify-end gap-2">
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() =>
                              router.push(
                                `/t/${tenantId}/recurring/${item.id}/edit`,
                              )
                            }
                          >
                            <Pencil className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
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
                            onClick={() => handleDelete(item.id)}
                          >
                            <Trash2 className="h-4 w-4 text-destructive" />
                          </Button>
                        </div>
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        </CardContent>
        <div className="p-4 border-t">
          <PaginationControls
            currentPage={recurring.page}
            totalPages={recurring.totalPages}
            onPageChange={recurring.setPage}
            pageSize={recurring.pageSize}
            onPageSizeChange={recurring.setPageSize}
          />
        </div>
      </Card>
    </div>
  );
}
