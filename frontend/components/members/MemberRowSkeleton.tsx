"use client";

import { Card, CardContent } from "@/components/cash-out/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/members/ui/table";

interface Props {
  /** Number of placeholder rows to render. Defaults to 5 — enough to fill
   *  the viewport without feeling busy on first paint. */
  rows?: number;
}

// Shared shimmer chip used by both the table row skeleton and the mobile
// card skeleton. Inline style drives the pulse animation; Tailwind's
// `animate-pulse` would force the same cadence on every cell and the
// staggered look helps the eye scan rows individually.
function SkeletonBlock({ className }: { className: string }) {
  return (
    <div
      className={`rounded-md bg-muted ${className}`}
      style={{
        animation: "pulse 1.6s cubic-bezier(0.4, 0, 0.6, 1) infinite",
      }}
    />
  );
}

// Row-level loading placeholders for the members list. Renders both the
// desktop table skeleton (same columns as the live table) and the mobile
// card skeleton, each behind the same `md:` breakpoint as the real view
// so the swap is invisible.
export function MemberRowSkeleton({ rows = 5 }: Props) {
  return (
    <Card className="animate-table rounded-xl border border-border overflow-hidden bg-card">
      <CardContent className="p-0">
        {/* Desktop skeleton — same column count and header as the live table
            so the swap is structurally identical and avoids layout shift. */}
        <div className="hidden md:block max-h-[60vh] overflow-hidden">
          <Table>
            <TableHeader className="bg-muted">
              <TableRow className="border-none">
                <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground">
                  Name
                </TableHead>
                <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground">
                  Phone
                </TableHead>
                <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground">
                  Role
                </TableHead>
                <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground text-right">
                  Balance
                </TableHead>
                <TableHead className="px-6 py-3 text-xs font-medium text-muted-foreground text-right">
                  Actions
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody data-testid="member-row-skeleton-table">
              {Array.from({ length: rows }).map((_, idx) => (
                <TableRow key={idx} className="border-border/40">
                  <TableCell className="px-6 py-3">
                    <SkeletonBlock className="h-4 w-32" />
                  </TableCell>
                  <TableCell className="px-6 py-3">
                    <SkeletonBlock className="h-4 w-28" />
                  </TableCell>
                  <TableCell className="px-6 py-3">
                    <SkeletonBlock className="h-5 w-16 rounded-md" />
                  </TableCell>
                  <TableCell className="px-6 py-3 text-right">
                    <SkeletonBlock className="h-4 w-20 ml-auto" />
                  </TableCell>
                  <TableCell className="px-6 py-3 text-right">
                    <SkeletonBlock className="h-7 w-24 ml-auto rounded-md" />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>

        {/* Mobile skeleton — one card per row, mirrors the live card chrome
            so the height stays roughly stable when data arrives. */}
        <div
          className="md:hidden divide-y divide-border max-h-[60vh] overflow-hidden p-3 space-y-3"
          data-testid="member-row-skeleton-cards"
        >
          {Array.from({ length: rows }).map((_, idx) => (
            <div
              key={idx}
              className="bg-card rounded-lg p-3 space-y-3 border border-border"
            >
              <div className="flex justify-between items-start">
                <div className="space-y-2 min-w-0 flex-1">
                  <SkeletonBlock className="h-4 w-32" />
                  <SkeletonBlock className="h-3 w-24" />
                </div>
                <SkeletonBlock className="h-5 w-16" />
              </div>
              <div className="flex items-center justify-between pt-2 border-t border-border">
                <SkeletonBlock className="h-5 w-14 rounded-md" />
                <SkeletonBlock className="h-7 w-24 rounded-md" />
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
