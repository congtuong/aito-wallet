"use client";

import { useState } from "react";
import { QrCode, ChevronDown, ChevronRight } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { formatVnd } from "@/lib/api/format";
import type { DebtPair } from "@/components/members/types/settlement";
import { DebtTransferLine } from "./DebtTransferLine";

interface DebtPairSummaryProps {
  pair: DebtPair;
  direction: "owe" | "owed";
  expanded: boolean;
  hasTransfers: boolean;
  onToggle: () => void;
  onSettle: ((pair: DebtPair) => void) | undefined;
}

function DebtPairSummary({
  pair,
  direction,
  expanded,
  hasTransfers,
  onToggle,
  onSettle,
}: DebtPairSummaryProps) {
  const toneClass =
    direction === "owe"
      ? "text-destructive"
      : "text-accent dark:text-accent";
  const amountPrefix = direction === "owe" ? "-" : "+";

  return (
    <div
      className="flex items-center justify-between gap-3 p-4 hover:bg-muted/30 cursor-pointer"
      onClick={onToggle}
      role={hasTransfers ? "button" : undefined}
      aria-expanded={hasTransfers ? expanded : undefined}
    >
      <div className="min-w-0 flex-1 flex items-center gap-2">
        {hasTransfers ? (
          expanded ? (
            <ChevronDown className="h-4 w-4 text-muted-foreground shrink-0" />
          ) : (
            <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
          )
        ) : (
          <span className="w-4" />
        )}
        <div className="min-w-0">
          <p className="font-medium truncate">{pair.to_member_name}</p>
          <p className="text-xs text-muted-foreground">
            {pair.transfer_count}{" "}
            {pair.transfer_count === 1 ? "transfer" : "transfers"}
            {pair.paid_amount > 0 && (
              <>
                {" · "}
                <span className="text-accent dark:text-accent">
                  {formatVnd(pair.paid_amount)} paid
                </span>
              </>
            )}
          </p>
        </div>
      </div>
      <div className="text-right flex items-center gap-3 shrink-0">
        <div className="text-right">
          <p className={`font-semibold tabular-nums ${toneClass}`}>
            {amountPrefix}
            {formatVnd(pair.remaining_amount)}
          </p>
          <p className="text-xs text-muted-foreground">
            of {formatVnd(pair.total_amount)}
          </p>
        </div>
        {onSettle && pair.remaining_amount > 0 && (
          <Button
            variant="outline"
            size="sm"
            className="h-8 rounded-md"
            onClick={(e) => {
              e.stopPropagation();
              onSettle(pair);
            }}
          >
            <QrCode className="mr-1.5 h-3.5 w-3.5" />
            Settle
          </Button>
        )}
      </div>
    </div>
  );
}

interface DebtPairRowProps {
  pair: DebtPair;
  direction: "owe" | "owed";
  onSettle: ((pair: DebtPair) => void) | undefined;
}

export function DebtPairRow({ pair, direction, onSettle }: DebtPairRowProps) {
  const [expanded, setExpanded] = useState(false);
  const hasTransfers = !!(pair.transfers && pair.transfers.length > 0);

  return (
    <div className="transition-colors">
      <DebtPairSummary
        pair={pair}
        direction={direction}
        expanded={expanded}
        hasTransfers={hasTransfers}
        onToggle={() => hasTransfers && setExpanded((v) => !v)}
        onSettle={onSettle}
      />

      {expanded && hasTransfers && (
        <div className="border-t border-border/40 bg-muted/20 px-4 py-2">
          <ul className="divide-y divide-border/40">
            {pair.transfers!.map((t) => (
              <DebtTransferLine key={t.id} transfer={t} direction={direction} />
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
