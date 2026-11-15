"use client";

import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import {
  calculateLineItemsTotal,
  createEmptyLineItem,
  createLineItemFromResponse,
} from "@/components/cash-out/helpers/cash-out-helpers";
import type { MemberResponse } from "@/components/members/types/member";
import type { CashOutCategory } from "@/lib/types/enums";
import type {
  CashOutLineItemCreate,
  CashOutCreate,
  CashOutUpdate,
  CashOutResponse,
} from "@/components/cash-out/types/cash-out";
import { LineItemsForm } from "@/components/LineItemsForm";
import { Loader2 } from "lucide-react";
import { useLocale } from "@/components/members/context/locale-context";
import type { LineItemFieldErrors } from "@/components/LineItemsForm";
import { CashOutBasicInfoCard } from "./cash-out/parts/CashOutBasicInfoCard";
import { CashOutFormNotesCard } from "./cash-out/parts/CashOutFormNotesCard";
import { CashOutFormActions } from "./cash-out/parts/CashOutFormActions";
import { scrollToCashOutFormError } from "./cash-out/parts/cash-out-form-scroll";
import { loadCashOutFormMembers } from "./cash-out/parts/cash-out-form-members";
import {
  buildCashOutPayload,
  validateCashOutForm,
} from "./cash-out/parts/cash-out-form-submit";

interface CashOutFormPrefill {
  title?: string;
  category?: CashOutCategory;
  paid_by?: string;
  discount_amount?: number;
  line_items?: CashOutLineItemCreate[];
  notes?: string;
}

interface CashOutFormProps {
  tenantId: string;
  initialData?: CashOutResponse;
  prefill?: CashOutFormPrefill;
  members?: MemberResponse[];
  onSubmit: (data: CashOutCreate | CashOutUpdate) => Promise<void>;
  onCancel: () => void;
  submitLabel?: string;
}

export function CashOutForm({
  tenantId,
  initialData,
  prefill,
  members: initialMembers,
  onSubmit,
  onCancel,
  submitLabel,
}: CashOutFormProps) {
  const { t } = useLocale();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [members, setMembers] = useState<MemberResponse[]>(initialMembers || []);
  const [isLoading, setIsLoading] = useState(!initialMembers);

  const effectiveSubmitLabel = submitLabel || (initialData ? t("cashOut.form.submitUpdate") : t("cashOut.form.submitCreate"));

  // Form state
  const [title, setTitle] = useState(
    initialData?.title ?? prefill?.title ?? "",
  );
  const [category, setCategory] = useState<CashOutCategory>(
    (initialData?.category as CashOutCategory) ??
      prefill?.category ??
      "booking"
  );
  const [lineItems, setLineItems] = useState<CashOutLineItemCreate[]>(
    initialData?.line_items.map(createLineItemFromResponse) ??
      prefill?.line_items ??
      [createEmptyLineItem()]
  );
  const [paidById, setPaidById] = useState(
    initialData?.paid_by ?? prefill?.paid_by ?? "",
  );
  const [discountAmount, setDiscountAmount] = useState(
    initialData?.discount_amount ?? prefill?.discount_amount ?? 0,
  );
  const [notes, setNotes] = useState(initialData?.notes ?? prefill?.notes ?? "");

  const [paidByError, setPaidByError] = useState<string | null>(null);
  const [discountError, setDiscountError] = useState<string | null>(null);
  const [lineItemErrors, setLineItemErrors] = useState<Record<number, LineItemFieldErrors>>({});
  const [lineItemMessages, setLineItemMessages] = useState<Record<number, string>>({});

  const paidByRef = useRef<HTMLDivElement | null>(null);
  const discountRef = useRef<HTMLDivElement | null>(null);
  const lineItemsRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (initialMembers) {
      setMembers(initialMembers);
      setIsLoading(false);
      return;
    }

    loadCashOutFormMembers({
      tenantId,
      hasInitialData: !!initialData,
      setMembers,
      setLineItems,
      setIsLoading,
    });
  }, [tenantId, initialData, initialMembers]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    // This form can be rendered inside another form (the event sheet opens
    // the invoice editor in a dialog). A native submit bubbles through the
    // React tree even across a portal; without this the outer event form
    // would also submit and close the sheet.
    e.stopPropagation();

    const validation = validateCashOutForm({
      paidById,
      discountAmount,
      lineItems,
      fillRequiredMessage: t("cashOut.form.toast.fillRequired"),
      totalMustBePositiveMessage: t("cashOut.form.toast.totalPositive"),
    });
    setPaidByError(validation.paidByError);
    setDiscountError(validation.discountError);
    setLineItemErrors(validation.lineItemErrors);
    setLineItemMessages(validation.lineItemMessages);

    if (
      validation.paidByError ||
      validation.hasLineErrors ||
      !validation.hasAnyValidLine ||
      validation.discountError
    ) {
      toast.error(t("cashOut.form.toast.fillRequired"));

      scrollToCashOutFormError({
        paidByError: validation.paidByError,
        paidByRef,
        firstErroringLineIndex: validation.firstErroringLineIndex,
        lineItemsRef,
        discountError: validation.discountError,
        discountRef,
      });
      return;
    }

    const payload = buildCashOutPayload({
      paidById,
      title,
      category,
      discountAmount,
      notes,
      normalizedLineItems: validation.normalizedLineItems,
    });

    setIsSubmitting(true);
    try {
      await onSubmit(payload);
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

  const remainingAfterDiscount =
    calculateLineItemsTotal(lineItems) - discountAmount > 0
      ? calculateLineItemsTotal(lineItems) - discountAmount
      : 0;

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-6">
      <CashOutBasicInfoCard
        tenantId={tenantId}
        title={title}
        category={category}
        paidById={paidById}
        paidByError={paidByError}
        discountAmount={discountAmount}
        discountError={discountError}
        remainingAfterDiscount={remainingAfterDiscount}
        paidByRef={paidByRef}
        discountRef={discountRef}
        members={members}
        onTitleChange={setTitle}
        onCategoryChange={setCategory}
        onPaidByChange={(value) => {
          setPaidById(value);
          if (paidByError) {
            setPaidByError(null);
          }
        }}
        onDiscountAmountChange={(value) => {
          setDiscountAmount(value);
          if (discountError) {
            setDiscountError(null);
          }
        }}
        t={t}
      />

      <div ref={lineItemsRef}>
        <LineItemsForm
          items={lineItems}
          members={members}
          onChange={(next) => {
            setLineItems(next);
            if (Object.keys(lineItemErrors).length > 0 || Object.keys(lineItemMessages).length > 0) {
              setLineItemErrors({});
              setLineItemMessages({});
            }
          }}
          itemErrors={lineItemErrors}
          itemMessages={lineItemMessages}
        />
      </div>

      <CashOutFormNotesCard notes={notes} onNotesChange={setNotes} t={t} />

      <CashOutFormActions
        isSubmitting={isSubmitting}
        submitLabel={effectiveSubmitLabel}
        onCancel={onCancel}
        t={t}
      />
    </form>
  );
}
