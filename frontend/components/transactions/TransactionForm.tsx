"use client"

import { useState } from "react"
import { toast } from "sonner"
import { paymentApi, transferApi, formatVnd } from "@/lib/api"
import type { MemberResponse } from "@/components/members/types/member";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card"
import {
  TransactionFormAmountFields,
  TransactionFormMemberFields,
} from "./parts/TransactionFormFields"
import { TransactionFormSubmitButton } from "./parts/TransactionFormSubmitButton"

export interface TransactionFormProps {
  tenantId: string
  members: MemberResponse[]
  mode: "topup" | "transfer"
  onSuccess: () => void
  currentMember?: MemberResponse | null
}

const MODE_LABELS = {
  topup: { cardTitle: "Record Manual Payment", submitLabel: "Record Payment" },
  transfer: { cardTitle: "Create Transfer", submitLabel: "Create Transfer" },
} as const

function getInitialFromMemberId(
  mode: "topup" | "transfer",
  currentMember?: MemberResponse | null,
): string {
  if (mode === "transfer" && currentMember) {
    const isAdmin = currentMember.role === "admin" || currentMember.role === "owner"
    if (!isAdmin) {
      return currentMember.id
    }
  }
  return ""
}

function validateTopupFields(memberId: string, amountValue: number): string | null {
  if (!memberId) return "Please select a member"
  if (amountValue <= 0) return "Please enter a valid amount"
  return null
}

function validateTransferFields(
  fromMemberId: string,
  toMemberId: string,
  amountValue: number,
): string | null {
  if (!fromMemberId || !toMemberId) return "Please select both members"
  if (fromMemberId === toMemberId) return "From and To members cannot be the same"
  if (amountValue <= 0) return "Please enter a valid amount"
  return null
}

export function TransactionForm({
  tenantId,
  members,
  mode,
  onSuccess,
  currentMember,
}: TransactionFormProps) {
  const [memberId, setMemberId] = useState("")
  const [fromMemberId, setFromMemberId] = useState(() =>
    getInitialFromMemberId(mode, currentMember),
  )
  const [toMemberId, setToMemberId] = useState("")
  const [amount, setAmount] = useState("")
  const [description, setDescription] = useState("")
  const [isSubmitting, setIsSubmitting] = useState(false)

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()

    const amountValue = Number(amount)

    const validationError =
      mode === "topup"
        ? validateTopupFields(memberId, amountValue)
        : validateTransferFields(fromMemberId, toMemberId, amountValue)

    if (validationError) {
      toast.error(validationError)
      return
    }

    setIsSubmitting(true)
    try {
      if (mode === "topup") {
        await paymentApi.create(tenantId, {
          member_id: memberId,
          amount: amountValue,
          description: description || undefined,
        })
      } else {
        await transferApi.create(tenantId, {
          from_member_id: fromMemberId,
          to_member_id: toMemberId,
          amount: amountValue,
          description: description || null,
        })
      }

      // Reset form
      setMemberId("")
      setFromMemberId("")
      setToMemberId("")
      setAmount("")
      setDescription("")

      toast.success(
        mode === "topup"
          ? "Payment recorded successfully"
          : "Transfer recorded — waiting for the other member to confirm",
      )
      onSuccess()
    } catch (error) {
      console.error(error)
      toast.error(
        mode === "topup"
          ? "Failed to record payment"
          : "Failed to create transfer",
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  const { cardTitle, submitLabel } = MODE_LABELS[mode]

  return (
    <Card>
      <CardHeader>
        <CardTitle>{cardTitle}</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <TransactionFormMemberFields
            mode={mode}
            members={members}
            memberId={memberId}
            fromMemberId={fromMemberId}
            toMemberId={toMemberId}
            currentMember={currentMember}
            onMemberIdChange={setMemberId}
            onFromMemberIdChange={setFromMemberId}
            onToMemberIdChange={setToMemberId}
          />

          <TransactionFormAmountFields
            amount={amount}
            description={description}
            onAmountChange={setAmount}
            onDescriptionChange={setDescription}
          />

          <TransactionFormSubmitButton
            isSubmitting={isSubmitting}
            label={submitLabel}
          />
        </form>
      </CardContent>
    </Card>
  )
}
