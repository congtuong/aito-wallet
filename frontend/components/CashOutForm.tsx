"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import {
  buildLineItemSubmission,
  calculateLineItemsTotal,
  createEmptyLineItem,
  createLineItemFromResponse,
  getLineItemValidationError,
} from "@/lib/cash-out-helpers";
import type {
  MemberResponse,
  CashOutCategory,
  CashOutLineItemCreate,
  CashOutCreate,
  CashOutUpdate,
  CashOutResponse,
} from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { MemberSelector } from "@/components/MemberSelector";
import { LineItemsForm } from "@/components/LineItemsForm";
import { Loader2 } from "lucide-react";

const CATEGORIES: CashOutCategory[] = [
  "booking",
  "ministop",
  "coaching",
  "equipment",
  "other",
];

interface CashOutFormProps {
  tenantId: string;
  initialData?: CashOutResponse;
  members?: MemberResponse[];
  onSubmit: (data: CashOutCreate | CashOutUpdate) => Promise<void>;
  onCancel: () => void;
  submitLabel?: string;
}

export function CashOutForm({
  tenantId,
  initialData,
  members: initialMembers,
  onSubmit,
  onCancel,
  submitLabel = initialData ? "Update Cash Out" : "Create Cash Out",
}: CashOutFormProps) {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [members, setMembers] = useState<MemberResponse[]>(initialMembers || []);
  const [isLoading, setIsLoading] = useState(!initialMembers);

  // Form state
  const [title, setTitle] = useState(initialData?.title || "");
  const [category, setCategory] = useState<CashOutCategory>(
    (initialData?.category as CashOutCategory) || "booking"
  );
  const [lineItems, setLineItems] = useState<CashOutLineItemCreate[]>(
    initialData?.line_items.map(createLineItemFromResponse) || [createEmptyLineItem()]
  );
  const [paidById, setPaidById] = useState(initialData?.paid_by || "");
  const [notes, setNotes] = useState(initialData?.notes || "");

  useEffect(() => {
    if (initialMembers) {
      setMembers(initialMembers);
      setIsLoading(false);
      return;
    }

    import("@/lib/api").then(({ memberApi }) => {
      memberApi
        .list(tenantId)
        .then((data) => {
          setMembers(data.items);
          // If creating new and no participants set, set default participants
          if (!initialData) {
            const defaultParticipantIds = data.items.map((m) => m.id);
            setLineItems((items) =>
              items.map((item) =>
                item.participant_ids.length === 0
                  ? { ...item, participant_ids: defaultParticipantIds }
                  : item
              )
            );
          }
        })
        .catch(console.error)
        .finally(() => setIsLoading(false));
    });
  }, [tenantId, initialData, initialMembers]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!paidById) {
      toast.error("Please fill in all required fields");
      return;
    }

    const normalizedLineItems = lineItems.map(buildLineItemSubmission)
    const validLineItems = normalizedLineItems.filter(
      (item) => item.description && item.unit_price > 0 && item.participant_ids.length > 0
    );

    if (validLineItems.length === 0) {
      toast.error(
        "Please add at least one line item with participants and a valid amount"
      );
      return;
    }

    const validationError = validLineItems
      .map(getLineItemValidationError)
      .find((error) => error !== null)

    if (validationError) {
      toast.error(validationError);
      return;
    }

    const total = calculateLineItemsTotal(validLineItems);

    if (total <= 0) {
      toast.error("Total amount must be greater than zero");
      return;
    }

    const effectiveTitle =
      title || validLineItems[0]?.description || "Untitled";

    setIsSubmitting(true);
    try {
      await onSubmit({
        paid_by: paidById,
        title: effectiveTitle,
        category,
        line_items: validLineItems,
        notes: notes || null,
      });
    } catch (error) {
      console.error(error);
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Basic Information</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="title">Title</Label>
            <Input
              id="title"
              placeholder="e.g., Saturday court booking"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>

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

          <MemberSelector
            tenantId={tenantId}
            value={paidById}
            onChange={setPaidById}
            label="Paid By *"
          />
        </CardContent>
      </Card>

      <LineItemsForm
        items={lineItems}
        members={members}
        onChange={setLineItems}
      />

      <Card>
        <CardHeader>
          <CardTitle>Additional Notes</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-2">
            <Label htmlFor="notes">Notes (Optional)</Label>
            <Textarea
              id="notes"
              placeholder="Add any additional details..."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={3}
            />
          </div>
        </CardContent>
      </Card>

      <div className="flex gap-4">
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
          {submitLabel}
        </Button>
        <Button
          type="button"
          variant="outline"
          onClick={onCancel}
          disabled={isSubmitting}
        >
          Cancel
        </Button>
      </div>
    </form>
  );
}
