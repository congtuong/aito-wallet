"use client"

import { useRef, useState } from "react"
import { toast } from "sonner"
import { paymentApi } from "@/lib/api"
import { newIdempotencyKey } from "@/lib/api/http"
import type { MemberResponse } from "@/components/members/types/member";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card"
import {
  TransactionFormAmountFields,
  TransactionFormMemberFields,
} from "./parts/TransactionFormFields"
import { TransactionFormSubmitButton } from "./parts/TransactionFormSubmitButton"

/**
 * Records external cash for a member (admin cash desk).
 *
 * Member-to-member money now moves through invoices only: a debt is created by
 * a closed cash-out and settled through that row's review flow. There is no
 * free-standing P2P transfer form.
 */
export interface TransactionFormProps {
  tenantId: string
  members: MemberResponse[]
  onSuccess: () => void
}

function validateFields(memberId: string, amountValue: number): string | null {
  if (!memberId) return "Please select a member"
  if (amountValue <= 0) return "Please enter a valid amount"
  return null
}

export function TransactionForm({
  tenantId,
  members,
  onSuccess,
}: TransactionFormProps) {
  const [memberId, setMemberId] = useState("")
  const [amount, setAmount] = useState("")
  const [description, setDescription] = useState("")
  const [isSubmitting, setIsSubmitting] = useState(false)
  // Reused until the server answers: a retried submit must replay, not
  // consume the member's debt a second time.
  const submitKeyRef = useRef(newIdempotencyKey())

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()

    const amountValue = Number(amount)
    const validationError = validateFields(memberId, amountValue)
    if (validationError) {
      toast.error(validationError)
      return
    }

    setIsSubmitting(true)
    try {
      await paymentApi.create(
        tenantId,
        {
          member_id: memberId,
          amount: amountValue,
          description: description || undefined,
        },
        submitKeyRef.current,
      )
      submitKeyRef.current = newIdempotencyKey()

      setMemberId("")
      setAmount("")
      setDescription("")

      toast.success("Cash applied to the member's invoice debt")
      onSuccess()
    } catch (error) {
      console.error(error)
      // The server explains why (no invoice debt, amount above it, archived
      // member). Hide that and the admin cannot fix the input.
      toast.error(
        error instanceof Error && error.message
          ? error.message
          : "Failed to record payment",
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Record Cash Payment</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <TransactionFormMemberFields
            members={members}
            memberId={memberId}
            onMemberIdChange={setMemberId}
          />

          <TransactionFormAmountFields
            amount={amount}
            description={description}
            onAmountChange={setAmount}
            onDescriptionChange={setDescription}
          />

          <TransactionFormSubmitButton
            isSubmitting={isSubmitting}
            label="Record Cash"
          />
        </form>
      </CardContent>
    </Card>
  )
}
