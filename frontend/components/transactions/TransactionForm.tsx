"use client"

import { useState } from "react"
import { toast } from "sonner"
import { paymentApi, transferApi, formatVnd } from "@/lib/api"
import { numericInputChange } from "@/lib/numeric-input"
import type { MemberResponse } from "@/lib/types"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Loader2 } from "lucide-react"

export interface TransactionFormProps {
  tenantId: string
  members: MemberResponse[]
  mode: "topup" | "transfer"
  onSuccess: () => void
  currentMember?: MemberResponse | null
}

export function TransactionForm({
  tenantId,
  members,
  mode,
  onSuccess,
  currentMember,
}: TransactionFormProps) {
  const [memberId, setMemberId] = useState("")
  const [fromMemberId, setFromMemberId] = useState(() => {
    if (mode === "transfer" && currentMember) {
      const isAdmin = currentMember.role === "admin" || currentMember.role === "owner"
      if (!isAdmin) {
        return currentMember.id
      }
    }
    return ""
  })
  const [toMemberId, setToMemberId] = useState("")
  const [amount, setAmount] = useState("")
  const [description, setDescription] = useState("")
  const [isSubmitting, setIsSubmitting] = useState(false)

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()

    const amountValue = Number(amount)

    if (mode === "topup") {
      if (!memberId) {
        toast.error("Please select a member")
        return
      }
      if (amountValue <= 0) {
        toast.error("Please enter a valid amount")
        return
      }
    } else {
      if (!fromMemberId || !toMemberId) {
        toast.error("Please select both members")
        return
      }
      if (fromMemberId === toMemberId) {
        toast.error("From and To members cannot be the same")
        return
      }
      if (amountValue <= 0) {
        toast.error("Please enter a valid amount")
        return
      }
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
          : "Transfer created successfully",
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

  const cardTitle =
    mode === "topup" ? "Record Manual Payment" : "Create Transfer"

  return (
    <Card>
      <CardHeader>
        <CardTitle>{cardTitle}</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "topup" ? (
            <div className="space-y-2">
              <Label htmlFor="member">Member *</Label>
              <Select value={memberId} onValueChange={setMemberId}>
                <SelectTrigger id="member">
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
              <p className="text-xs text-muted-foreground bg-slate-500/5 p-3 rounded-xl border border-primary/5 mt-1 leading-relaxed">
                ℹ️ <strong>Note:</strong> This records <strong>external cash / manual payments</strong> (e.g. physical cash in hand) directly to this member&apos;s group balance.
              </p>
            </div>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="from">From Member *</Label>
                <Select
                  value={fromMemberId}
                  onValueChange={setFromMemberId}
                  disabled={!!currentMember && currentMember.role !== "admin" && currentMember.role !== "owner"}
                >
                  <SelectTrigger id="from">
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
              <div className="space-y-2">
                <Label htmlFor="to">To Member *</Label>
                <Select value={toMemberId} onValueChange={setToMemberId}>
                  <SelectTrigger id="to">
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
            </div>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="amount">Amount (VND) *</Label>
              <Input
                id="amount"
                type="number"
                inputMode="numeric"
                pattern="[0-9]*"
                min="0"
                step="1000"
                value={amount}
                onChange={numericInputChange(setAmount)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="description">Description</Label>
              <Input
                id="description"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
            </div>
          </div>

          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting && (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            )}
            {mode === "topup" ? "Record Payment" : "Create Transfer"}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}
