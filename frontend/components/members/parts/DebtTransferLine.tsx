"use client";

import {
  Calendar,
  CheckCircle2,
  CircleDashed,
  Loader2,
} from "lucide-react";
import { Badge } from "@/components/members/ui/badge";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { formatVnd } from "@/lib/api/format";
import type { TransferInPair } from "@/components/members/types/settlement";

interface DebtStatusBadgeProps {
  status: string;
}

function DebtStatusBadge({ status }: DebtStatusBadgeProps) {
  if (status === "pending") {
    return (
      <Badge
        variant="secondary"
        className="bg-accent/10 text-accent dark:text-accent rounded-md"
        title="Pending"
      >
        <CircleDashed className="h-3 w-3" />
      </Badge>
    );
  }
  if (status === "progressing") {
    return (
      <Badge
        variant="secondary"
        className="bg-accent/10 text-accent dark:text-accent rounded-md"
        title="In review"
      >
        <Loader2 className="h-3 w-3" />
      </Badge>
    );
  }
  if (status === "partially_paid") {
    return (
      <Badge
        variant="secondary"
        className="bg-primary/10 text-primary rounded-md"
        title="Partially paid"
      >
        <CheckCircle2 className="h-3 w-3" />
      </Badge>
    );
  }
  return (
    <Badge variant="secondary" className="rounded-md" title={status}>
      {status}
    </Badge>
  );
}

interface DebtTransferLineProps {
  transfer: TransferInPair;
  direction: "owe" | "owed";
}

export function DebtTransferLine({
  transfer,
  direction,
}: DebtTransferLineProps) {
  const toneClass =
    direction === "owe"
      ? "text-destructive"
      : "text-accent dark:text-accent";
  const amountPrefix = direction === "owe" ? "-" : "+";
  const { locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const dateLabel = new Date(transfer.created_at).toLocaleDateString(intlLocale);
  const statusBadge = <DebtStatusBadge status={transfer.status} />;

  return (
    <li className="py-2.5 flex items-start gap-3 text-sm">
      <div className="text-muted-foreground pt-0.5">{statusBadge}</div>
      <div className="min-w-0 flex-1">
        <p className="truncate">
          {transfer.description || (
            <span className="text-muted-foreground italic">
              (no description)
            </span>
          )}
        </p>
        <p className="text-xs text-muted-foreground flex items-center gap-1 mt-0.5">
          <Calendar className="h-3 w-3" />
          {dateLabel}
        </p>
      </div>
      <div className="text-right shrink-0">
        <p className={`tabular-nums font-medium ${toneClass}`}>
          {amountPrefix}
          {formatVnd(transfer.remaining_amount)}
        </p>
        <p className="text-xs text-muted-foreground">
          of {formatVnd(transfer.amount)}
        </p>
      </div>
    </li>
  );
}
