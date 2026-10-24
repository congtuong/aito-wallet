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
  mode: "topup" | "transfer";
  members: MemberResponse[];
  memberId: string;
  fromMemberId: string;
  toMemberId: string;
  currentMember?: MemberResponse | null;
  onMemberIdChange: (value: string) => void;
  onFromMemberIdChange: (value: string) => void;
  onToMemberIdChange: (value: string) => void;
}

export function TransactionFormMemberFields({
  mode,
  members,
  memberId,
  fromMemberId,
  toMemberId,
  currentMember,
  onMemberIdChange,
  onFromMemberIdChange,
  onToMemberIdChange,
}: TransactionFormMemberFieldsProps) {
  if (mode === "topup") {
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
          <strong>Note:</strong> This records <strong>external cash / manual payments</strong> (e.g. physical cash in hand) directly to this member&apos;s group balance.
        </p>
      </div>
    );
  }

  return (
    <div className="grid gap-4 md:grid-cols-2">
      <div className="space-y-2">
        <Label htmlFor="from">From Member *</Label>
        <Select
          value={fromMemberId}
          onValueChange={onFromMemberIdChange}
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
        <Select value={toMemberId} onValueChange={onToMemberIdChange}>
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
