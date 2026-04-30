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

const CRON_OPTIONS = [
  { value: "weekly:mon", label: "Weekly on Monday" },
  { value: "weekly:tue", label: "Weekly on Tuesday" },
  { value: "weekly:wed", label: "Weekly on Wednesday" },
  { value: "weekly:thu", label: "Weekly on Thursday" },
  { value: "weekly:fri", label: "Weekly on Friday" },
  { value: "weekly:sat", label: "Weekly on Saturday" },
  { value: "weekly:sun", label: "Weekly on Sunday" },
  { value: "monthly:1", label: "Monthly on 1st" },
  { value: "monthly:15", label: "Monthly on 15th" },
];

function formatCronPattern(pattern: string): string {
  const option = CRON_OPTIONS.find((o) => o.value === pattern);
  return option?.label || pattern;
}

export default function RecurringPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const router = useRouter();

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
      toast.success("Recurring cash out created successfully");
      setIsDialogOpen(false);
      recurring.refresh();
    } catch (error) {
      toast.error("Failed to create recurring cash out");
      console.error(error);
    }
  };

  const handleToggle = async (id: string) => {
    try {
      const updated = await recurringApi.toggle(tenantId, id);
      toast.success(
        updated.is_active
          ? "Recurring cash out resumed"
          : "Recurring cash out paused",
      );
      recurring.refresh();
    } catch (error) {
      toast.error("Failed to toggle recurring cash out");
      console.error(error);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Are you sure you want to delete this recurring cash out?"))
      return;

    try {
      await recurringApi.delete(tenantId, id);
      toast.success("Recurring cash out deleted");
      recurring.refresh();
    } catch (error) {
      toast.error("Failed to delete recurring cash out");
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
            Recurring Cash Outs
          </h1>
          <p className="text-muted-foreground">
            Manage recurring group expenses
          </p>
        </div>
        <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
          <DialogTrigger
            onClick={() => setIsDialogOpen(true)}
            className="hidden"
          />
          <Button onClick={() => setIsDialogOpen(true)}>
            <Plus className="mr-2 h-4 w-4" />
            Add Recurring
          </Button>
          <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto">
            <DialogHeader>
              <DialogTitle>Create Recurring Cash Out</DialogTitle>
              <DialogDescription>
                Set up a recurring cash out that will be created automatically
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
          <CardTitle>Recurring Items</CardTitle>
        </CardHeader>
        <CardContent>
          <div
            key={recurring.page}
            className="max-h-[60vh] overflow-y-auto custom-scrollbar animate-page-in"
          >
            <Table>
              <TableHeader className="bg-slate-50 sticky top-0 z-10 shadow-sm">
                <TableRow>
                  <TableHead>Title</TableHead>
                  <TableHead>Category</TableHead>
                  <TableHead className="text-right">Amount</TableHead>
                  <TableHead>Schedule</TableHead>
                  <TableHead>Next Run</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recurring.items.length === 0 ? (
                  <TableRow>
                    <TableCell
                      colSpan={7}
                      className="h-24 text-center text-muted-foreground"
                    >
                      No recurring cash outs found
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
                        {formatCronPattern(item.cron_pattern)}
                      </TableCell>
                      <TableCell>
                        {item.next_run
                          ? new Date(item.next_run).toLocaleDateString()
                          : "-"}
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant={item.is_active ? "default" : "secondary"}
                        >
                          {item.is_active ? "Active" : "Paused"}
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
                            title={item.is_active ? "Pause" : "Resume"}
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
