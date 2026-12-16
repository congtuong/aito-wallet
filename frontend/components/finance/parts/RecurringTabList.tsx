"use client";

import { CalendarClock, Loader2, Plus } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { EmptyState } from "@/components/members/ui/empty-state";
import { RecurringTabItemCard } from "./RecurringTabItemCard";
import type { RecurringCashOutResponse } from "@/components/finance/types/recurring";
import type { Translate } from "./translate";

interface RecurringTabListProps {
  t: Translate;
  loading: boolean;
  items: RecurringCashOutResponse[];
  intlLocale: string;
  onAdd: () => void;
  onEdit: (item: RecurringCashOutResponse) => void;
  onToggle: (id: string) => void;
  onDelete: (id: string) => void;
  /** The item with a request in flight, if any. */
  busyId?: string | null;
}

export function RecurringTabList({
  t,
  loading,
  items,
  intlLocale,
  onAdd,
  onEdit,
  onToggle,
  onDelete,
  busyId = null,
}: RecurringTabListProps) {
  if (loading && items.length === 0) {
    return (
      <div className="flex h-32 items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (items.length === 0) {
    return (
      <div className="flex flex-col items-center gap-3 animate-page-in">
        <EmptyState
          icon={<CalendarClock className="h-7 w-7" />}
          title={t("recurring.empty.title")}
          body={t("recurring.empty.body")}
        />
        <Button onClick={onAdd} className="h-9 rounded-md">
          <Plus className="mr-2 h-4 w-4" />
          {t("recurring.add")}
        </Button>
      </div>
    );
  }

  return (
    <div className="grid gap-3 max-h-[60vh] overflow-y-auto pr-1 custom-scrollbar animate-page-in">
      {items.map((item) => (
        <RecurringTabItemCard
          key={item.id}
          t={t}
          item={item}
          intlLocale={intlLocale}
          onEdit={onEdit}
          onToggle={onToggle}
          onDelete={onDelete}
          isBusy={busyId === item.id}
        />
      ))}
    </div>
  );
}
