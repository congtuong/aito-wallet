"use client";

import { Info } from "lucide-react";

import { numericInputChange } from "@/components/forms/helpers/numeric-input";
import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/transactions/ui/select";
import type { MemberResponse } from "@/components/members/types/member";

export interface TransactionFormMemberFieldsProps {
  members: MemberResponse[];
  memberId: string;
  onMemberIdChange: (value: string) => void;
}

export function TransactionFormMemberFields({
  members,
  memberId,
  onMemberIdChange,
}: TransactionFormMemberFieldsProps) {
  return (
      <div className="space-y-2">
        <Label htmlFor="member">Member *</Label>
        <Select value={memberId} onValueChange={onMemberIdChange}>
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
        <p className="text-xs text-muted-foreground bg-muted/50 p-3 rounded-xl border border-primary/5 mt-1 leading-relaxed">
          <Info aria-hidden="true" className="mr-1 inline-block h-3.5 w-3.5 align-text-bottom" />
          <strong>Note:</strong> The cash is applied to this member&apos;s outstanding invoice debt, oldest first. Money cannot be recorded without an invoice behind it.
        </p>
      </div>
  );
}

export interface TransactionFormAmountFieldsProps {
  amount: string;
  description: string;
  onAmountChange: (value: string) => void;
  onDescriptionChange: (value: string) => void;
}

export function TransactionFormAmountFields({
  amount,
  description,
  onAmountChange,
  onDescriptionChange,
}: TransactionFormAmountFieldsProps) {
  return (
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
          onChange={numericInputChange(onAmountChange)}
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="description">Description</Label>
        <Input
          id="description"
          value={description}
          onChange={(event) => onDescriptionChange(event.target.value)}
        />
      </div>
    </div>
  );
}
