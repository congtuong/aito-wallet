"use client";

import { AlertTriangle, GitMerge } from "lucide-react";
import { formatVnd } from "@/lib/api";
import type { MergePreview } from "@/lib/types";

interface Props {
  preview: MergePreview;
}

// Visual breakdown of what a merge will do. Shows the FK counts per table, the
// balance delta on the survivor, the ghost-link-inherit warning, and any
// arbitrary warnings the backend surfaced. Pure presentational — no API calls
// here so the parent can drive loading/error states around the card.
export function MergePreviewCard({ preview }: Props) {
  const counts = preview.absorbed_count;

  // Ordered list keeps the table stable for admins comparing runs.
  const rows: { key: keyof typeof counts; label: string }[] = [
    { key: "transfers_in", label: "Transfers (received)" },
    { key: "transfers_out", label: "Transfers (sent)" },
    { key: "transfers_created", label: "Transfers (created)" },
    { key: "cash_outs_paid", label: "Cash outs (paid by)" },
    { key: "cash_outs_participated", label: "Cash outs (participated)" },
    { key: "settlements_in", label: "Settlements (received)" },
    { key: "settlements_out", label: "Settlements (paid)" },
    { key: "event_votes", label: "Event votes" },
    { key: "events_created", label: "Events (created)" },
    { key: "events_host_paid", label: "Events (host paid)" },
    { key: "notifications", label: "Notifications" },
    { key: "activity_log", label: "Activity log" },
  ];

  const total = rows.reduce((sum, row) => sum + counts[row.key], 0);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between rounded-lg border border-border bg-muted/30 px-3 py-2">
        <div className="flex items-center gap-2 text-sm font-medium">
          <GitMerge className="h-4 w-4 text-primary" />
          Survivor balance change
        </div>
        <span
          data-testid="merge-balance-delta"
          className="text-sm font-semibold tabular-nums"
        >
          {formatVnd(preview.balance_delta)}
        </span>
      </div>

      <div className="rounded-lg border border-border overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-muted/50">
            <tr className="border-b border-border">
              <th className="px-3 py-2 text-left text-xs font-medium text-muted-foreground">
                Table
              </th>
              <th className="px-3 py-2 text-right text-xs font-medium text-muted-foreground">
                Reassigned
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr
                key={row.key}
                className="border-b border-border/40 last:border-0"
              >
                <td className="px-3 py-1.5">{row.label}</td>
                <td
                  data-testid={`merge-count-${row.key}`}
                  className="px-3 py-1.5 text-right tabular-nums"
                >
                  {counts[row.key]}
                </td>
              </tr>
            ))}
            <tr className="bg-muted/30 font-medium">
              <td className="px-3 py-2 text-xs uppercase tracking-wide">
                Total
              </td>
              <td className="px-3 py-2 text-right tabular-nums">{total}</td>
            </tr>
          </tbody>
        </table>
      </div>

      {preview.ghost_link_will_absorb && (
        <div
          data-testid="merge-ghost-warning"
          className="flex items-start gap-2 rounded-md border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-sm text-amber-700 dark:text-amber-400"
        >
          <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0" />
          <span>
            One side is a ghost — its user link (if any) will be inherited by
            the survivor.
          </span>
        </div>
      )}

      {preview.warnings.length > 0 && (
        <ul className="space-y-1 text-sm text-muted-foreground">
          {preview.warnings.map((warning, idx) => (
            <li key={idx} className="flex items-start gap-2">
              <AlertTriangle className="h-3.5 w-3.5 mt-1 shrink-0 text-amber-500" />
              <span>{warning}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}