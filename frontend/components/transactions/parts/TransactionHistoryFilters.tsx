"use client";

import { Label } from "@/components/settings/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/transactions/ui/select";
import type { MemberResponse } from "@/components/members/types/member";
import type { StatusFilter, TypeFilter } from "./transaction-history-helpers";
import type { Translate } from "./translate";

export interface TransactionHistoryFiltersProps {
  typeFilter: TypeFilter;
  statusFilter: StatusFilter;
  memberFilter: string;
  members: MemberResponse[];
  onTypeFilterChange: (value: TypeFilter) => void;
  onStatusFilterChange: (value: StatusFilter) => void;
  onMemberFilterChange: (value: string) => void;
  t: Translate;
}

export function TransactionHistoryFilters({
  typeFilter,
  statusFilter,
  memberFilter,
  members,
  onTypeFilterChange,
  onStatusFilterChange,
  onMemberFilterChange,
  t,
}: TransactionHistoryFiltersProps) {
  return (
    <div className="grid gap-4 md:grid-cols-3">
      <div className="space-y-2">
        <Label htmlFor="type-filter">{t("transactions.filter.type")}</Label>
        <Select
          value={typeFilter}
          onValueChange={(value) => onTypeFilterChange(value as TypeFilter)}
        >
          <SelectTrigger id="type-filter">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{t("transactions.filter.allTypes")}</SelectItem>
            <SelectItem value="payments">{t("transactions.filter.payments")}</SelectItem>
            <SelectItem value="transfers">{t("transactions.filter.transfers")}</SelectItem>
          </SelectContent>
        </Select>
      </div>
      <div className="space-y-2">
        <Label htmlFor="status-filter">{t("transactions.filter.status")}</Label>
        <Select
          value={statusFilter}
          onValueChange={(value) =>
            onStatusFilterChange(value as StatusFilter)
          }
        >
          <SelectTrigger id="status-filter">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{t("transactions.filter.allStatuses")}</SelectItem>
            <SelectItem value="pending">{t("transactions.filter.pending")}</SelectItem>
            <SelectItem value="completed">{t("transactions.filter.completed")}</SelectItem>
            <SelectItem value="verified">{t("transactions.filter.verified")}</SelectItem>
            <SelectItem value="rejected">{t("transactions.filter.rejected")}</SelectItem>
          </SelectContent>
        </Select>
      </div>
      <div className="space-y-2">
        <Label htmlFor="member-filter">{t("transactions.filter.member")}</Label>
        <Select value={memberFilter} onValueChange={onMemberFilterChange}>
          <SelectTrigger id="member-filter">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">{t("transactions.filter.allMembers")}</SelectItem>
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
