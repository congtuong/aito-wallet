"use client";

import { use, useEffect, useState } from "react";
import { toast } from "sonner";
import { recurringApi, memberApi, formatVnd } from "@/lib/api";
import {
  calculateLineItemsTotal,
  createEmptyLineItem,
} from "@/lib/cash-out-helpers";
import type {
  RecurringCashOutResponse,
  MemberResponse,
  CashOutCategory,
  CashOutLineItemCreate,
} from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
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
import { LineItemsForm } from "@/components/LineItemsForm";
import { Loader2, Plus, Trash2, Power } from "lucide-react";

const CATEGORIES: CashOutCategory[] = [
  "booking",
  "ministop",
  "coaching",
  "equipment",
  "other",
];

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

  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [recurringItems, setRecurringItems] = useState<
    RecurringCashOutResponse[]
  >([]);
  const [members, setMembers] = useState<MemberResponse[]>([]);

  // Form state
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<CashOutCategory>("booking");
  const [lineItems, setLineItems] = useState<CashOutLineItemCreate[]>([
    createEmptyLineItem(),
  ]);
  const [paidById, setPaidById] = useState("");
  const [cronPattern, setCronPattern] = useState("weekly:sat");

  useEffect(() => {
    Promise.all([recurringApi.list(tenantId), memberApi.list(tenantId)])
      .then(([recurringData, membersData]) => {
        setRecurringItems(recurringData);
        setMembers(membersData);
        const defaultParticipantIds = membersData.map((member) => member.id);
        setLineItems((currentItems) =>
          currentItems.map((item) =>
            item.participant_ids.length > 0
              ? item
              : { ...item, participant_ids: defaultParticipantIds },
          ),
        );
      })
      .catch(() => {
        toast.error("Failed to load data");
      })
      .finally(() => setIsLoading(false));
  }, [tenantId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!title || !paidById) {
      toast.error("Please fill in all required fields");
      return;
    }

    const validLineItems = lineItems.filter(
      (item) =>
        item.description &&
        item.unit_price > 0 &&
        item.participant_ids.length > 0,
    );
    if (validLineItems.length === 0) {
      toast.error(
        "Please add at least one line item with participants and a valid amount",
      );
      return;
    }

    const totalAmount = calculateLineItemsTotal(validLineItems);
    if (totalAmount <= 0) {
      toast.error("Please enter a valid amount");
      return;
    }

    setIsSubmitting(true);
    try {
      const newItem = await recurringApi.create(tenantId, paidById, {
        paid_by: paidById,
        title,
        category,
        line_items: validLineItems,
        cron_pattern: cronPattern,
      });
      setRecurringItems([newItem, ...recurringItems]);
      toast.success("Recurring cash out created successfully");
      setIsDialogOpen(false);

      // Reset form
      setTitle("");
      setCategory("booking");
      setLineItems([createEmptyLineItem(members.map((member) => member.id))]);
      setPaidById("");
      setCronPattern("weekly:sat");
    } catch (error) {
      toast.error("Failed to create recurring cash out");
      console.error(error);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleToggle = async (id: string) => {
    try {
      const updated = await recurringApi.toggle(tenantId, id);
      setRecurringItems(
        recurringItems.map((item) => (item.id === id ? updated : item)),
      );
      toast.success(
        updated.is_active
          ? "Recurring cash out resumed"
          : "Recurring cash out paused",
      );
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
      setRecurringItems(recurringItems.filter((item) => item.id !== id));
      toast.success("Recurring cash out deleted");
    } catch (error) {
      toast.error("Failed to delete recurring cash out");
      console.error(error);
    }
  };

  if (isLoading) {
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
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="title">Title *</Label>
                <Input
                  id="title"
                  placeholder="e.g., Weekly court booking"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="category">Category *</Label>
                  <Select
                    value={category}
                    onValueChange={(v) => setCategory(v as CashOutCategory)}
                  >
                    <SelectTrigger id="category">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {CATEGORIES.map((cat) => (
                        <SelectItem key={cat} value={cat}>
                          {cat.charAt(0).toUpperCase() + cat.slice(1)}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <div className="space-y-2">
                <Label htmlFor="paidBy">Paid By *</Label>
                <Select value={paidById} onValueChange={setPaidById}>
                  <SelectTrigger id="paidBy">
                    <SelectValue placeholder="Select member" />
                  </SelectTrigger>
                  <SelectContent>
                    {members.map((member) => (
                      <SelectItem key={member.id} value={member.id}>
                        {member.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <LineItemsForm
                items={lineItems}
                members={members}
                onChange={setLineItems}
              />

              <div className="rounded-lg border bg-muted/30 px-4 py-3 text-sm">
                <div className="flex items-center justify-between">
                  <span className="text-muted-foreground">
                    Total recurring amount
                  </span>
                  <span className="font-semibold">
                    {formatVnd(calculateLineItemsTotal(lineItems))}
                  </span>
                </div>
              </div>

              <div className="space-y-2">
                <Label htmlFor="cronPattern">Schedule *</Label>
                <Select value={cronPattern} onValueChange={setCronPattern}>
                  <SelectTrigger id="cronPattern">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {CRON_OPTIONS.map((option) => (
                      <SelectItem key={option.value} value={option.value}>
                        {option.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <DialogFooter>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setIsDialogOpen(false)}
                  disabled={isSubmitting}
                >
                  Cancel
                </Button>
                <Button type="submit" disabled={isSubmitting}>
                  {isSubmitting && (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  )}
                  Create
                </Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
      </div>

      {/* Recurring Items Table */}
      <Card>
        <CardHeader>
          <CardTitle>Recurring Items</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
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
              {recurringItems.length === 0 ? (
                <TableRow>
                  <TableCell
                    colSpan={7}
                    className="h-24 text-center text-muted-foreground"
                  >
                    No recurring cash outs found
                  </TableCell>
                </TableRow>
              ) : (
                recurringItems.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell className="font-medium">{item.title}</TableCell>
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
                      <Badge variant={item.is_active ? "default" : "secondary"}>
                        {item.is_active ? "Active" : "Paused"}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right">
                      <div className="flex justify-end gap-2">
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
        </CardContent>
      </Card>
    </div>
  );
}
