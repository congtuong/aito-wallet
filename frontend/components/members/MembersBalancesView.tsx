"use client";

import { ArrowRight, PartyPopper, QrCode, Scale } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { EmptyState } from "@/components/members/ui/empty-state";
import { formatVnd } from "@/lib/api/format";
import { computeSuggestedPayments, type MemberBalance } from "@/components/members/helpers/settlement-transfers";
import type { MemberResponse } from "@/components/members/types/member";
import { memberNetPosition } from "./helpers/net-position";

interface Props {
  members: MemberResponse[];
  onSettlePair: (fromMemberId: string, toMemberId: string) => void;
}

function toBalances(members: MemberResponse[]): MemberBalance[] {
  return members
    .map((m) => ({
      id: m.id,
      name: m.name,
      netPosition: memberNetPosition(m),
    }))
    .filter((b) => b.netPosition !== 0)
    .sort((a, b) => b.netPosition - a.netPosition);
}

// Bidirectional balance overview + greedy settlement suggestions.
// Positive = creditor (emerald), Negative = debtor (destructive).
export function MembersBalancesView({ members, onSettlePair }: Props) {
  const balances = toBalances(members);
  const suggested = computeSuggestedPayments(balances);
  const maxAbs = Math.max(1, ...balances.map((b) => Math.abs(b.netPosition)));

  if (members.length === 0) {
    return (
      <div className="animate-page-in">
        <EmptyState
          title="Chưa có thành viên"
          icon={<Scale className="h-10 w-10" />}
        />
      </div>
    );
  }

  return (
    <div className="space-y-4 animate-page-in">
      <Card className="rounded-xl border border-border bg-card overflow-hidden">
        <CardHeader>
 <CardTitle className="text-sm font-medium text-muted-foreground">
            Số dư thành viên
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {balances.length === 0 ? (
            <div className="rounded-lg border bg-muted/30 p-4 text-center text-sm text-muted-foreground">
              Tất cả đã cân bằng
              <PartyPopper
                aria-hidden="true"
                className="ml-1 inline-block h-4 w-4 align-text-bottom"
              />
            </div>
          ) : (
            balances.map((b) => {
              const pct = (Math.abs(b.netPosition) / maxAbs) * 50;
              const positive = b.netPosition >= 0;
              return (
                <div
                  key={b.id}
                  className="grid grid-cols-[minmax(0,1fr)_2fr_auto] items-center gap-3 text-sm"
                >
                  <span className="truncate text-right">{b.name}</span>
                  <div className="relative h-2 bg-muted rounded-sm overflow-hidden">
                    <div className="absolute left-1/2 top-0 bottom-0 w-px bg-border" />
                    {positive ? (
                      <div
                        className="absolute right-1/2 top-0 bottom-0 bg-accent rounded-l-sm"
                        style={{ width: `${pct}%` }}
                      />
                    ) : (
                      <div
                        className="absolute left-1/2 top-0 bottom-0 bg-destructive rounded-r-sm"
                        style={{ width: `${pct}%` }}
                      />
                    )}
                  </div>
                  <span
                    className={`tabular-nums text-xs font-semibold ${positive ? "text-accent" : "text-destructive"}`}
                  >
                    {positive ? "+" : "−"}
                    {formatVnd(Math.abs(b.netPosition))}
                  </span>
                </div>
              );
            })
          )}
        </CardContent>
      </Card>

      <Card className="rounded-xl border border-border bg-card overflow-hidden">
        <CardHeader>
 <CardTitle className="text-sm font-medium text-muted-foreground">
            Đề xuất thanh toán ({suggested.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="divide-y p-0">
          {suggested.length === 0 ? (
            <div className="p-6 text-center text-sm text-muted-foreground">
              Không cần chuyển khoản, số dư đã cân bằng.
            </div>
          ) : (
            suggested.map((p, i) => (
              <div
                key={`${p.fromId}-${p.toId}-${i}`}
                className="flex items-center justify-between px-4 py-3"
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span className="font-medium truncate">{p.fromName}</span>
                  <ArrowRight className="h-4 w-4 text-muted-foreground shrink-0" />
                  <span className="font-medium truncate">{p.toName}</span>
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <span className="tabular-nums font-semibold">
                    {formatVnd(p.amount)}
                  </span>
                  <Button
                    size="sm"
                    variant="outline"
                    className="h-8 rounded-lg"
                    onClick={() => onSettlePair(p.fromId, p.toId)}
                  >
                    <QrCode className="mr-1.5 h-3.5 w-3.5" />
                    QR
                  </Button>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
