"use client";

import { QrCode } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import type { DebtPair } from "@/components/members/types/settlement";
import { DebtPairRow } from "./DebtPairRow";

interface DebtPairSectionProps {
  title: string;
  emptyText: string;
  pairs: DebtPair[];
  direction: "owe" | "owed";
  onSettle: ((pair: DebtPair) => void) | undefined;
  onSettleAll: (() => void) | undefined;
}

export function DebtPairSection({
  title,
  emptyText,
  pairs,
  direction,
  onSettle,
  onSettleAll,
}: DebtPairSectionProps) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-medium text-foreground">{title}</h2>
          <Badge variant="secondary" className="rounded-md text-xs">
            {pairs.length}
          </Badge>
        </div>
        {onSettleAll && (
          <Button
            variant="default"
            size="sm"
            className="h-8 rounded-md"
            onClick={onSettleAll}
          >
            <QrCode className="mr-1.5 h-3.5 w-3.5" />
            Settle all
          </Button>
        )}
      </div>
      {pairs.length === 0 ? (
        <Card className="rounded-lg border-border bg-card/50">
          <CardContent className="py-6 text-center text-sm text-muted-foreground">
            {emptyText}
          </CardContent>
        </Card>
      ) : (
        <Card className="rounded-lg border-border overflow-hidden bg-card">
          <CardContent className="p-0 divide-y divide-border/40">
            {pairs.map((pair) => (
              <DebtPairRow
                key={pair.to_member_id}
                pair={pair}
                direction={direction}
                onSettle={onSettle}
              />
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
